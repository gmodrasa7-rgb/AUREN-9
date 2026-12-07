#!/usr/bin/env python3
"""Deterministic metrics for manually judged AUREN retrieval and evidence benchmarks."""
import argparse, json, math
from pathlib import Path

def dcg(items,relevant,k):
    return sum((1.0 if item in relevant else 0.0)/math.log2(i+2) for i,item in enumerate(items[:k]))

def _pair_set(values):
    return {(str(x.get('claim_id','')),str(x.get('source_id',''))) for x in values if isinstance(x,dict)}

def score(case,k):
    gold=set(case.get('gold_relevant',[]))
    ranked=list(dict.fromkeys(case.get('retrieved',[])))
    hits=[x for x in ranked[:k] if x in gold]
    precision=len(hits)/k if k else 0.0
    recall=len(set(hits))/len(gold) if gold else None
    f1=(2*precision*recall/(precision+recall)) if recall is not None and precision+recall else 0.0
    rr=next((1.0/(i+1) for i,x in enumerate(ranked[:k]) if x in gold),0.0)
    ideal=[1.0]*min(len(gold),k)
    idcg=sum(v/math.log2(i+2) for i,v in enumerate(ideal))
    ndcg=dcg(ranked,gold,k)/idcg if idcg else None
    cg=set(case.get('gold_contradictions',[])); cr=set(case.get('retrieved_contradictions',[]))
    contradiction_recall=(len(cg & cr)/len(cg)) if cg else None

    clusters=case.get('source_cluster_by_id') or {}
    evaluation_scope=ranked[:k]
    labelled=[x for x in evaluation_scope
              if isinstance(clusters.get(x),str) and clusters[x].strip()]
    independence_labelled=(len({clusters[x] for x in labelled})/len(labelled)) if labelled else None
    cluster_coverage=(len(labelled)/len(evaluation_scope)) if evaluation_scope else None
    # Strict whole-scope metric stays unknown unless every evaluated source is classified.
    independence=independence_labelled if evaluation_scope and len(labelled)==len(evaluation_scope) else None

    gold_pairs=_pair_set(case.get('gold_citation_pairs',[]))
    cited_pairs=_pair_set(case.get('retrieved_citation_pairs',[]))
    citation_precision=(len(gold_pairs & cited_pairs)/len(cited_pairs)) if cited_pairs else None
    citation_recall=(len(gold_pairs & cited_pairs)/len(gold_pairs)) if gold_pairs else None

    expected=case.get('gold_claim_labels') or {}
    predicted=case.get('predicted_claim_labels') or {}
    judged=[key for key in expected if key in predicted]
    correct=sum(expected[key]==predicted[key] for key in judged)
    claim_accuracy_on_judged=(correct/len(judged)) if judged else None
    claim_coverage=(len(judged)/len(expected)) if expected else None
    # Missing expected labels count as incorrect in strict benchmark accuracy.
    claim_accuracy=(correct/len(expected)) if expected else None
    missing_claim_labels=len(set(expected)-set(predicted))
    unexpected_claim_labels=len(set(predicted)-set(expected))
    union_keys=set(expected) | set(predicted)
    union_correct=sum(
        key in expected and key in predicted and expected[key]==predicted[key]
        for key in union_keys
    )
    claim_accuracy_union=(union_correct/len(union_keys)) if union_keys else None
    return {
      'query_id':case.get('query_id',''),'gold_count':len(gold),'retrieved_unique_count':len(ranked),
      'precision_at_k':precision,'recall_at_k':recall,'f1_at_k':f1,'reciprocal_rank':rr,'ndcg_at_k':ndcg,
      'contradiction_recall':contradiction_recall,
      'source_independence_ratio':independence,
      'source_independence_ratio_labeled':independence_labelled,
      'source_cluster_label_coverage_at_k':cluster_coverage,
      'source_cluster_labelled_count_at_k':len(labelled),
      'source_cluster_unlabelled_count_at_k':len(evaluation_scope)-len(labelled),
      'citation_precision':citation_precision,'citation_recall':citation_recall,
      'claim_label_accuracy':claim_accuracy,
      'claim_label_accuracy_on_judged':claim_accuracy_on_judged,\n      'claim_label_accuracy_union':claim_accuracy_union,
      'claim_label_coverage':claim_coverage,
      'missing_claim_label_count':missing_claim_labels,
      'unexpected_claim_label_count':unexpected_claim_labels
    }

def mean(values):
    xs=[x for x in values if x is not None]
    return sum(xs)/len(xs) if xs else None

def evaluate(cases,k):
    rows=[score(c,k) for c in cases]
    keys=['precision_at_k','recall_at_k','f1_at_k','reciprocal_rank','ndcg_at_k','contradiction_recall',
          'source_independence_ratio','source_independence_ratio_labeled','source_cluster_label_coverage_at_k',
          'citation_precision','citation_recall','claim_label_accuracy','claim_label_accuracy_on_judged','claim_label_accuracy_union','claim_label_coverage']
    return {'k':k,'case_count':len(rows),'macro_metrics':{key:mean([r[key] for r in rows]) for key in keys},
      'cases':rows,'limitations':[
       'Metrics require a manually curated, versioned benchmark; absent labels yield null rather than zero.',
       'Unjudged results are not automatically irrelevant.',
       'Strict source independence ratio is null unless all top-k results are labelled; source_independence_ratio_labeled and source_cluster_label_coverage_at_k expose the labelled subset and its coverage.',
       'Strict claim-label accuracy counts missing expected labels as incorrect; claim_label_accuracy_on_judged and claim_label_coverage expose judged-subset performance. claim_label_accuracy_union additionally penalizes unexpected predicted claim IDs.',
       'Citation precision/recall require manually judged claim-source support pairs.',
       'Claim-label accuracy measures agreement with benchmark labels, not universal factual truth.',
       'No score automatically promotes a source or claim.'
      ]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True); p.add_argument('--k',type=int,default=10); p.add_argument('--output')
    a=p.parse_args()
    if a.k<1: p.error('--k must be >= 1')
    cases=[json.loads(line) for line in Path(a.input).read_text(encoding='utf-8').splitlines() if line.strip()]
    result=evaluate(cases,a.k); rendered=json.dumps(result,ensure_ascii=False,indent=2)
    if a.output: Path(a.output).write_text(rendered+'\n',encoding='utf-8')
    print(rendered)
if __name__=='__main__': main()
