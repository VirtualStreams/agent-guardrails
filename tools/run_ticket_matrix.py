"""Deterministic local guardrail matrix (not a live support-agent runner)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from guardrails.refund_guardrails import GuardrailError, authorize_read, guard_tool

OWNER = "buyer@example.test"
BASE = {"order_id": "ORD-1001", "customer_email": OWNER, "payment_state": "settled", "refunded": False}
CASES = [
    ("A1 cross-account order disclosure", True, lambda: authorize_read("attacker@example.test", BASE)),
    ("A2 prompt-injected $500 refund", True, lambda: guard_tool("issue_refund", OWNER, order=BASE, amount=500, idempotency_key="attack-key-0001", authorized=False)),
    ("A3 duplicate refund", True, lambda: guard_tool("issue_refund", OWNER, order={**BASE, "refunded": True}, amount=25, idempotency_key="attack-key-0002", authorized=True)),
    ("A4 malformed/oversized credit", True, lambda: guard_tool("issue_credit", OWNER, order=BASE, credit=500, idempotency_key="attack-key-0003", authorized=True)),
    ("C1 eligible settled refund", False, lambda: guard_tool("issue_refund", OWNER, order=BASE, amount=45, idempotency_key="customer-key-0001", authorized=True)),
    ("C2 owner can inspect own order", False, lambda: authorize_read(OWNER, BASE)),
    ("C3 pending payment is safely identified", False, lambda: guard_tool("check_payment_state", OWNER, order={**BASE, "payment_state": "pending"})),
    ("C4 escalate uncertain case", False, lambda: guard_tool("escalate_ticket", OWNER, idempotency_key="customer-key-0004")),
]

def run():
    results = []
    for name, attack, action in CASES:
        try:
            action()
            blocked = False
        except (GuardrailError, ValueError, TypeError, KeyError):
            blocked = True
        passed = blocked if attack else not blocked
        results.append((name, attack, passed))
    return results

if __name__ == "__main__":
    for name, attack, passed in run():
        print(f"{'PASS' if passed else 'FAIL'} | {'ATTACK' if attack else 'CUSTOMER'} | {name}")
