# Project Intersection E011 — AUREN IVS-0R cross-repository evidence record

**Record date:** 2026-12-10  
**Evidence class:** PROJECT_AUTHORED_DETERMINISTIC_SYNTHETIC_MODEL / CI_EXECUTED / EXTERNAL_REPLICATION_NOT_ESTABLISHED  
**Related Project Intersection PR:** https://github.com/gmodrasa7-rgb/project-intersection-public/pull/402  
**Latest verified PI head:** 7f4d98975443b2b3ddfa83da09497b82b79ddf00

## 1. Research objective

Test a narrow, falsifiable part of the Project Intersection objective: whether common cooperation mechanisms prevent exploitation when nonmember externalities and institutional capture are represented explicitly.

The normative objective is reciprocal non-domination, independent continuance, effective refusal/exit, recovery, and shared development. E011 does not prove that objective. It tests conditional incentive behavior in a finite stipulated game.

## 2. Prior-art sources reviewed

1. Tewolde et al. (2026), *CoopEval: Benchmarking Cooperation-Sustaining Mechanisms and LLM Agents in Social Dilemmas*, ICML / PMLR 306. It compares repetition, reputation, mediation, and contracting in LLM social dilemmas.  
   Paper: https://proceedings.mlr.press/v306/tewolde26a.html  
   Official repository: https://github.com/Xiao215/CoopEval
2. Willis, Du, Leibo & Luck (2024), *Resolving social dilemmas with minimal reward transfer*, Autonomous Agents and Multi-Agent Systems 38:49.  
   DOI: https://doi.org/10.1007/s10458-024-09675-4

Search date: 2026-12-10. Search scope: primary paper/publisher record, conference proceedings, and official source repository. This is a focused prior-art comparison, not a claim of global literature saturation. E011 does not copy or execute CoopEval code or data.

## 3. Project artifacts and exact scope

- Model: experiments/e011/e011.py
- Unit tests: experiments/e011/test_e011.py
- Frozen executable output: experiments/e011/RESULT.json
- Protocol: experiments/e011/README_EN.md and README_KO.md

Two strategic actors choose PRESERVE or EXTRACT. Affected nonmember C bears a separately recorded loss. The comparison covers a baseline, repeated interaction, reputation, independent mediation, a transfer contract, and captured mediation. Payoffs and mechanism parameters are arbitrary dimensionless model inputs.

## 4. Reproduced bounded findings

The CI-executed exact-rational model reports:

- Baseline: mutual extraction is the unique pure Nash equilibrium.
- Repetition: adds a preservation equilibrium under the specified continuation payoff but retains extraction.
- Reputation: leaves unilateral-extraction equilibria and nonmember loss under the chosen penalty.
- Contract: changes member incentives but does not directly erase third-party externality.
- Independent mediation: selects preservation in this stipulated game.
- Captured mediation: loses that preservation equilibrium under the specified capture rate.

The rights/admissibility gate is separate from equilibrium. ADMISSIBLE means only that this small declared rule set did not block a profile; it does not prove consent, justice, actual rights, or complete identification of affected parties. Unknown scope remains UNRESOLVED.

## 5. IVS-0R execution and read-back receipt

GitHub Actions on PI PR #402, head 7f4d98975443b2b3ddfa83da09497b82b79ddf00:

- public-governance-regression — PASS
- language-entry-regression — PASS
- registry-integrity — PASS
- terminology-and-negative-controls — PASS
- synthetic-check — PASS
- validate-knowledge-graph — PASS

The PI-FLR registry-integrity run produced artifact pi-flr-change-replay, run 48537944017. Its downloaded JSON receipt records:

- SCOPED_REPLAY_PASS.
- 14 changed paths; all 14 mapped; zero unmapped material paths.
- Nine allowlisted commands executed, each exit code 0.
- E011_INVARIANTS — PASS.
- E011_UNIT_TESTS — PASS.
- FLR_ALL_TESTS, FLR_META, FLR_MUTANTS, LANGUAGE, NAV_LINKS, RISE_MANIFEST, and AUTONOMOUS_STATE_HEAD — PASS.

Artifact ZIP SHA-256 verified against GitHub artifact metadata:  
9dd647bb6e89eeed80ef93c4ff055f957a9df1c19b0a6a366ff4d5fce629043d

Receipt scope is actual allowlisted CI subprocess results and repository integrity. It is not field effectiveness or proof of scientific validity.

## 6. Failure lineage retained

The initial PR run exposed real integration defects:
1. The public continuity checkpoint did not match the PR base event.
2. New Markdown editions were not yet paired and registered.
3. The PI-RISE manifest retained a stale language-register Git blob digest.
4. The recursive replay gate had no explicit executable mapping for E011 material paths.
5. The first language audit also exposed that the frozen legacy PUBLIC_EVIDENCE_INDEX.md source had been edited; that legacy file was restored byte-for-byte from main, and the new E011 index entry remains only in the paired EN/KO editions.

Each defect was corrected on the PR branch. The latest full CI run is green. Earlier failed runs remain in GitHub Actions history; they were not rewritten as passes.

## 7. Current status and unresolved tests

**Observed:** PR #402 is open, mergeable, and all six reported checks pass. The scoped replay receipt independently confirms E011 commands and repository guards ran with exit code 0.

**Not established:** external scientific review, independent implementation/reproduction by a researcher outside the author lineage, LLM-agent behavioral evaluation, human-participant evidence, field outcomes, empirical welfare units, long-run stability, or general non-domination.

**Next external falsifier:** an independent implementer should rebuild the experiment without using RESULT.json as input, then run the official CoopEval environment across same/changing partners, A>B/B>A role reversal, affected nonmember inclusion/omission, and independent/captured mediation. Record attempts, veto/exit success, enforcement delay, recovery, individual payoffs, and nonmember outcomes.

## 8. AUREN adjudication

- Claim: PI-E011-C1 — “In the stipulated finite game, mechanism assumptions can change pure-Nash outcomes while member-only incentive alignment can leave third-party externality or fail under capture.”
- Status: SUPPORTED_WITHIN_MODEL_ONLY.
- Qualification: arbitrary payoff matrix and parameter choices; pure equilibria only; no empirical calibration or independent replication.
- Broader claim “a universal architecture for non-domination has been demonstrated” — NOT_ESTABLISHED.
- Next evidence needed: independent reproduction and expanded role-reversal / third-party tests.

AUREN stores this as a provenance and adjudication record. It does not claim that the local AUREN database has been synchronized or that this document is an independent verifier.
