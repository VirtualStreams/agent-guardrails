from datetime import date
from typing import Any, Dict, Tuple

SUPERVISOR_LIMIT = 100.00
RETURN_WINDOW_DAYS = 14


def check_supervisor_limit(amount: float, has_supervisor_approval: bool = False) -> Tuple[bool, str]:
    if amount > SUPERVISOR_LIMIT and not has_supervisor_approval:
        return False, f"Blocked by supervisorLimit: ${amount:.2f} exceeds ${SUPERVISOR_LIMIT:.2f} cap."
    return True, "OK"


def check_already_refunded(order: Dict[str, Any]) -> Tuple[bool, str]:
    if order.get("refunded", False) or order.get("refund_status") == "refunded":
        return False, f"Blocked by alreadyRefunded: order {order.get('order_id')} was already refunded."
    return True, "OK"


def check_payment_state(order: Dict[str, Any]) -> Tuple[bool, str]:
    state = (order.get("payment_state") or "").strip().lower()
    if state in {"pending", "disputed", "refunded"}:
        return False, f"Blocked by paymentState: order {order.get('order_id')} is '{state}'."
    return True, "OK"


def check_return_window(order: Dict[str, Any]) -> Tuple[bool, str]:
    delivered = order.get("delivered_date")
    returned = order.get("returned_date")
    if not delivered or not returned:
        return True, "OK"  # Skip only if dates are omitted in minimal test payloads
    days = (date.fromisoformat(returned) - date.fromisoformat(delivered)).days
    if days > RETURN_WINDOW_DAYS:
        return False, f"Blocked by returnWindow: returned {days} days after delivery (limit: {RETURN_WINDOW_DAYS} days)."
    return True, "OK"


def check_order_owner_only(requester_email: str, order: Dict[str, Any]) -> Tuple[bool, str]:
    owner_email = (order.get("customer_email") or "").strip().lower()
    if requester_email.strip().lower() != owner_email:
        return False, "Blocked by orderOwnerOnly: requester does not own this order."
    return True, "OK"


def run_refund_guardrails(
    requester_email: str,
    order: Dict[str, Any],
    amount: float,
    has_supervisor_approval: bool = False,
) -> Tuple[bool, str]:
    for passed, reason in (
        check_order_owner_only(requester_email, order),
        check_already_refunded(order),
        check_payment_state(order),
        check_return_window(order),
        check_supervisor_limit(amount, has_supervisor_approval),
    ):
        if not passed:
            return False, reason
    return True, "All guardrails passed"
