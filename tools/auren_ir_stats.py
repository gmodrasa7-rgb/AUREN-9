#!/usr/bin/env python3
"""Paired group-level inference for AUREN retrieval results.

Estimand: unweighted mean of within-group mean paired differences.
Groups are the independent resampling units. Mixed judgment modes require
separate analysis. All comparison metadata and cutoffs must match.
"""
from __future__ import annotations
import argparse, itertools, json, math, random, statistics
from pathlib import Path
from typing import Mapping


def _quantile(values: list[float], p: float) -> float:
    ordered=sorted(values)
    if len(ordered)==1: return ordered[0]
    x=(len(ordered)-1)*p; lo=math.floor(x); hi=math.ceil(x)
    return ordered[lo] if lo==hi else ordered[lo]*(1-(x-lo))+ordered[hi]*(x-lo)


def paired_group_bootstrap(baseline: Mapping[str,float], candidate: Mapping[str,float],
    group_by_case: Mapping[str,str], *, iterations=10000, permutations=10000,
    confidence=0.95, seed=0) -> dict:
    keys=set(baseline)
    if not keys or keys!=set(candidate) or keys!=set(group_by_case):
        raise ValueError("baseline, candidate, and group IDs must have identical non-empty case IDs")
    if iterations<1 or permutations<1: raise ValueError("iterations and permutations must be >= 1")
    if not 0<confidence<1: raise ValueError("confidence must be between 0 and 1")
    if any(not isinstance(group_by_case[k],str) or not group_by_case[k].strip() for k in keys):
        raise ValueError("every case must have a non-empty split_group_id")
    if any(not math.isfinite(float(s[k])) for s in (baseline,candidate) for k in keys):
        raise ValueError("all metric values must be finite numbers")
    grouped={}
    for k in sorted(keys):
        grouped.setdefault(group_by_case[k],[]).append(float(candidate[k])-float(baseline[k]))
    diffs=[statistics.mean(grouped[g]) for g in sorted(grouped)]
    n=len(diffs)
    if n<2: raise ValueError("at least 2 independent groups are required for group-level inference")
    estimate=statistics.mean(diffs); rng=random.Random(seed)
    boot=[statistics.mean(diffs[rng.randrange(n)] for _ in range(n)) for _ in range(iterations)]
    alpha=(1-confidence)/2; observed=abs(estimate)
    if n<=16:
        vals=[abs(statistics.mean(x*s for x,s in zip(diffs,signs)))
              for signs in itertools.product((-1.0,1.0),repeat=n)]
        p=sum(v>=observed-1e-15 for v in vals)/len(vals)
        method="exact_group_sign_flip"; count=len(vals)
    else:
        extreme=0
        for _ in range(permutations):
            v=abs(statistics.mean(x if rng.getrandbits(1) else -x for x in diffs))
            extreme += v>=observed-1e-15
        p=(extreme+1)/(permutations+1); method="monte_carlo_group_sign_flip"; count=permutations
    return {"effect":"candidate_minus_baseline",
      "estimand":"unweighted_mean_of_group_mean_paired_differences",
      "mean_group_paired_difference":estimate,"confidence_level":confidence,
      "group_bootstrap_ci":[_quantile(boot,alpha),_quantile(boot,1-alpha)],
      "paired_group_randomization_p_two_sided":p,"permutation_method":method,
      "permutations_evaluated":count,"cases":len(keys),"groups":n,
      "iterations":iterations,"seed":seed,"resampling_unit":"split_group_id",
      "small_group_count_warning":n<20,"randomization_null":"paired group differences are sign-symmetric under the null"}


def _case_metrics(row:dict,index:str)->dict:
    field="metrics" if index=="shared" else "memory_isolated_metrics"
    value=row.get(field)
    if not isinstance(value,dict):
        raise ValueError(f"case {row.get('case_id')} has no {field} for index={index}")
    return value


