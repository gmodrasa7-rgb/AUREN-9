# AUREN-BIO Cognitive Architecture v1

**Status:** implementation candidate on feature branch; not canonical and not merged.  
**Scope:** software architecture inspired by multiscale biology. It is not a biological neural simulator and does not establish consciousness, sentience, AGI, or equivalence to a living brain.

## 1. Design objective

Extend AUREN's evidence-grounded memory and execution substrate with an auditable graph of cognitive nodes and typed relations. Add evidence-gated plasticity and resource-state records without replacing schema v5, its five memory classes, provenance, adjudication, or execution ledger.

## 2. Multiscale biological model

The model is a graph, not a single linear ladder. Relevant entities include atoms, molecules, amino acids, proteins, complexes, organelles, cells, neurons, glia, synapses, circuits, and brain regions. Relations include composition, localization, binding, catalysis, transport, regulation, temporal association, and experimentally supported causal effects. Relation type and evidence status remain explicit.

Biological reference systems for later ingestion:
- UniProt: https://www.uniprot.org/ — protein sequence and curated functional annotations.
- RCSB PDB: https://www.rcsb.org/ — macromolecular structures with experimental/computational method metadata.
- Gene Ontology: https://geneontology.org/ — molecular function, biological process, and cellular component ontology.
- PubChem: https://pubchem.ncbi.nlm.nih.gov/ — chemical identity and molecular properties.
- Reactome: https://reactome.org/ — curated biological pathways.
- Allen Brain Atlas: https://portal.brain-map.org/ — brain reference datasets.

Ingestion must retain accession/version, evidence code, experimental method, organism, tissue/cell context, license, source URL, retrieval date, and correction status. Predicted structures must never be mislabeled as experimentally observed structures.

## 3. Functional analogies and limits

| Biology | Software analogy | Non-equivalence |
|---|---|---|
| Neuron | processing node | software node has no biological membrane potential unless explicitly simulated |
| Synapse | typed weighted edge | graph weight is not neurotransmitter concentration |
| LTP/LTD | controlled edge-strength update | biological plasticity has richer biochemical dependencies |
| Astrocyte/glia | maintenance and support services | software cleanup is not glial physiology |
| Mitochondria/ATP | resource budgeting and scheduling | CPU time/tokens are not ATP or cellular energy |
| Protein | composable functional module | code modules do not fold or bind like proteins |

## 4. Evidence-gated plasticity

A weight update is eligible only when the edge links to a canonical claim whose epistemic status is `CONFIRMED`, every supplied evidence ID exists and belongs to that claim, all linked sources are ACTIVE, at least two distinct source records are represented, and the evidence direction matches the edge polarity. Duplicate references, unverified claims, inactive/missing sources, mismatched claims, or insufficient sources produce a recorded HOLD with no weight change. Distinct source records are not proof of independent studies: IVS-0R must still inspect shared cohorts, datasets, research teams, and citation dependencies.

Weight and confidence are separate. Weight measures graph association/usage strength; confidence describes evidential support. Repeated retrieval frequency is not evidence. Conflicts must be represented as conflicting relations or statuses, not silently erased.

The v1 API is deliberately conservative: bounded deltas, [0,1] clamping, immutable plasticity events, and explicit rule version. It does not implement STDP, replay-based consolidation, biological homeostasis, pruning, or autonomous learning.

## 5. Resource-state model

`resource_states` stores observed capacity and allocation for CPU, memory, token, time, storage, or other budgets. It is an observation ledger, not yet a scheduler. It must not infer actual hardware capacity from model context.

## 6. Integration boundary

Migration 006 is additive. The legacy `schema.sql` and tables remain unchanged. `tools/auren_bio.py init` initializes the established schema when needed, then applies migration 006. Existing `auren_kb.py init` behavior is unchanged in this first increment; operators opt into the BIO extension with:

```bash
python tools/auren_bio.py --db data/auren.sqlite init
python tools/auren_bio.py --db data/auren.sqlite add-node --type NEURON --label "example neuron"
# Add an edge linked to an existing CONFIRMED claim:
python tools/auren_bio.py --db data/auren.sqlite add-edge --source NODE_A --target NODE_B --relation "SUPPORTS" --polarity SUPPORTIVE --claim CLAIM_ID
# Plasticity accepts existing evidence IDs; it does not accept caller-supplied confidence:
python tools/auren_bio.py --db data/auren.sqlite plasticity --edge EDGE_ID --evidence EVIDENCE_ID_1 --evidence EVIDENCE_ID_2 --delta 0.05 --rationale "IVS-0R reviewed evidence"
python tools/auren_bio.py --db data/auren.sqlite resource-state --id cpu-main --type CPU --capacity 8 --allocated 2 --unit cores
```

## 7. Validation

Tests cover migration idempotency, foreign keys, database integrity, evidence-gated HOLD, confirmed update, bounded weight changes, append-only plasticity events, and resource bounds. CI must run these tests before merge. This code remains a candidate until independent review and CI evidence are available.

## 8. Next research increments

1. Independently curated biological ontology ingestion with provenance and license controls.
2. Separate relation confidence, source independence, and graph-use frequency in APIs.
3. Conflict propagation and retraction/correction handling.
4. Replay and homeostatic normalization experiments against a fixed task benchmark.
5. Scheduler experiments measuring wall time, CPU, memory, token use, and task quality against the current AUREN baseline.
6. Comparative ablation: baseline, graph only, evidence-gated plasticity, and plasticity plus replay/resource scheduling.

## 9. Primary data and implementation references

- UniProt API: https://www.uniprot.org/api-documentation
- RCSB PDB APIs: https://www2.rcsb.org/docs/programmatic-access/web-apis-overview
- Gene Ontology tools: https://www.geneontology.org/docs/tools-guide/
- PubChem PUG REST: https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest
- Reactome Content Service: https://reactome.org/ContentService/
- SQLite JSON functions: https://www.sqlite.org/json1.html
- SQLite foreign keys: https://www.sqlite.org/foreignkeys.html

Biological claims must be entered as individually sourced claims in AUREN's existing evidence model before promotion to canonical knowledge.
