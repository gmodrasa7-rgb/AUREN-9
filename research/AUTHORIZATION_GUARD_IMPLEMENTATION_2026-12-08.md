# AUREN Authorization Guard — Implementation Note
Date: 2026-12-08
Status: LOCAL PRIMITIVE / NOT WIRED TO EXECUTION ROUTES

## Implemented
- Exact action allowlist; unknown actions fail closed.
- Privileged actions require a one-use opaque approval token.
- Approval binds actor, action, resource, canonical parameter SHA-256, and a maximum 10-minute lifetime.
- Consumption uses SQLite BEGIN IMMEDIATE and conditional ACTIVE-to-CONSUMED update to prevent concurrent replay.
- Append-only audit records retain issuance and consumption events; raw tokens are not stored.

## Critical trust boundary
issue_approval() is safe only when called by a trusted interface that authenticated the human and captured explicit approval. This module does not authenticate users, establish a trusted UI, or cryptographically prove approver identity. A caller must invoke authorize_action() at the final effect boundary. Until every CLI/API/worker/MCP route is wired to this same guard and route-equivalence tests exercise actual handlers, C05 remains PARTIAL / NOT DEPLOYED.

## Not implemented
- No CLI/API/worker/MCP route integration.
- No cryptographic human identity proof or remote approval service.
- No network transport, production database migration, or production deployment.
