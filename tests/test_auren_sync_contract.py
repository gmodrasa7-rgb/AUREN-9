import unittest
from tools.auren_sync import make_event, payload_hash
from tools.auren_sync_contract import adapt_local_event

class SyncContractAdapterTests(unittest.TestCase):
    def setUp(self):
        self.event=make_event(event_id="evt_12345678123456781234567812345678",
          event_type="CLAIM_CREATED",schema_version=1,aggregate_type="claim",
          aggregate_id="claim-1",aggregate_version=1,payload={"claim":"example"},
          event_time="2026-12-08T10:00:00Z",recorded_at="2026-12-08T10:01:00Z")
        self.context=dict(domain="research",project="AUREN-9",actor_type="HUMAN",
          data_classification="INTERNAL",epistemic_state="HYPOTHESIS",sync_state="PENDING",
          payload_repository="gmodrasa7-rgb/AUREN-9",payload_path="records/claim-1.json",
          event_type_map={"CLAIM_CREATED":"CLAIM_CREATED"})
    def test_explicit_mapping_produces_valid_global_envelope(self):
        result=adapt_local_event(self.event,**self.context)
        self.assertEqual(result["schema_version"],"1.0.0")
        self.assertEqual(result["event_id"],"12345678-1234-5678-1234-567812345678")
    def test_unknown_event_type_is_not_guessed(self):
        context=dict(self.context); context["event_type_map"]={}
        with self.assertRaisesRegex(ValueError,"explicitly map"): adapt_local_event(self.event,**context)
    def test_missing_occurrence_time_is_rejected(self):
        event=dict(self.event); event["event_time"]=None
        body={k:v for k,v in event.items() if k!="payload_sha256"}; event["payload_sha256"]=payload_hash(body)
        with self.assertRaisesRegex(ValueError,"occurred_at must be supplied"): adapt_local_event(event,**self.context)
    def test_source_reference_requires_explicit_kind(self):
        event=make_event(event_id="evt_12345678123456781234567812345678",
          event_type="CLAIM_CREATED",schema_version=1,aggregate_type="claim",
          aggregate_id="claim-1",aggregate_version=1,payload={"claim":"example"},
          source_ref="https://example.org/source",event_time="2026-12-08T10:00:00Z",
          recorded_at="2026-12-08T10:01:00Z")
        with self.assertRaisesRegex(ValueError,"source_ref_kind is required"): adapt_local_event(event,**self.context)
    def test_verified_requires_pass_validation(self):
        context=dict(self.context); context["sync_state"]="VERIFIED"
        with self.assertRaisesRegex(ValueError,"validation"): adapt_local_event(self.event,**context)

if __name__=="__main__": unittest.main()
