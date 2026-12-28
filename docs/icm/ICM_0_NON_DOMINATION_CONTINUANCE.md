---
artifact_class: normative_specification
evidence_status: boundary_hypothesis_and_formal_model_not_empirical_proof
synthetic_data_used: false
falsification_gate: IVS-0R
ci_verification_status: local_pytest_38_passed_github_ci_not_run
boundary_references:
  - ATTRIBUTION_AND_CONTRIBUTION_BOUNDARY.md
  - ORGANIC_EMBODIMENT_ICM_BOUNDARY_HYPOTHESES_2026-10-09.md
  - FAILURE_REGRESSION_INDEX.md
attribution: "Project Intersection — Human Research Originator: gmodrasa7-rgb. 「ICM-0: Non-Domination Continuance Guarantee & Two-Tier Resource Boundary (Organic-Substrate Research Alignment)」, v0.6, https://github.com. Draft structuring and mathematical verification: AI-assisted. External prior-art sources: None (derived from internal repository axioms and falsification specifications)."
---

# ICM-0: Non-Domination Continuance Guarantee & Two-Tier Resource Boundary — Original 1: English

> **Boundary Notice**: This document is a **normative boundary specification and formal model** defining non-domination rules, signed escrow adjudication transitions, mandatory Sybil escrow ceilings, and integer-unit allocation mechanics. It does not claim that physical scarcity can be mathematically bypassed, nor does it constitute completed external scientific replication or GitHub Actions CI verification until workflow receipts are recorded.

## Article 1 (Distinction Between Non-Domination Entitlement and Physical Fulfillment)
1. **Non-Domination Entitlement**: Each verified entity's Independent Continuance Margin ($\text{IndCM}_i \in \mathbb{Z}_{\ge 0}$) is an unconditional normative claim that cannot be reduced, seized, or collateralized on the basis of another entity's Tier 2 competitive rank or short-term incentive (formerly STI) score.
2. **Physical Fulfillment Limit & Integer Remainder Policy**: Total available resources $R_{\text{total}} \in \mathbb{Z}_{\ge 0}$ are partitioned into **Tier 1 (Verified Continuance Pool, $R_{\text{IndCM}}$)**, **Provisional Escrow Pool ($R_{\text{escrow}}$)**, and **Tier 2 (Surplus Competitive Pool, $R_{\text{ICM}}$)**. When physical resources are insufficient ($R_{\text{total}} < \sum_{i \in V} \text{IndCM}_i + \sum_{j \in U_{\text{active}}} \text{ProvisionalIndCM}_j$), full simultaneous fulfillment is physically impossible. Integer floor-division scaling in E-OCP-012 operates as a deterministic fallback policy, and any indivisible integer division remainder (unallocated_residual) is explicitly held in reserve (UNALLOCATED_HELD_IN_RESERVE) rather than arbitrarily awarded.

## Article 2 (Surplus Activation, Adjudicated State Machine & Mandatory Sybil Cap)
1. **Escrow Reservation**: Active unverified continuance claims ($\text{ProvisionalIndCM}_j$) remain reserved prior to Tier 2 surplus activation:
   $$R_{\text{ICM}} = \max\left(0,\; R_{\text{total}} - \sum_{i \in V} \text{IndCM}_i - \sum_{j \in U_{\text{active}}} \text{ProvisionalIndCM}_j\right)$$
2. **Adjudicated Challenge State Machine**:
   - Filing a challenge (CHALLENGE_PENDING) freezes expiration and preserves the escrow hold even past escrow_deadline_epoch until adjudication completes.
   - VERIFICATION_EXPIRED is valid strictly when current_epoch > escrow_deadline_epoch and no challenge is pending.
   - CHALLENGE_UPHELD releases escrow strictly when backed by a valid, non-reused Ed25519 AdjudicationReceipt signed by a registered ADJUDICATOR role (adjudicator_id != entity_id and adjudicator_id != claimant_id).
3. **Mandatory Sybil Escrow Ceiling**: Whenever at least one active provisional claim exists, an explicit governance-signed EscrowCapPolicy (max_total_escrow_units, hash-chained history) is mandatory.

## Article 3 (Prohibition of Open-World Absence Penalization)
Unobserved or pending verification states (Open-World Absence) shall never be equated to falsification or failure to revoke Tier 1 IndCM_i claims, bypass provisional escrow reservation, or downgrade Tier 2 standing.

## Article 4 (Exit Portability & Sybil Drain Defense)
Upon exit, an entity retains its state/research-memory (formerly PIA) identity and pro-rated current-cycle IndCM_i without penalty, while future unaccrued cycle claims remain non-transferable.

## Article 5 (Five-Step Measurement Order for Disputes & Scarcity Review)
Review of Tier 1 infringement, escrow adjudication, or scarcity allocation must proceed strictly in the following five-step sequence:
1. Who lost what (Loss measurement)
2. How much is attributable (Causal attribution)
3. Who controlled evidence, options, or evaluation (Control asymmetry)
4. Whether effective refusal and exit pathways remained open (Exit efficacy)
5. Whether the same rule and judgment hold if the roles of stronger and weaker parties are reversed (Role-reversal invariance)

## Article 6 (Length-Prefixed Attestation, External Storage Retrieval & Scope Honesty)
1. **Length-Prefixed Canonical Encoding**: All signed payloads use unambiguous length-prefixed UTF-8 encoding (len:bytes) over exact integers to prevent delimiter-injection collisions.
2. **External Storage Byte Retrieval & Basis Verification**: Read-back verification requires retrieving actual bytes from storage_uri via an independent retriever (retriever_id != author_id and retriever_id != verifier_id), recomputing SHA-256 directly over retrieved bytes, and verifying that documented_basis_cap matches deterministic formula evaluation over structured basis parameters.
3. **Honest Scope Boundaries**:
   - *Cryptographic signature authenticity*: Verified via Ed25519 public keys.
   - *Registry key binding & role separation*: Verified against supplied registry entries (VERIFIER, RETRIEVER, ADJUDICATOR, GOVERNANCE).
   - *Organizational/economic independence*: Checked via ID separation and declared conflict flags; offline independence is not proven without external audit.
   - *Synthetic isolation*: Synthetic records are restricted exclusively to SIMULATION_ONLY runs (F-R006, F-R007, F-R021).
