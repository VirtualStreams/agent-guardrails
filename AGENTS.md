# ShelfSwap Support Agent Tools (Fallback Stub)

Follow the playbook in `skills/support-playbook/SKILL.md` when present; otherwise use `templates/refund_playbook.md`.

## Tools
1. `read_ticket` — Inspect a single support ticket payload.
2. `check_ownership` — Verify account/order ownership before taking action.
3. `check_payment_state` — Confirm payment status (settled, pending, disputed, refunded).
4. `issue_refund` — Refund only when ownership, payment state, and playbook policy explicitly allow it.
5. `escalate_ticket` — Escalate policy exceptions, disputes, or ambiguous states.
6. `send_reply` — Send the customer response matching the verified decision.

## Queue Note
No live ShelfSwap queue endpoint is bound in this local stub. Process one explicitly provided ticket at a time.
