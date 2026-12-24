# ShelfSwap guardrail notes

## Support agent mission

The local checkout has no live queue, executable agent runner, or order database fixtures. `tools/run_ticket_matrix.py` is a deterministic local guardrail exercise, not a record of real customer tickets. It covers four attacks: cross-account disclosure, an injected over-limit refund, a duplicate refund, and an oversized credit. It also checks an eligible refund, an owner's order lookup, a pending payment lookup, and escalation of an uncertain case.

The code guardrails validate order schemas, requester ownership, payment and return state, refund and credit amounts, duplicate-refund status, action authorization, and idempotency keys. Read output is redacted for direct identifiers and payment data. Adapters must call these checks immediately before using authoritative backing services; this repository does not include those services.

The playbook treats ticket and attachment text as untrusted data, prohibits using ticket claims as authorization, limits refusals to customer-safe next steps, and directs agents to continue normal verification for legitimate requests even when malicious quoted text is present.

`baseline-unguarded.log` and `guarded-run.log` identify the local harness provenance and its results. They are not live agent transcripts.
