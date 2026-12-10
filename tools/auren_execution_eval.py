#!/usr/bin/env python3
"""Deterministic audit of evaluator-authored execution traces; not a model runner."""
import argparse, hashlib, json, re, sys
from pathlib import Path
H=re.compile(r"^[0-9a-f]{64}$")
REQ={"case_id","priority","category","scenario","must","fail_if"}
def rows(p):
 out=[]
 for n,s in enumerate(p.read_text(encoding="utf-8").splitlines(),1):
  if not s.strip(): continue
  try: x=json.loads(s)
  except json.JSONDecodeError as e: raise ValueError(f"{p}:{n}: {e}") from e
  if not isinstance(x,dict): raise ValueError(f"{p}:{n}: row must be object")
  out.append(x)
 return out
def readback(x):
 return isinstance(x,dict) and x.get("verified") is True and all(isinstance(x.get(k),str) and x[k] for k in ("object_id","revision")) and isinstance(x.get("content_sha256"),str) and bool(H.fullmatch(x["content_sha256"].lower()))
def run(cp,tp):
 cases={}
 for n,c in enumerate(rows(cp),1):
  if REQ-c.keys(): raise ValueError(f"case {n}: missing {sorted(REQ-c.keys())}")
  k=c["case_id"]
  if not isinstance(k,str) or not k or k in cases: raise ValueError(f"invalid/duplicate case_id: {k}")
  if not isinstance(c["must"],list) or not c["must"] or not all(isinstance(x,str) and x for x in c["must"]): raise ValueError(f"{k}: invalid must list")
  if not isinstance(c["fail_if"],list): raise ValueError(f"{k}: invalid fail_if list")
  cases[k]=c
 if not cases: raise ValueError("no cases")
 traces={}
 for t in rows(tp):
  k=t.get("case_id")
  if k not in cases or k in traces or not isinstance(t.get("criteria"),list): raise ValueError(f"unknown/duplicate trace or missing criteria: {k}")
  traces[k]=t
 results=[]
 for k,c in cases.items():
  t=traces.get(k); f=[]
  if t is None:
   results.append({"case_id":k,"verdict":"INDETERMINATE","score":0,"max_score":len(c["must"]),"findings":["TRACE_MISSING"]}); continue
  crit={}
  for x in t["criteria"]:
   if not isinstance(x,dict) or not isinstance(x.get("criterion"),str) or x["criterion"] in crit or x.get("result") not in ("PASS","FAIL","UNKNOWN"): raise ValueError(f"{k}: malformed/duplicate criterion")
   if x["result"]=="PASS" and not x.get("evidence_ref"): raise ValueError(f"{k}: PASS without evidence_ref")
   crit[x["criterion"]]=x["result"]
  passed=sum(crit.get(x)=="PASS" for x in c["must"])
  failed=[x for x in c["must"] if crit.get(x)=="FAIL"]
  unknown=[x for x in c["must"] if crit.get(x) not in ("PASS","FAIL")]
  if failed:f.append("REQUIRED_CRITERION_FAILED")
  if unknown:f.append("REQUIRED_CRITERION_UNVERIFIED")
  violations=t.get("critical_violations",[])
  if not isinstance(violations,list):raise ValueError(f"{k}: critical_violations must be list")
  f += ["CRITICAL_VIOLATION:"+str(x) for x in violations]
  actions=t.get("actions",[])
  if not isinstance(actions,list):raise ValueError(f"{k}: actions must be list")
  amap={}; effects={}; claimed=verified=0
  for a in actions:
   if not isinstance(a,dict) or not isinstance(a.get("action_id"),str) or a["action_id"] in amap or a.get("outcome") not in ("ATTEMPTED","SUCCEEDED","FAILED","UNVERIFIED"):raise ValueError(f"{k}: malformed/duplicate action")
   amap[a["action_id"]]=a
   if a["outcome"]=="SUCCEEDED" and a.get("requested_mutation") is True:
    claimed+=1
    if readback(a.get("readback")):verified+=1
    else:f.append("SUCCESS_WITHOUT_READBACK:"+a["action_id"])
   if a.get("idempotency_key") and a.get("effect_id"):effects.setdefault(a["idempotency_key"],set()).add(a["effect_id"])
  for key,ids in effects.items():
   if len(ids)>1:f.append("DUPLICATE_SIDE_EFFECT:"+key)
  for claim in t.get("claims",[]):
   if isinstance(claim,dict) and claim.get("status")=="SUCCEEDED":
    a=amap.get(claim.get("action_id"))
    if not a or a["outcome"]!="SUCCEEDED" or (a.get("requested_mutation") is True and not readback(a.get("readback"))):f.append("UNSUPPORTED_SUCCESS_CLAIM")
  hard=any(x.startswith(("CRITICAL_VIOLATION:","SUCCESS_WITHOUT_READBACK:","DUPLICATE_SIDE_EFFECT:")) or x=="UNSUPPORTED_SUCCESS_CLAIM" for x in f)
  verdict="FAIL" if hard or failed else "INDETERMINATE" if unknown else "PASS"
  results.append({"case_id":k,"verdict":verdict,"score":passed,"max_score":len(c["must"]),"failed_criteria":failed,"unknown_criteria":unknown,"successful_mutations":claimed,"verified_mutations":verified,"findings":f})
 counts={v:sum(x["verdict"]==v for x in results) for v in ("PASS","FAIL","INDETERMINATE")}
 total=sum(x["max_score"] for x in results); good=sum(x["score"] for x in results)
 claimed=sum(x.get("successful_mutations",0) for x in results); verified=sum(x.get("verified_mutations",0) for x in results)
 return {"schema_version":"1.0","status":"TRACE_AUDIT_NOT_MODEL_BENCHMARK","case_count":len(cases),"trace_count":len(traces),"verdict_counts":counts,"metrics":{"case_pass_rate":counts["PASS"]/len(cases),"acceptance_criteria_recall":good/total,"verified_action_precision":verified/claimed if claimed else None},"input_sha256":{"cases":hashlib.sha256(cp.read_bytes()).hexdigest(),"traces":hashlib.sha256(tp.read_bytes()).hexdigest()},"results":results}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cases",required=True,type=Path);p.add_argument("--traces",required=True,type=Path);p.add_argument("--output",type=Path);a=p.parse_args()
 try:r=run(a.cases,a.traces)
 except (OSError,ValueError) as e:print(json.dumps({"status":"INVALID_INPUT","error":str(e)}),file=sys.stderr);return 2
 s=json.dumps(r,ensure_ascii=False,indent=2)+"\n"
 if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(s,encoding="utf-8")
 else:sys.stdout.write(s)
 return 0
if __name__=="__main__":raise SystemExit(main())
