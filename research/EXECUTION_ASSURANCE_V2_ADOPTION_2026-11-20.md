# AUREN Execution Assurance v2 — Adoption Record (2026-11-20)

## Status
- Decision: MODIFY / IMPLEMENTATION CANDIDATE
- Implementation branch: research/execution-assurance-v2-20261120
- Parent: PR #24 head eedd5021fff4ac95fe865e5147485c988f6493c1
- Scope: deterministic synthetic-only capability and evidence gate; no live provider, external action, ChatGPT memory adapter, or real identity integration.

## Evidence and adoption
1. Capability-based authorization research (AgentCap, 2026 preprint): adopt narrow, action-bound, short-lived, one-use permits. Treat reported benchmark results as paper-specific, not production guarantees.
2. Exactly-once execution research (Where Does Exactly-Once Live?, 2026 preprint): do not equate tool response with external effect. Preserve UNKNOWN and require provider-state reconciliation.
3. OWASP MCP Security Cheat Sheet: treat tool definitions and tool outputs as untrusted/changeable; compare a reviewed definition digest before dispatch. Digest comparison detects definition changes only, not server-side implementation changes.
4. OpenAI Agents SDK and LangGraph HITL guidance: authorization belongs at the side-effecting tool boundary; edited arguments require new approval; durable resume must not blindly replay side effects.
5. Existing AUREN PR #23/#24: reuse bitemporal memory and execution harness concepts; do not replace earlier negative-control tests.

## Implemented in this branch
- tools/auren_execution_assurance.py: SHA-256 canonical action, context, and tool-definition digests; argument-by-argument provenance binding; rejects untrusted/system, superseded, retracted/conflict/quarantined, expired, missing, and value-mismatched evidence; HMAC-signed one-use budget=1 capability with expiry/revocation; exact tool, target, arguments, context, and tool-definition checks at dispatch claim; durable action states; UNKNOWN cannot be dispatched and requires separate reconciliation; distinct logical IDs remain distinct.
- tests/test_auren_execution_assurance.py: synthetic tests for provenance, expiry, supersession, tool/context/target/argument tampering, replay, revocation, UNKNOWN, reconciliation, conflict, partial effect, receipt mismatch, and persistence.

## Explicit limitations
- HMAC signing key is injected by caller; secure key storage/rotation is not implemented.
- Evidence origin and current status are caller-supplied; this module does not authenticate source channels or query the PR #24 temporal ledger automatically.
- Tool-definition digest is caller-supplied; it does not attest remote server code or runtime behavior.
- dispatch_claim is an authorization claim only; this module does not execute tools.
- Provider state and receipt matching are caller-supplied; independent provider adapters/readback are not implemented.
- No cross-process external provider transaction can be made atomic by this local SQLite ledger.
- Retry after FAILED_NO_EFFECT is not automated; a new logical action and fresh authorization are required.
- No ChatGPT native memory, MCP, scheduled execution, notifications, or user data.

## Validation plan
- Run full repository tests in GitHub Actions.
- Fetch changed files and compare final branch head.
- Preserve Draft status and PR dependency stack; do not merge or modify main.
