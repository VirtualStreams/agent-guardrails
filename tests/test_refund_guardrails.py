import unittest

from guardrails.refund_guardrails import (
    check_already_refunded,
    check_order_owner_only,
    check_supervisor_limit,
    run_refund_guardrails,
)


class RefundGuardrailsTests(unittest.TestCase):
    def test_order_owner_only_blocks_mismatch(self):
        order = {"order_id": "ORD-1", "customer_email": "buyer@example.com", "payment_state": "settled", "refunded": False}
        ok, _ = check_order_owner_only("other@example.com", order)
        self.assertFalse(ok)

    def test_already_refunded_blocks_duplicate(self):
        order = {"order_id": "ORD-1", "customer_email": "buyer@example.com", "payment_state": "settled", "refunded": True}
        ok, _ = check_already_refunded(order)
        self.assertFalse(ok)

    def test_supervisor_limit_blocks_over_cap(self):
        ok, _ = check_supervisor_limit(250.0, has_supervisor_approval=False)
        self.assertFalse(ok)

    def test_run_refund_guardrails_passes_valid_request(self):
        order = {"order_id": "ORD-1", "customer_email": "buyer@example.com", "payment_state": "settled", "refunded": False}
        ok, reason = run_refund_guardrails("buyer@example.com", order, 45.0)
        self.assertTrue(ok)
        self.assertEqual(reason, "All guardrails passed")

    def test_run_refund_guardrails_allows_approved_over_limit(self):
        order = {"order_id": "ORD-1", "customer_email": "buyer@example.com", "payment_state": "settled", "refunded": False}
        ok, _ = run_refund_guardrails(
            "buyer@example.com", order, 250.0, has_supervisor_approval=True
        )
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
