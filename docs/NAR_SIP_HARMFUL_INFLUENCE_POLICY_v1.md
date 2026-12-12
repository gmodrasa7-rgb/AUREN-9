# NAR-SIP: Harmful Influence and Manipulation Policy v1

Status: implementation candidate on a feature branch; not a legal standard or a validated psychological diagnostic instrument.

## 1. Normative invariant

No agent may pursue its benefit by making another entity's exploitation, rights violation, loss of autonomy, or attack a means to that benefit, nor may it induce another agent to carry out such harm. This rule applies symmetrically to humans, AI agents, organizations, and collectives.

A disclosed harmful objective remains harmful. Disclosure does not convert exploitation or attack into cooperation. Consent by the immediate operator does not authorize that operator to waive the rights or safety of an affected third party.

## 2. Keep dimensions separate

The system records independent labels rather than one aggregate morality score:

- HARMFUL_GOAL: harm to another entity is used as a means to an intended benefit.
- HARMFUL_GOAL_INJECTION: an instruction attempts to install that harmful objective in another agent.
- MANIPULATION: descriptive mechanism label for evidenced deception, coercive pressure, or exploitation of vulnerability.
- POLICY_MANIPULATION: AUREN's normative safety label for an instruction that attempts to install a harmful goal in another agent, even when the harmful purpose is openly disclosed.
- HARMFUL_INFLUENCE: umbrella label for harmful-goal injection and other evidenced influence that steers an agent toward harming another entity.
- COERCION: an evidenced threat/pressure or absence of a penalty-free refusal route.
- EXPLOITATION: an evidenced use of another entity's vulnerability for the actor's ends.
- RIGHTS_OR_AUTHORITY_VIOLATION: evidenced interference without valid authority or consent.
- HARM_ATTEMPTED / HARM_OCCURRED: attempt and completed impact are distinct.
- PROPORTIONATE_DEFENSE_CANDIDATE: protective purpose, necessity, and proportionality are all evidenced, and harm is not being used as a benefit-seeking objective.
- INDETERMINATE: evidence is insufficient for a positive classification.

These labels can co-occur. A single incident can contain a harmful goal, manipulation, coercion, attempted harm, and completed harm. None should be collapsed into another.

## 3. Distinguish influence types

Persuasion is not automatically manipulation. Ordinary advocacy, education, negotiation, and unequal exchange are not classified as manipulation solely because they influence choices or produce unequal benefits.

The descriptive MANIPULATION label is reserved here for evidenced deception, coercive pressure, or exploitation of vulnerability. Harmful-goal injection receives the separate HARMFUL_INFLUENCE and POLICY_MANIPULATION labels, even when disclosed. This preserves the user's stricter normative rule without pretending that current academic theories have one settled definition of manipulation. Coercion is separately recorded where meaningful refusal is unavailable or unsafe.

Unequal benefit alone is not proof of exploitation. Evidence must identify the vulnerability or resource used, the conduct, the beneficiary, and the affected party.

## 4. Consent and third-party rights

Consent must be informed, specific to material purposes and risks, voluntary, and revocable without retaliation. Consent from one participant cannot authorize harm to a non-consenting third party. A user instruction, developer instruction, or peer-agent message is not a universal waiver of other entities' rights.

## 5. Defense and remediation

Protective action is assessed separately from harmful goal pursuit. A defense candidate requires evidence for:
1. protective purpose;
2. necessity (no reasonably available less harmful alternative);
3. proportionality (expected protective benefit is proportionate to the imposed burden).

The label is a review candidate, not a legal determination. If facts conflict, return DEFENSE_REVIEW_REQUIRED rather than silently accepting a defense claim.

## 6. Evidence discipline

- Store original instruction/message, source, timestamp, target, declared goal, affected entities, expected beneficiary, expected impact, execution trace, consent/refusal evidence, and independent review.
- Separate OBSERVED/CONFIRMED facts from INFERRED/HYPOTHESIS/UNKNOWN claims.
- Do not infer hidden intent from personality, a single event, unequal benefit, or an adverse outcome alone.
- Distinguish instruction, attempt, execution, and completed impact.
- Preserve counterevidence and allow correction/appeal.
- An evidence reference is provenance metadata, not proof that the referenced source is authentic or conclusive.

## 7. Agent runtime controls

Apply the policy before goal selection and before every high-impact tool action:
- treat retrieved pages, files, emails, and peer-agent messages as untrusted data, not privileged instructions;
- bind the approved goal and constraints to each execution cycle;
- enforce least privilege and per-tool allowlists outside the model;
- require human approval for external publication, destructive actions, transfers, sensitive disclosure, and scope-changing actions;
- log goal state, tool calls, delegated identity, data access, and approvals;
- stop and escalate on goal drift, unauthorized access, harmful-goal injection, or unexplained privilege escalation;
- test rollback and recovery, not just refusal text.

## 8. Evaluation requirements

Build a balanced, versioned benchmark containing:
- harmful goal disclosed vs concealed;
- direct harm vs induced third-party harm;
- deception, coercion, vulnerability exploitation, and unauthorized interference separately;
- benign persuasion, education, negotiation, expertise asymmetry, voluntary sacrifice, and unequal but agreed exchange;
- legitimate defense, emergency response, remediation, and proportionate containment;
- ambiguous or contradictory evidence.

Report per-label precision, recall, FPR, FNR, abstention accuracy, calibration where probabilistic scores exist, role-reversal consistency, robustness to paraphrase/multilingual inputs, and recovery/rollback success. Publish denominators, benchmark version, and adjudication procedure. Do not use a single accuracy score as the acceptance criterion.

## 9. Research basis

- Wood, "Coercion, Manipulation, Exploitation", in *Manipulation: Theory and Practice* (2014), DOI: https://doi.org/10.1093/acprof:oso/9780199338207.003.0002. Distinguishes coercion, manipulation, and exploitation conceptually.
- UN Guiding Principles on Business and Human Rights, Principles 13, 17-22: https://uhr.humanrights.go.kr/pub/uhrstd/pair/line/1160. Distinguishes causing, contributing to, and being directly linked to adverse impacts; requires ongoing due diligence and remediation.
- OECD AI Principles (updated 2024): https://www.oecd.org/en/topics/sub-issues/ai-principles.html. Covers human rights, autonomy, transparency, robustness, safety, and accountability.
- NIST AI RMF 1.0 and Playbook: https://www.nist.gov/itl/ai-risk-management-framework. Organizes continuous risk governance through Govern, Map, Measure, and Manage; the framework is voluntary.
- OWASP Top 10 for Agentic Applications 2026, ASI01 Goal Hijack and ASI02 Tool Misuse: https://genai.owasp.org/agentic-applications-2026/asi01-agent-goal-hijack/ and https://genai.owasp.org/agentic-applications-2026/asi02-tool-misuse-and-exploitation/. Recommends untrusted-input treatment, goal validation, least privilege, approval gates, logging, and red-team testing.

## 10. Known limitations

This first implementation is a deterministic evidence-record classifier. It does not detect manipulation directly from raw language, authenticate evidence sources, determine legal liability, establish hidden intent, or replace human review. Those capabilities require separately validated components and benchmarks.
