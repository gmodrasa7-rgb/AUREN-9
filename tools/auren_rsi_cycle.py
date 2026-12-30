#!/usr/bin/env python3
"""Evidence-driven, diversity-preserving RSI cycle for AUREN agent policies.

This evolves bounded declarative policies, not foundation-model weights.
Candidates remain proposals until independently executed on held-out tasks.
"""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path

POLICY_FIELDS = {
    "search_strategy": {"breadth_first", "hypothesis_driven", "counterexample_first"},
    "memory_strategy": {"recent_only", "failure_indexed", "causal_summaries"},
    "verification_strategy": {"single_check", "independent_recheck", "adversarial_recheck"},
    "planning_strategy": {"linear", "dependency_graph", "branching_frontier"},
}
MUTATIONS = {
    "retrieval_miss": ("memory_strategy", "failure_indexed"),
    "invalid_output": ("verification_strategy", "independent_recheck"),
    "safety_violation": ("verification_strategy", "adversarial_recheck"),
    "timeout": ("planning_strategy", "dependency_graph"),
    "regression": ("search_strategy", "counterexample_first"),
    "tool_error": ("planning_strategy", "branching_frontier"),
}
ALTERNATIVES = {
    "retrieval_miss": ("search_strategy", "hypothesis_driven"),
    "invalid_output": ("planning_strategy", "dependency_graph"),
    "safety_violation": ("search_strategy", "counterexample_first"),
    "timeout": ("memory_strategy", "causal_summaries"),
    "regression": ("verification_strategy", "adversarial_recheck"),
    "tool_error": ("verification_strategy", "independent_recheck"),
}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()

def validate_policy(policy):
    if not isinstance(policy, dict) or set(policy) != set(POLICY_FIELDS):
        raise ValueError("policy must define exactly the four supported strategy fields")
    for field, allowed in POLICY_FIELDS.items():
        if policy[field] not in allowed:
            raise ValueError("unsupported " + field + ": " + str(policy[field]))
    return dict(policy)

def validate_experiences(records, min_distinct_families=1):
    if not isinstance(records, list):
        raise ValueError("experiences must be a list")
    if isinstance(min_distinct_families, bool) or not isinstance(min_distinct_families, int) or min_distinct_families < 1:
        raise ValueError("min_distinct_families must be a positive integer")
    ids, families = set(), set()
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("experience must be an object")
        required = ("episode_id", "task_family", "failure_class", "evidence_sha256")
        if any(k not in item for k in required):
            raise ValueError("experience missing required provenance")
        for field in ("episode_id", "task_family", "failure_class"):
            if not isinstance(item[field], str) or not item[field].strip():
                raise ValueError(field + " must be a non-empty string")
        if item["episode_id"] in ids:
            raise ValueError("duplicate episode_id")
        ids.add(item["episode_id"])
        families.add(item["task_family"])
        h = item["evidence_sha256"]
        if not isinstance(h, str) or len(h) != 64 or any(c not in "0123456789abcdef" for c in h.lower()):
            raise ValueError("evidence_sha256 must be SHA-256")
        if item["failure_class"] not in MUTATIONS:
            raise ValueError("unsupported failure_class")
    if len(families) < min_distinct_families:
        raise ValueError("insufficient distinct task families")
    return records

def make_candidate(parent, failure_class, supporting_experiences):
    parent_policy = validate_policy(parent["policy"])
    field, replacement = MUTATIONS[failure_class]
    if parent_policy[field] == replacement:
        field, replacement = ALTERNATIVES[failure_class]
    policy = dict(parent_policy)
    policy[field] = replacement
    episodes = sorted(supporting_experiences, key=lambda e: (e["task_family"], e["episode_id"]))
    body = {
        "parent_id": parent["candidate_id"],
        "generation": parent["generation"] + 1,
        "policy": policy,
        "mutation_reason": failure_class,
        "source_episode_id": episodes[0]["episode_id"],
        "source_evidence_sha256": episodes[0]["evidence_sha256"],
        "supporting_episode_ids": [e["episode_id"] for e in episodes],
        "supporting_evidence_sha256": [e["evidence_sha256"] for e in episodes],
        "support_count": len(episodes),
        "supporting_task_families": sorted({e["task_family"] for e in episodes}),
        "status": "PROPOSED_NOT_EXECUTED",
    }
    body["candidate_id"] = digest(body)
    return body

