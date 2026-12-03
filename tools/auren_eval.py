#!/usr/bin/env python3
"""Deterministic metrics for manually judged AUREN retrieval benchmark cases."""
import argparse, json, math
from pathlib import Path
def dcg(items, relevant, k):
    return sum((1.0 if item in relevant else 0.0)/math.log2(i+2) for i,item in enumerate(items[:k]))
def score(case,k):
    gold=set(case.get('gold_relevant',[])); ranked=list(case.get('retrieved',[]))
    hits=[x for x in ranked[:k] if x in gold]
    precision=len(hits)/k if k else 0.0
    recall=len(set(hits))/len(gold) if gold else None
    f1=(2*precision*recall/(precision+recall)) if recall is not None and precision+recall else 0.0
    rr=next((1.0/(i+1) for i,x in enumerate(ranked[:k]) if x in gold),0.0)
    ideal=sorted([1.0]*min(len(gold),k),reverse=True)
    idcg=sum(v/math.log2(i+2) for i,v in enumerate(ideal))
    ndcg=dcg(ranked,gold,k)/idcg if idcg else None
    cg=set(case.get('gold_contradictions',[])); cr=set(case.get('retrieved_contradictions',[]))
    contradiction_recall=(len(cg & cr)/len(cg)) if cg else None
    return {'query_id':case.get('query_id',''),'gold_count':len(gold),'retrieved_count':len(ranked),'precision_at_k':precision,'recall_at_k':recall,'f1_at_k':f1,'reciprocal_rank':rr,'ndcg_at_k':ndcg,'contradiction_recall':contradiction_recall}
def mean(values):
    xs=[x for x in values if x is not None]
    return sum(xs)/len(xs) if xs else None
def evaluate(cases,k):
    rows=[score(c,k) for c in cases]
    keys=['precision_at_k','recall_at_k','f1_at_k','reciprocal_rank','ndcg_at_k','contradiction_recall']
    return {'k':k,'case_count':len(rows),'macro_metrics':{key:mean([r[key] for r in rows]) for key in keys},'cases':rows,'limitations':['Metrics are only valid against a manually curated, versioned relevance/contradiction gold set.','An unjudged result is not automatically irrelevant.','This evaluator does not measure source independence, factual correctness, or citation entailment.']}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True);p.add_argument('--k',type=int,default=10);p.add_argument('--output')
    a=p.parse_args()
    if a.k<1: p.error('--k must be >= 1')
    cases=[json.loads(line) for line in Path(a.input).read_text(encoding='utf-8').splitlines() if line.strip()]
    result=evaluate(cases,a.k); rendered=json.dumps(result,ensure_ascii=False,indent=2)
    if a.output: Path(a.output).write_text(rendered+'\n',encoding='utf-8')
    print(rendered)
if __name__=='__main__':main()
