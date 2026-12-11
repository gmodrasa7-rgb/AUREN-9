-- AUREN-BIO v1: additive cognitive graph and evidence-gated synaptic plasticity.
-- Does not alter legacy knowledge, memory, or execution-ledger tables.
CREATE TABLE IF NOT EXISTS cognitive_nodes (
 node_id TEXT PRIMARY KEY,
 node_type TEXT NOT NULL CHECK(node_type IN ('ATOM','MOLECULE','AMINO_ACID','PROTEIN','COMPLEX','ORGANELLE','MITOCHONDRION','CELL','NEURON','GLIA','ASTROCYTE','SYNAPSE','CIRCUIT','BRAIN_REGION','CONCEPT','EXPERIENCE','GOAL','AGENT','RESOURCE')),
 label TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 epistemic_status TEXT NOT NULL DEFAULT 'UNVERIFIED' CHECK(epistemic_status IN ('OBSERVED','CONFIRMED','INFERRED','HYPOTHESIS','UNVERIFIED','REFUTED','SUPERSEDED')),
 source_refs_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(source_refs_json)),
 metadata_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(metadata_json)),
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_cognitive_nodes_type_status ON cognitive_nodes(node_type,epistemic_status);
CREATE INDEX IF NOT EXISTS idx_cognitive_nodes_label ON cognitive_nodes(label);
CREATE TABLE IF NOT EXISTS synaptic_edges (
 edge_id TEXT PRIMARY KEY,
 source_node_id TEXT NOT NULL REFERENCES cognitive_nodes(node_id),
 target_node_id TEXT NOT NULL REFERENCES cognitive_nodes(node_id),
 relation_type TEXT NOT NULL,
 claim_id TEXT REFERENCES claims(claim_id),
 polarity TEXT NOT NULL DEFAULT 'NEUTRAL' CHECK(polarity IN ('SUPPORTIVE','INHIBITORY','NEUTRAL','CONFLICTING')),
 weight REAL NOT NULL DEFAULT 0.1 CHECK(weight>=0.0 AND weight<=1.0),
 confidence REAL CHECK(confidence IS NULL OR (confidence>=0.0 AND confidence<=1.0)),
 status TEXT NOT NULL DEFAULT 'HYPOTHESIS' CHECK(status IN ('HYPOTHESIS','ACTIVE','CONFLICTED','REFUTED','SUPERSEDED','PRUNED')),
 evidence_refs_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(evidence_refs_json)),
 last_verified_at TEXT,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 UNIQUE(source_node_id,target_node_id,relation_type), CHECK(source_node_id<>target_node_id)
);
CREATE INDEX IF NOT EXISTS idx_synaptic_edges_source ON synaptic_edges(source_node_id,status);
CREATE INDEX IF NOT EXISTS idx_synaptic_edges_target ON synaptic_edges(target_node_id,status);
CREATE TABLE IF NOT EXISTS plasticity_events (
 event_id TEXT PRIMARY KEY, edge_id TEXT NOT NULL REFERENCES synaptic_edges(edge_id),
 event_type TEXT NOT NULL CHECK(event_type IN ('POTENTIATION','DEPRESSION','CONFLICT','HOLD','STATUS_CHANGE')),
 previous_weight REAL NOT NULL CHECK(previous_weight>=0.0 AND previous_weight<=1.0),
 new_weight REAL NOT NULL CHECK(new_weight>=0.0 AND new_weight<=1.0),
 evidence_refs_json TEXT NOT NULL CHECK(json_valid(evidence_refs_json)),
 rule_version TEXT NOT NULL, rationale TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_plasticity_events_edge ON plasticity_events(edge_id,created_at);
CREATE TRIGGER IF NOT EXISTS plasticity_events_no_update BEFORE UPDATE ON plasticity_events BEGIN SELECT RAISE(ABORT,'plasticity_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS plasticity_events_no_delete BEFORE DELETE ON plasticity_events BEGIN SELECT RAISE(ABORT,'plasticity_events is append-only'); END;
CREATE TABLE IF NOT EXISTS resource_states (
 resource_id TEXT PRIMARY KEY,
 resource_type TEXT NOT NULL CHECK(resource_type IN ('CPU','MEMORY','TOKEN_BUDGET','TIME_BUDGET','STORAGE','OTHER')),
 capacity REAL NOT NULL CHECK(capacity>=0), allocated REAL NOT NULL DEFAULT 0 CHECK(allocated>=0 AND allocated<=capacity),
 unit TEXT NOT NULL, observed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
 metadata_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(metadata_json))
);
CREATE INDEX IF NOT EXISTS idx_resource_states_type ON resource_states(resource_type,observed_at);
INSERT OR IGNORE INTO schema_migrations(version,description) VALUES(6,'Add AUREN-BIO cognitive nodes, synaptic edges, evidence-gated plasticity events, and resource-state records');