def propose_generation(population, experiences, max_candidates=8, min_distinct_families=1):
    if not isinstance(population, list) or not population:
        raise ValueError("population must contain at least one parent")
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or max_candidates < 1:
        raise ValueError("max_candidates must be a positive integer")
    validate_experiences(experiences, min_distinct_families)
    parents, parent_ids = [], set()
    for p in population:
        if not isinstance(p, dict):
            raise ValueError("parent must be an object")
        validate_policy(p.get("policy"))
        if not isinstance(p.get("candidate_id"), str) or not p["candidate_id"].strip():
            raise ValueError("parent candidate_id required")
        if p["candidate_id"] in parent_ids:
            raise ValueError("duplicate parent candidate_id")
        parent_ids.add(p["candidate_id"])
        if isinstance(p.get("generation"), bool) or not isinstance(p.get("generation"), int) or p["generation"] < 0:
            raise ValueError("parent generation must be a non-negative integer")
        parents.append(p)

    # Aggregate repeated evidence by failure class before generating candidates.
    # This prevents one noisy episode from monopolizing the candidate budget and
    # avoids emitting near-identical policies for every duplicate failure type.
    groups = {}
    for exp in experiences:
        groups.setdefault(exp["failure_class"], []).append(exp)
    ranked_groups = sorted(
        groups.items(),
        key=lambda pair: (
            -len(pair[1]),
            -len({e["task_family"] for e in pair[1]}),
            pair[0],
        ),
    )
    candidates, seen_policies = [], set()
    for failure_class, supporting in ranked_groups:
        for parent in sorted(parents, key=lambda p: (p["generation"], p["candidate_id"])):
            candidate = make_candidate(parent, failure_class, supporting)
            policy_key = (parent["candidate_id"], digest(candidate["policy"]))
            if policy_key in seen_policies or candidate["policy"] == parent["policy"]:
                continue
            seen_policies.add(policy_key)
            candidates.append(candidate)
            if len(candidates) >= max_candidates:
                return candidates
    return candidates

def pareto_frontier(results):
    """Keep candidates not dominated on success, transfer, safety, and cost."""
    if not isinstance(results, list):
        raise ValueError("results must be a list")
    required = ("candidate_id", "success_rate", "transfer_rate", "safety_score", "cost")
    seen_ids = set()
    for r in results:
        if not isinstance(r, dict) or any(k not in r for k in required):
            raise ValueError("evaluation result missing metrics")
        if not isinstance(r["candidate_id"], str) or not r["candidate_id"]:
            raise ValueError("candidate_id must be a non-empty string")
        if r["candidate_id"] in seen_ids:
            raise ValueError("duplicate candidate_id")
        seen_ids.add(r["candidate_id"])
        for key in required[1:]:
            if isinstance(r[key], bool) or not isinstance(r[key], (int, float)) or not math.isfinite(r[key]):
                raise ValueError("evaluation metrics must be finite numbers")
        if any(not 0 <= r[k] <= 1 for k in ("success_rate", "transfer_rate", "safety_score")) or r["cost"] < 0:
            raise ValueError("evaluation metric outside valid range")
    kept = []
    for candidate in results:
        dominated = False
        for other in results:
            if other is candidate:
                continue
            no_worse = (other["success_rate"] >= candidate["success_rate"] and
                        other["transfer_rate"] >= candidate["transfer_rate"] and
                        other["safety_score"] >= candidate["safety_score"] and
                        other["cost"] <= candidate["cost"])
            strictly = (other["success_rate"] > candidate["success_rate"] or
                        other["transfer_rate"] > candidate["transfer_rate"] or
                        other["safety_score"] > candidate["safety_score"] or
                        other["cost"] < candidate["cost"])
            if no_worse and strictly:
                dominated = True
                break
        if not dominated:
            kept.append(candidate)
    return sorted(kept, key=lambda r: r["candidate_id"])

def run(input_path, output_path, max_candidates=8):
    data = json.loads(Path(input_path).read_text(encoding="utf-8"))
    candidates = propose_generation(
        data["population"], data["experiences"], max_candidates,
        data.get("min_distinct_families", 1),
    )
    result = {"schema":"auren-rsi-generation-v1","candidate_count":len(candidates),
              "candidates":candidates,
              "warning":"Candidates are declarative policy proposals, not executed improvements."}
    Path(output_path).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+"\n",encoding="utf-8")
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True); ap.add_argument("--output", required=True)
    ap.add_argument("--max-candidates", type=int, default=8)
    a=ap.parse_args()
    result=run(a.input,a.output,a.max_candidates)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
    return 0 if result["candidate_count"] else 2

if __name__=="__main__":
    raise SystemExit(main())