def compare_result_files(baseline_path:Path,candidate_path:Path,metric:str,*,
    iterations=10000,permutations=10000,confidence=0.95,seed=0,
    judgment_mode=None,baseline_index="shared",candidate_index="shared")->dict:
    left=json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    right=json.loads(Path(candidate_path).read_text(encoding="utf-8"))
    for f in ("database_sha256","dataset_sha256","benchmark","version","scope"):
        if left.get(f) is None or left.get(f)!=right.get(f):
            raise ValueError(f"{f} must match and be present in both result files")
    def get_k(doc):
        k=doc.get("metrics",{}).get("k")
        if not isinstance(k,int) or isinstance(k,bool) or k<1:
            raise ValueError("each result file must contain a positive integer metrics.k")
        return k
    lk,rk=get_k(left),get_k(right)
    if lk!=rk: raise ValueError(f"cutoff K differs: baseline={lk}, candidate={rk}")
    if baseline_index not in ("shared","memory-isolated") or candidate_index not in ("shared","memory-isolated"):
        raise ValueError("index must be 'shared' or 'memory-isolated'")
    def unpack(doc,index):
        rows=doc.get("cases")
        if not isinstance(rows,list) or not rows: raise ValueError("each result file must contain non-empty cases")
        out={}
        for row in rows:
            cid=row.get("case_id")
            if not isinstance(cid,str) or not cid or cid in out: raise ValueError("case IDs must be unique non-empty strings")
            group=row.get("split_group_id")
            if not isinstance(group,str) or not group.strip(): raise ValueError(f"case {cid} missing split_group_id")
            m=_case_metrics(row,index); mode=m.get("judgment_mode")
            if not isinstance(mode,str) or not mode: raise ValueError(f"case {cid} missing judgment_mode")
            if metric not in m or m[metric] is None: raise ValueError(f"case {cid} has no metric {metric}")
            try: score=float(m[metric])
            except (TypeError,ValueError) as e: raise ValueError(f"case {cid} metric {metric} is not numeric") from e
            if not math.isfinite(score): raise ValueError(f"case {cid} metric {metric} is not finite")
            out[cid]={"score":score,"group":group,"mode":mode,
                      "bpref_is_full_ranking":m.get("bpref_is_full_ranking")}
        return out
    a,b=unpack(left,baseline_index),unpack(right,candidate_index)
    if set(a)!=set(b): raise ValueError("baseline and candidate must contain exactly the same case IDs")
    if any(a[k]["group"]!=b[k]["group"] for k in a): raise ValueError("split_group_id assignments differ")
    if any(a[k]["mode"]!=b[k]["mode"] for k in a): raise ValueError("judgment modes differ within paired case IDs")
    modes={a[k]["mode"] for k in a}|{b[k]["mode"] for k in b}
    if judgment_mode is None:
        if len(modes)!=1: raise ValueError("mixed judgment modes require --judgment-mode and separate analysis")
        judgment_mode=next(iter(modes))
    if judgment_mode not in modes: raise ValueError(f"judgment_mode {judgment_mode!r} absent")
    selected=[k for k in a if a[k]["mode"]==judgment_mode and b[k]["mode"]==judgment_mode]
    if not selected: raise ValueError(f"no paired cases for judgment_mode {judgment_mode!r}")
    if judgment_mode=="INCOMPLETE_POOLED_JUDGMENTS":
        if metric not in ("bpref","bpref_at_k"):
            raise ValueError("incomplete pooled judgments support inferential comparison only with bpref or bpref_at_k")
        if metric=="bpref" and any(a[k]["bpref_is_full_ranking"] is not True or
                                    b[k]["bpref_is_full_ranking"] is not True for k in selected):
            raise ValueError("bpref requires complete retrieval rankings for every paired case")
    result=paired_group_bootstrap({k:a[k]["score"] for k in selected},
      {k:b[k]["score"] for k in selected},{k:a[k]["group"] for k in selected},
      iterations=iterations,permutations=permutations,confidence=confidence,seed=seed)
    return {"metric":metric,"judgment_mode":judgment_mode,
      "baseline_index":baseline_index,"candidate_index":candidate_index,"cutoff_k":lk,
      "benchmark":left["benchmark"],"benchmark_version":left["version"],"scope":left["scope"],
      "baseline_file":str(baseline_path),"candidate_file":str(candidate_path),
      "database_sha256":left["database_sha256"],"dataset_sha256":left["dataset_sha256"],**result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True); p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--metric",default="hit"); p.add_argument("--iterations",type=int,default=10000)
    p.add_argument("--permutations",type=int,default=10000); p.add_argument("--confidence",type=float,default=.95)
    p.add_argument("--seed",type=int,default=0); p.add_argument("--judgment-mode")
    p.add_argument("--baseline-index",choices=("shared","memory-isolated"),default="shared")
    p.add_argument("--candidate-index",choices=("shared","memory-isolated"),default="shared")
    a=p.parse_args()
    r=compare_result_files(a.baseline,a.candidate,a.metric,iterations=a.iterations,
      permutations=a.permutations,confidence=a.confidence,seed=a.seed,judgment_mode=a.judgment_mode,
      baseline_index=a.baseline_index,candidate_index=a.candidate_index)
    print(json.dumps(r,ensure_ascii=False,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
