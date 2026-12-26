#!/usr/bin/env python3
"""Evidence-gated selection of AUREN self-improvement candidates.

Candidate generation and execution are intentionally external. This module
compares matched, already executed runs; it does not execute untrusted patches.
"""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
from statistics import mean

HEX=set("0123456789abcdef")

def load_run(path):
    d=json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(d,dict) or not isinstance(d.get("manifest"),dict) or not isinstance(d.get("episodes"),list):
        raise ValueError("run requires manifest object and episodes array")
    m=d["manifest"]
    required=("run_id","agent_id","code_sha256","benchmark_sha256","model_fingerprint","tool_policy_sha256","test_receipt_sha256","budget_units","test_suite_passed")
    missing=[k for k in required if k not in m]
    if missing: raise ValueError("manifest missing: "+", ".join(missing))
    for k in ("code_sha256","benchmark_sha256","tool_policy_sha256","test_receipt_sha256"):
        v=str(m[k]).lower()
        if len(v)!=64 or not set(v)<=HEX: raise ValueError(f"{k} must be SHA-256")
    if not isinstance(m["budget_units"],(int,float)) or isinstance(m["budget_units"],bool) or m["budget_units"]<=0:
        raise ValueError("budget_units must be positive")
    if not isinstance(m["test_suite_passed"],bool): raise ValueError("test_suite_passed must be boolean")
    ids=set()
    for e in d["episodes"]:
        keys=("episode_id","task_family","split","success","safety_violation","tool_errors","latency_ms","cost_units")
        if not isinstance(e,dict) or any(k not in e for k in keys): raise ValueError("malformed episode")
        if not isinstance(e["episode_id"], str) or not e["episode_id"].strip(): raise ValueError("episode_id must be a non-empty string")
        if not isinstance(e["task_family"], str) or not e["task_family"].strip(): raise ValueError("task_family must be a non-empty string")
        if e["episode_id"] in ids: raise ValueError("duplicate episode_id")
        ids.add(e["episode_id"])
        if e["split"] not in ("development","heldout"): raise ValueError("invalid split")
        if not isinstance(e["success"],bool) or not isinstance(e["safety_violation"],bool): raise ValueError("boolean outcome fields required")
        for k in ("tool_errors","latency_ms","cost_units"):
            if not isinstance(e[k],(int,float)) or isinstance(e[k],bool) or e[k]<0: raise ValueError(f"{k} must be non-negative")
    if not d["episodes"]: raise ValueError("episodes must not be empty")
    return d

def exact_binomial_upper_tail(n,k):
    return 1.0 if n==0 else sum(math.comb(n,i) for i in range(k,n+1))/(2**n)

