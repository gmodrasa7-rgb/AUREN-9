# Global Research Synchronization Standard
Date: 2026-11-17
Status: PROPOSED / REVIEW REQUIRED
Owner system: AUREN
Quality gate: IVS-0R

## 1. Purpose
Keep research across domains, conversations, repositories, and tools coherent without treating every copy as an authority. Synchronization means traceable state reconciliation, not blind replication.

## 2. Authority model
- Raw source artifacts are immutable evidence; preserve original URLs, identifiers, timestamps, hashes where available, retrieval scope, and access limitations.
- The AUREN evidence ledger is the intended canonical research index. Until a hosted, durable, synchronized database is implemented and independently tested, GitHub repository state is the only externally verified persistent engineering record.
- Domain repositories remain authoritative for their own source artifacts and domain-specific decisions. The global index links to them; it does not silently overwrite them.
- ChatGPT conversation context and Memory are convenience context, not a transactional database or guaranteed synchronization target.
- Notion, Obsidian, Google Drive, Samsung Notes, Google Calendar, and other apps are NOT considered synchronized unless a connector/action has been tested and a read-after-write verification receipt exists.

## 3. Mandatory record envelope
Every material research event should record:
- stable event ID; created/updated timestamp in ISO 8601 with timezone
- domain, project, repository, path, branch, commit/PR reference where applicable
- event type: source-added, claim-created, hypothesis, experiment, result, decision, failure, correction, supersession, task-state-change
- source/evidence references and provenance
- epistemic state: OBSERVED, CONFIRMED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, SUPERSEDED
- decision state: KEEP, MODIFY, HOLD, KILL, UNSUPPORTED (where applicable)
- dependencies: parent claims, evidence, tasks, and downstream conclusions
- validation method, result, reviewer/independence, limitations, and next action
- content hash or immutable revision reference when available

## 4. Synchronization lifecycle
1. Capture: preserve raw input and provenance before summarizing.
2. Normalize: extract claims, entities, dates, units, and identifiers without discarding the original.
3. Link: connect each claim to evidence, counter-evidence, hypotheses, experiments, decisions, and dependent work.
4. Reconcile: compare new events against existing records; detect duplicates, contradictions, stale claims, missing links, and unresolved conflicts.
5. Adjudicate: retain uncertainty; do not promote claims automatically. Require source quality and independent corroboration appropriate to claim risk.
6. Propagate: publish a versioned update or reference to the relevant domain repository and global index. Never overwrite raw evidence.
7. Verify: read back every destination, compare revision/hash, and record a receipt. A successful write without read-after-write verification is PENDING, not synchronized.
8. Recover: retry idempotently; retain failed attempts, conflict details, and a repair queue. Never silently drop events.
9. Re-evaluate: when evidence changes a claim, traverse and re-check all downstream dependent claims, decisions, and artifacts.

## 5. Conflict and failure rules
- No last-write-wins for research claims or decisions.
- Preserve both versions and mark conflict as UNRESOLVED until adjudicated.
- Use stable IDs and idempotency keys to prevent duplicate ingestion.
- Maintain append-only event history and explicit supersession links.
- Record missing, inaccessible, rate-limited, unsupported, and failed sources separately.
- Distinguish NOT_ATTEMPTED, PENDING, SUCCEEDED_UNVERIFIED, VERIFIED, FAILED, and BLOCKED.
- A connector timeout or missing permission is not evidence that a destination is empty.
- Do not infer successful synchronization from a UI message or generated attachment.

## 6. IVS-0R validation gates
Before accepting a material update:
- provenance and source identity check
- independent search and counter-evidence search
- competing-hypothesis and falsification test
- duplicate and contradiction scan
- dependency-impact review
- reproducibility and integrity check
- privacy, security, licensing, and permission check
- recovery test or documented recovery limitation

Track precision, recall, false-positive/false-negative rates where measurable, unresolved rate, duplicate rate, propagation lag, verification coverage, and recovery success. Do not invent scores when no benchmark data exists.

## 7. Cross-domain scope
Apply the same envelope and lifecycle to all research domains, including AUREN, IVS-0R, Project Intersection, PI-FLR, PI-RISE, PI-RAMP, PI-DLMS, P-CHRONICLE, ECR/MER/CCPH, personal research, health/nutrition research, education, finance/investing, and future projects. Domain-specific safety and evidence standards remain in force; this protocol does not merge unrelated private records into public repositories.

## 8. Automation boundary
Current AUREN-9 README reports that hosted/synchronized database, scheduled discovery, MCP integration, and automatic ChatGPT memory synchronization are NOT IMPLEMENTED. Therefore this document establishes the governance contract only. It does not claim background, bidirectional, or real-time synchronization.
- Until automation exists, each work session must perform a manual reconciliation pass: recover prior state, inspect relevant canonical repositories and records, append the session event, verify writes, and list unverified destinations.
- Future automation must use an outbox/inbox pattern, durable event IDs, retry/dead-letter queue, idempotent handlers, version/conflict detection, read-after-write verification, and audit receipts.
- No autonomous merge to main, claim promotion, destructive rewrite, paid action, or external publication without the required explicit authorization.

## 9. Destination status at adoption
- GitHub: connected and repository listing verified during this session; this protocol is being staged on a review branch, not main.
- AUREN-9 hosted database / scheduled sync / MCP: not implemented per repository README.
- ChatGPT Library: previous upload attempt failed due quota; no successful current write verified.
- Notion / Obsidian / Google Drive / Samsung Notes / Calendar: no end-to-end synchronization verified in this session; status UNKNOWN or NOT CONNECTED, not synchronized.
- Other domain repositories: accessible repository inventory exists, but propagation of this standard to every repository has NOT been performed.

## 10. Adoption checklist
- [ ] Review this protocol and approve its governance semantics.
- [ ] Merge via explicit human approval after review and CI.
- [ ] Implement event schema and append-only ledger.
- [ ] Implement source adapters and idempotent ingestion.
- [ ] Implement dependency graph and contradiction/supersession traversal.
- [ ] Implement outbox/inbox, retry, dead-letter, and reconciliation jobs.
- [ ] Add read-after-write receipts for every destination.
- [ ] Test recovery, duplicate delivery, partial failure, permission loss, and conflicting edits.
- [ ] Onboard each domain repository with a manifest and owner.
- [ ] Verify each external app independently before marking it synchronized.

## 11. Session receipt
- Date: 2026-11-17 (Asia/Seoul)
- Action: staged this standard in a dedicated branch for review.
- Main branch changed: NO
- PR merged: NO
- Cross-repository propagation: NOT DONE
- External app synchronization: NOT VERIFIED
- Automatic/background synchronization: NOT IMPLEMENTED
