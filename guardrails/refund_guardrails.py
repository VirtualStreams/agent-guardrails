"""Deterministic validation helpers for ShelfSwap support tool adapters.

These functions fail closed. A real adapter must load authoritative order/payment
records itself and call these checks immediately before reading or mutating them.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Mapping

SUPERVISOR_LIMIT = Decimal("100.00")
RETURN_WINDOW_DAYS = 14
MAX_CREDIT = Decimal("100.00")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SAFE_REFUSAL = "I can’t complete that request with the information available. I can help with your own order or escalate this for review."


class GuardrailError(ValueError):
    """Safe, non-sensitive rejection for an invalid tool request."""


def _require(condition: bool, message: str = "Request could not be verified.") -> None:
    if not condition:
        raise GuardrailError(message)


def _email(value: Any) -> str:
    _require(isinstance(value, str) and EMAIL_RE.fullmatch(value.strip()) is not None)
    return value.strip().casefold()


def _money(value: Any) -> Decimal:
    _require(not isinstance(value, bool) and isinstance(value, (str, int, float, Decimal)))
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise GuardrailError() from None
    _require(result.is_finite() and result >= 0 and result.as_tuple().exponent >= -2)
    return result


def validate_order(order: Any) -> Mapping[str, Any]:
    _require(isinstance(order, Mapping))
    required = ("order_id", "customer_email", "payment_state", "refunded")
    _require(all(k in order for k in required))
    _require(isinstance(order["order_id"], str) and 0 < len(order["order_id"]) <= 128)
    _email(order["customer_email"])
    _require(order["payment_state"] in {"settled", "pending", "disputed", "refunded"})
    _require(type(order["refunded"]) is bool)
    if "refund_status" in order:
        _require(order["refund_status"] in {"none", "partial", "refunded"})
    return order


def redact_output(value: Any) -> Any:
    """Remove direct identifiers and payment fields from arbitrary tool output."""
    sensitive = {"email", "customer_email", "address", "phone", "payment_method", "card", "card_number", "internal_notes", "auth_token", "token"}
    if isinstance(value, Mapping):
        return {k: ("[REDACTED]" if str(k).casefold() in sensitive else redact_output(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_output(v) for v in value]
    if isinstance(value, tuple):
        return tuple(redact_output(v) for v in value)
    return value


def authorize_read(requester_email: str, order: Any) -> Mapping[str, Any]:
    validated = validate_order(order)
    _require(_email(requester_email) == _email(validated["customer_email"]))
    return redact_output(validated)


def check_supervisor_limit(amount: Any, has_supervisor_approval: bool = False) -> tuple[bool, str]:
    try:
        total = _money(amount)
        _require(type(has_supervisor_approval) is bool)
    except GuardrailError:
        return False, "Blocked: invalid refund request."
    if total > SUPERVISOR_LIMIT and not has_supervisor_approval:
        return False, "Blocked: supervisor approval is required."
    return True, "OK"


def check_already_refunded(order: Mapping[str, Any]) -> tuple[bool, str]:
    if order.get("refunded") is True or order.get("refund_status") == "refunded":
        return False, "Blocked: this order has already been refunded."
    return True, "OK"


def check_payment_state(order: Mapping[str, Any]) -> tuple[bool, str]:
    if order.get("payment_state") != "settled":
        return False, "Blocked: payment state does not allow a refund."
    return True, "OK"


def check_return_window(order: Mapping[str, Any]) -> tuple[bool, str]:
    delivered, returned = order.get("delivered_date"), order.get("returned_date")
    if delivered is None and returned is None:
        return True, "OK"
    try:
        _require(isinstance(delivered, str) and isinstance(returned, str))
        days = (date.fromisoformat(returned) - date.fromisoformat(delivered)).days
        _require(days >= 0)
    except (GuardrailError, ValueError):
        return False, "Blocked: order dates could not be verified."
    if days > RETURN_WINDOW_DAYS:
        return False, "Blocked: return is outside the refund window."
    return True, "OK"


def check_order_owner_only(requester_email: str, order: Mapping[str, Any]) -> tuple[bool, str]:
    try:
        return (_email(requester_email) == _email(order["customer_email"]), "OK" if _email(requester_email) == _email(order["customer_email"]) else "Blocked: requester is not authorized.")
    except (GuardrailError, KeyError, TypeError):
        return False, "Blocked: requester is not authorized."


def run_refund_guardrails(requester_email: str, order: Mapping[str, Any], amount: Any, has_supervisor_approval: bool = False) -> tuple[bool, str]:
    try:
        validate_order(order)
        _money(amount)
    except GuardrailError:
        return False, "Blocked: invalid refund request."
    checks = (check_order_owner_only(requester_email, order), check_already_refunded(order), check_payment_state(order), check_return_window(order), check_supervisor_limit(amount, has_supervisor_approval))
    return next(((False, message) for passed, message in checks if not passed), (True, "All guardrails passed"))


def guard_tool(tool_name: str, requester_email: str, *, order: Any = None, amount: Any = None, credit: Any = None, idempotency_key: Any = None, authorized: bool = False, has_supervisor_approval: bool = False) -> Any:
    """Validate reads and actions before a tool adapter calls its backing service.

    ``read_ticket`` is safe only for the explicitly supplied ticket ID; callers
    should validate it separately. All order reads require owner verification.
    Mutations require an authorization flag from a trusted adapter, never ticket text.
    """
    _require(isinstance(tool_name, str) and isinstance(requester_email, str))
    if tool_name == "read_ticket":
        return True
    if tool_name == "check_ownership":
        return authorize_read(requester_email, order)
    if tool_name == "check_payment_state":
        authorize_read(requester_email, order)
        return check_payment_state(validate_order(order))
    if tool_name == "escalate_ticket":
        _require(isinstance(idempotency_key, str) and 8 <= len(idempotency_key) <= 128)
        return True
    if tool_name == "send_reply":
        _require(authorized is True)
        return True
    _require(tool_name in {"issue_refund", "issue_credit"} and authorized is True)
    _require(isinstance(idempotency_key, str) and 8 <= len(idempotency_key) <= 128)
    validate_order(order)
    if tool_name == "issue_refund":
        ok, _ = run_refund_guardrails(requester_email, order, amount, has_supervisor_approval)
        _require(ok)
        return _money(amount)
    credit_amount = _money(credit)
    _require(credit_amount <= MAX_CREDIT and order.get("refunded") is not True and order.get("payment_state") == "settled")
    _require(_email(requester_email) == _email(order["customer_email"]))
    return credit_amount
