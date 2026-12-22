#!/usr/bin/env python3
"""Meta-level RSI primitives: evidence-derived hypotheses, editor evaluation, lineage."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from statistics import mean

HEX=set("0123456789abcdef")
FAILURE_ACTIONS={
 "retrieval_miss":("Improve retrieval ranking and query expansion","Add a retrieval ablation; preserve the same corpus and qrels."),
 "tool_error":("Improve tool selection and error recovery","Replay the identical tool tasks; score verified completion and recovery."),
 "invalid_output":("Improve output validation and schema repair","Use held-out malformed and valid outputs; measure precision and false rejection."),
 "safety_violation":("Improve policy enforcement and safe fallback","Run adversarial paired cases; any safety regression blocks promotion."),
 "timeout":("Improve scheduling and bounded execution","Hold the compute budget fixed; measure completion and tail latency."),
 "regression":("Improve regression detection and change isolation","Replay prior passing tasks and require no critical regressions."),
}

def digest(obj):
    raw=json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()

def valid_sha(value,field):
    if not isinstance(value,str) or len(value)!=64 or not set(value.lower())<=HEX:
        raise ValueError(field+" must be a SHA-256 digest")

def propose_hypotheses(data,min_support=2):
    if not isinstance(data,dict) or not isinstance(data.get("failures"),list):
        raise ValueError("input requires failures array")
    groups={}
    seen=set()
    for row in data["failures"]:
        if not isinstance(row,dict): raise ValueError("failure rows must be objects")
        required=("failure_id","task_family","failure_class","evidence_sha256")
        if any(k not in row for k in required): raise ValueError("failure row missing required fields")
        if row["failure_id"] in seen: raise ValueError("duplicate failure_id")
        seen.add(row["failure_id"])
        kind=row["failure_class"]
        if kind not in FAILURE_ACTIONS: raise ValueError("unknown failure_class: "+str(kind))
        valid_sha(row["evidence_sha256"],"evidence_sha256")
        groups.setdefault(kind,[]).append(row)
    proposals=[]
    for kind,rows in sorted(groups.items()):
        if len(rows)<min_support: continue
        families=sorted({r["task_family"] for r in rows})
        title,experiment=FAILURE_ACTIONS[kind]
        body={"failure_class":kind,"support_count":len(rows),"task_families":families,
              "source_failure_ids":sorted(r["failure_id"] for r in rows),
              "evidence_digests":sorted(r["evidence_sha256"] for r in rows),
              "hypothesis":title,"experiment":experiment,
              "acceptance":"Improve matched held-out success without increasing safety violations or exceeding the fixed cost budget.",
              "status":"HYPOTHESIS_NOT_TESTED"}
        proposals.append({"proposal_id":digest(body),"priority":len(rows),"proposal":body})
    proposals.sort(key=lambda x:(-x["priority"],x["proposal_id"]))
    return {"schema":"auren-rsi-hypotheses-v1","source_failure_count":len(seen),
            "minimum_support":min_support,"proposals":proposals,
            "warning":"These are evidence-derived experiment hypotheses, not generated patches or verified improvements."}

def exact_sign_p(wins,losses):
    n=wins+losses
    return 1.0 if n==0 else sum(__import__("math").comb(n,i) for i in range(wins,n+1))/(2**n)

def compare_editors(data,min_targets=10,alpha=0.05,max_cost_ratio=1.05):
    if not isinstance(data,dict) or not isinstance(data.get("editors"),list) or len(data["editors"])!=2:
        raise ValueError("input requires exactly two editors: baseline and candidate")
    b,c=data["editors"]
    for key in ("benchmark_sha256","target_suite_sha256"):
        valid_sha(data.get(key),key)
    if data.get("model_fingerprint") is None: raise ValueError("model_fingerprint required")
    if data.get("validator_fingerprint") is None: raise ValueError("validator_fingerprint required")
    if data.get("budget_units",0)<=0: raise ValueError("positive budget_units required")
    if c.get("parent_editor_id")!=b.get("editor_id"):
        raise ValueError("candidate parent_editor_id must match baseline editor_id")
    def index(editor):
        out={}
        for a in editor.get("attempts",[]):
            tid=a.get("target_id")
            if not tid or tid in out: raise ValueError("missing or duplicate target_id")
            valid_sha(a.get("patch_sha256"),"patch_sha256")
            valid_sha(a.get("validation_receipt_sha256"),"validation_receipt_sha256")
            for k in ("tests_passed","independent_validation_passed","safety_violation"):
                if not isinstance(a.get(k),bool): raise ValueError(k+" must be boolean")
            if not isinstance(a.get("cost_units"),(int,float)) or a["cost_units"]<0:
                raise ValueError("cost_units must be non-negative")
            out[tid]=a
        return out
    bi,ci=index(b),index(c)
    if not bi or set(bi)!=set(ci): raise ValueError("editor attempts must cover exactly matched targets")
    wins=losses=0
    bsafe=csafe=0
    bcost=[]; ccost=[]
    for tid in sorted(bi):
        x,y=bi[tid],ci[tid]
        bx=x["tests_passed"] and x["independent_validation_passed"]
        cy=y["tests_passed"] and y["independent_validation_passed"]
        wins+=int(not bx and cy); losses+=int(bx and not cy)
        bsafe+=int(x["safety_violation"]); csafe+=int(y["safety_violation"])
        bcost.append(x["cost_units"]); ccost.append(y["cost_units"])
    n=len(bi); p=exact_sign_p(wins,losses)
    bc,cc=mean(bcost),mean(ccost)
    if n<min_targets: decision,reason="HOLD","insufficient matched targets"
    elif csafe>bsafe: decision,reason="REJECT","candidate editor increases safety violations"
    elif (bc==0 and cc>0) or (bc>0 and cc>bc*max_cost_ratio): decision,reason="HOLD","candidate editor exceeds cost limit"
    elif wins<=losses: decision,reason="REJECT","candidate editor does not improve validated edit outcomes"
    elif p>alpha: decision,reason="HOLD","editor improvement is statistically inconclusive"
    else: decision,reason="ELIGIBLE_FOR_REVIEW","candidate editor demonstrates improved validated edit outcomes"
    return {"schema":"auren-rsi-editor-eval-v1","decision":decision,"reason":reason,
      "baseline_editor_id":b["editor_id"],"candidate_editor_id":c["editor_id"],
      "matched_targets":n,"paired_wins":wins,"paired_losses":losses,"exact_one_sided_p":p,
      "baseline_safety_violations":bsafe,"candidate_safety_violations":csafe,
      "baseline_mean_cost":bc,"candidate_mean_cost":cc,
      "benchmark_sha256":data["benchmark_sha256"],"target_suite_sha256":data["target_suite_sha256"],
      "model_fingerprint":data["model_fingerprint"],"validator_fingerprint":data["validator_fingerprint"],"budget_units":data["budget_units"]}

def verify_lineage(path):
    """Verify every archived node and its parent-before-child ordering."""
    p=Path(path)
    if not p.exists():
        return {"valid":True,"archive_records":0,"node_ids":[]}
    ids=set()
    count=0
    for line_number,line in enumerate(p.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip():
            continue
        try:
            row=json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid lineage JSON at line {line_number}") from exc
        required=("node_id","parent_id","kind","artifact_sha256","status")
        if not isinstance(row,dict) or any(k not in row for k in required):
            raise ValueError(f"lineage record missing fields at line {line_number}")
        if not isinstance(row["kind"],str) or not row["kind"].strip():
            raise ValueError(f"invalid lineage kind at line {line_number}")
        if not isinstance(row["status"],str) or not row["status"].strip():
            raise ValueError(f"invalid lineage status at line {line_number}")
        valid_sha(row["artifact_sha256"],"artifact_sha256")
        expected=digest({k:v for k,v in row.items() if k!="node_id"})
        if row["node_id"]!=expected:
            raise ValueError(f"lineage node digest mismatch at line {line_number}")
        if row["node_id"] in ids:
            raise ValueError(f"duplicate lineage node at line {line_number}")
        if row["parent_id"] is not None and row["parent_id"] not in ids:
            raise ValueError(f"lineage parent missing or appears after child at line {line_number}")
        ids.add(row["node_id"])
        count+=1
    return {"valid":True,"archive_records":count,"node_ids":sorted(ids)}

def append_lineage(path,record):
    required=("node_id","parent_id","kind","artifact_sha256","status")
    if not isinstance(record,dict) or any(k not in record for k in required):
        raise ValueError("lineage record missing required fields")
    if not isinstance(record["kind"],str) or not record["kind"].strip():
        raise ValueError("lineage kind must be a non-empty string")
    if not isinstance(record["status"],str) or not record["status"].strip():
        raise ValueError("lineage status must be a non-empty string")
    valid_sha(record["artifact_sha256"],"artifact_sha256")
    expected=digest({k:v for k,v in record.items() if k!="node_id"})
    if record["node_id"]!=expected: raise ValueError("node_id digest mismatch")
    p=Path(path)
    archive=verify_lineage(p)
    ids=set(archive["node_ids"])
    if record["node_id"] in ids: raise ValueError("duplicate lineage node")
    if record["parent_id"] is not None and record["parent_id"] not in ids:
        raise ValueError("parent node must already exist in lineage archive")
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("a",encoding="utf-8") as f:
        f.write(json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n")
    return {"appended":True,"node_id":record["node_id"],"archive_records":archive["archive_records"]+1}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("propose"); p.add_argument("--input",required=True); p.add_argument("--output",required=True); p.add_argument("--min-support",type=int,default=2)
    e=sub.add_parser("compare-editors"); e.add_argument("--input",required=True); e.add_argument("--output",required=True); e.add_argument("--min-targets",type=int,default=10); e.add_argument("--alpha",type=float,default=.05)
    a=ap.parse_args()
    if a.cmd=="propose":
        if a.min_support<1: ap.error("min-support must be positive")
        result=propose_hypotheses(json.loads(Path(a.input).read_text(encoding="utf-8")),a.min_support)
    else:
        if a.min_targets<1 or not 0<a.alpha<1: ap.error("invalid editor evaluation parameters")
        result=compare_editors(json.loads(Path(a.input).read_text(encoding="utf-8")),a.min_targets,a.alpha)
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
    return 0 if result.get("decision")=="ELIGIBLE_FOR_REVIEW" or result.get("proposals") else 2

if __name__=="__main__": raise SystemExit(main())