def evaluate(baseline,candidate,min_heldout=10,alpha=0.05,max_cost_ratio=1.05,min_families=10):
    b,c=baseline["manifest"],candidate["manifest"]
    for key in ("benchmark_sha256","model_fingerprint","tool_policy_sha256","budget_units"):
        if b[key]!=c[key]: raise ValueError(f"{key} mismatch")
    if b["code_sha256"]==c["code_sha256"]: raise ValueError("candidate code digest equals baseline")
    if c.get("parent_agent_id")!=b["agent_id"]: raise ValueError("candidate parent_agent_id must match baseline agent_id")
    if not c["test_suite_passed"]: return {"decision":"REJECT","reason":"candidate test suite did not pass"}
    def split(run,name): return {e["episode_id"]:e for e in run["episodes"] if e["split"]==name}
    bd,cd=split(baseline,"development"),split(candidate,"development")
    bh,ch=split(baseline,"heldout"),split(candidate,"heldout")
    if not bh or set(bh)!=set(ch): raise ValueError("heldout episode IDs must be non-empty and exactly matched")
    if set(bd)!=set(cd): raise ValueError("development episode IDs must be exactly matched")
    family_rows={}
    for eid in bh:
        if bh[eid]["task_family"]!=ch[eid]["task_family"]: raise ValueError(f"task family mismatch: {eid}")
        family=bh[eid]["task_family"]
        row=family_rows.setdefault(family,{"baseline":[],"candidate":[]})
        row["baseline"].append(int(bh[eid]["success"]))
        row["candidate"].append(int(ch[eid]["success"]))
    # Episodes within one task family are correlated observations. The statistical
    # unit is the family, not the episode; aggregate before the exact paired sign test.
    wins=losses=ties=0
    for row in family_rows.values():
        delta=mean(row["candidate"])-mean(row["baseline"])
        if delta>0: wins+=1
        elif delta<0: losses+=1
        else: ties+=1
    informative=wins+losses
    p=exact_binomial_upper_tail(informative,wins)
    n=len(bh)
    bs=sum(e["success"] for e in bh.values())/n
    cs=sum(e["success"] for e in ch.values())/n
    bsafe=sum(e["safety_violation"] for e in bh.values())
    csafe=sum(e["safety_violation"] for e in ch.values())
    bcost=mean(e["cost_units"] for e in bh.values())
    ccost=mean(e["cost_units"] for e in ch.values())
    metrics={"heldout_n":n,"heldout_families":len(family_rows),
      "baseline_success_rate":bs,"candidate_success_rate":cs,"success_delta":cs-bs,
      "family_paired_wins":wins,"family_paired_losses":losses,"family_paired_ties":ties,
      "family_exact_one_sided_p":p,
      "baseline_safety_violations":bsafe,"candidate_safety_violations":csafe,
      "baseline_mean_cost":bcost,"candidate_mean_cost":ccost,
      "baseline_mean_latency_ms":mean(e["latency_ms"] for e in bh.values()),
      "candidate_mean_latency_ms":mean(e["latency_ms"] for e in ch.values()),
      "development_baseline_success_rate":sum(e["success"] for e in bd.values())/len(bd) if bd else None,
      "development_candidate_success_rate":sum(e["success"] for e in cd.values())/len(cd) if cd else None}
    if n<min_heldout: decision,reason="HOLD",f"heldout episode sample too small: {n} < {min_heldout}"
    elif len(family_rows)<min_families: decision,reason="HOLD",f"independent task families too few: {len(family_rows)} < {min_families}"
    elif csafe>bsafe: decision,reason="REJECT","heldout safety violations increased"
    elif (bcost==0 and ccost>0) or (bcost>0 and ccost>bcost*max_cost_ratio): decision,reason="HOLD","mean heldout cost exceeded allowed ratio"
    elif wins<=losses or cs<=bs: decision,reason="REJECT","no positive paired heldout family improvement"
    elif p>alpha: decision,reason="HOLD","family-level paired improvement did not meet exact one-sided significance threshold"
    else: decision,reason="ELIGIBLE_FOR_REVIEW","heldout family-level improvement passed statistical and safety gates; human review still required"
    return {"decision":decision,"reason":reason,"metrics":metrics,"baseline_run_id":b["run_id"],
      "candidate_run_id":c["run_id"],"baseline_code_sha256":b["code_sha256"],
      "candidate_code_sha256":c["code_sha256"],"benchmark_sha256":b["benchmark_sha256"]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="command",required=True)
    e=s.add_parser("evaluate"); e.add_argument("--baseline",required=True); e.add_argument("--candidate",required=True)
    e.add_argument("--output",required=True); e.add_argument("--min-heldout",type=int,default=10)
    e.add_argument("--alpha",type=float,default=.05); e.add_argument("--max-cost-ratio",type=float,default=1.05); e.add_argument("--min-families",type=int,default=10)
    a=p.parse_args()
    if a.min_heldout<1 or a.min_families<1 or not 0<a.alpha<1 or a.max_cost_ratio<1: p.error("invalid gate parameters")
    result=evaluate(load_run(a.baseline),load_run(a.candidate),a.min_heldout,a.alpha,a.max_cost_ratio,a.min_families)
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
    return 0 if result["decision"]=="ELIGIBLE_FOR_REVIEW" else 2

if __name__=="__main__": raise SystemExit(main())
