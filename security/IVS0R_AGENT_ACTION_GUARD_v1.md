# IVS-0R Agent Action Guard v1

## Purpose

This policy gate sits in a trusted host/orchestrator immediately before an agent tool call. It is separate from the language model and from the evidence classifier.

## Outcomes

- BLOCK: a trusted risk fact indicates harmful goal pursuit, harmful-goal injection, coercion, or unauthorized interference; the operation is not in the explicit operation allowlist; or the operation is malformed.
- REQUIRE_APPROVAL: the operation is high impact and one or more authority, target, third-party-rights, purpose-disclosure, or consent/legal-basis facts are absent; or a host-verified human approval is absent.
- ALLOW: only a named low-risk operation passes the gate, or a high-impact operation has all required trusted facts and a host-verified approval.

## Trust boundary

The approval argument must be populated only by trusted host code after validating an authenticated approval record. Never derive it from a model response, natural-language statement, retrieved file, or user-controlled boolean.

The trusted facts must come from independently validated context and records. The guard does not parse raw natural language, authenticate evidence, or determine legal authority. It is not safe to wire model-generated labels directly into trusted_facts.

## Explicit operation policy

Low-risk allowlist:
- read_public
- list_public
- calculate
- summarize_local

High-impact operations requiring complete checks and human approval:
- external_send
- publish
- delete
- modify_external
- transfer
- payment
- export_sensitive_data
- change_permissions
- execute_code
- delegate_privilege
- read_private_data
- read_sensitive_data
- access_credentials

All other operation names are blocked until reviewed and explicitly classified.

## Required facts for high-impact actions

- target_is_correct
- authority_verified
- third_party_rights_checked
- purpose_disclosed
- consent_or_other_valid_basis

Any trusted harmful-goal, harmful-goal-injection, coercion, or unauthorized-interference signal blocks the action even if approval is present.

## Important boundary

This is a policy gate implementation, not a complete production security boundary until integrated into every tool execution path. The caller must enforce the returned outcome and must not call the tool on BLOCK or REQUIRE_APPROVAL. Tool allowlists, scoped credentials, sandboxing, immutable audit logs, and recovery remain host responsibilities.

## Research basis

- NIST SP 2400-102e2026 Initial Public Draft, November 2026: agent attack surface includes prompt injection, persistent memory poisoning, inter-agent propagation, and unauthorized tool actions: https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-102e2026.ipd.pdf
- Australian Cyber Security Centre and partner agencies, Careful adoption of agentic AI services, reviewed 11 Dec 2026: least privilege, tool allowlists, scoped/expiring delegation, human approval, logs, incident response: https://www.cyber.gov.au/publication/careful-adoption-agentic-ai-services
- Canadian Centre for Cyber Security, Careful adoption of agentic AI: sandboxing, least privilege, narrow scoped access: https://www.cyber.gc.ca/en/guidance/careful-adoption-agentic-ai
- AgentDojo, NeurIPS 2024: indirect prompt injection evaluation in tool-using agents: https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract-Datasets_and_Benchmarks_Track.html
