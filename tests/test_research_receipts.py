import unittest
from tools.auren_receipt import validate_document


def receipt(**overrides):
    value = {
        "query_id": "q-001", "session_id": "s-001", "query": "test query",
        "provider": "example-index", "role": "DISCOVERY", "status": "SUCCEEDED",
        "executed_at": "2026-12-04T00:00:00+09:00", "retrieved_at": "2026-12-04T00:00:01+09:00",
        "provider_complete": True, "pages_exhausted": True, "truncated": False,
        "next_cursor": None, "provider_incomplete": False,
        "pages": [{"page": 1, "returned_count": 3}]
    }
    value.update(overrides)
    return value


class IVS0RReceiptGateTests(unittest.TestCase):
    def test_valid_complete_receipt_passes(self):
        result = validate_document({"receipts": [receipt()]})
        self.assertTrue(result["valid"])

    def test_http_200_with_provider_incomplete_is_rejected(self):
        item = receipt(provider_complete=False, provider_incomplete=True)
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_empty_page_with_next_cursor_cannot_be_success(self):
        item = receipt(pages=[{"page": 1, "returned_count": 0}], next_cursor="cursor-2",
                       pages_exhausted=False)
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_timeout_after_first_page_cannot_be_success(self):
        item = receipt(pages=[{"page": 1, "returned_count": 10}], pages_exhausted=False,
                       next_cursor="cursor-2")
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_missing_execution_timestamp_rejected(self):
        item = receipt(executed_at=None)
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_invalid_or_timezone_naive_timestamps_rejected(self):
        for value in ("not-a-date", "2026-12-04T00:00:00", ""):
            with self.subTest(value=value):
                item = receipt(executed_at=value)
                self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_retrieval_timestamp_cannot_precede_execution(self):
        item = receipt(
            executed_at="2026-12-04T00:00:02+00:00",
            retrieved_at="2026-12-04T00:00:01+00:00",
        )
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_page_sequence_gap_rejected(self):
        item = receipt(pages=[
            {"page": 1, "returned_count": 2},
            {"page": 3, "returned_count": 2},
        ])
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_page_total_must_match_when_provided(self):
        item = receipt(
            pages=[{"page": 1, "returned_count": 2}],
            total_returned_count=3,
        )
        self.assertFalse(validate_document({"receipts": [item]})["valid"])
        item["total_returned_count"] = 2
        self.assertTrue(validate_document({"receipts": [item]})["valid"])

    def test_optional_source_response_hash_requires_sha256_syntax(self):
        invalid = receipt(source_response_sha256="not-a-digest")
        self.assertFalse(validate_document({"receipts": [invalid]})["valid"])
        valid = receipt(source_response_sha256="a" * 64)
        self.assertTrue(validate_document({"receipts": [valid]})["valid"])

    def test_supported_claim_without_evidence_rejected(self):
        claim = {"claim_id": "c1", "text": "claim", "status": "SUPPORTED", "evidence": []}
        self.assertFalse(validate_document({"claims": [claim]})["valid"])

    def test_syndicated_sources_in_same_cluster_are_not_independent(self):
        claim = {"claim_id": "c1", "text": "claim", "status": "SUPPORTED",
                 "independence_asserted": True,
                 "evidence": [{"source_id": "mirror-a", "direction": "SUPPORTS", "locator": "p.2", "independence_cluster_id": "press-release-1", "independence_reviewed": True},
                              {"source_id": "mirror-b", "direction": "SUPPORTS", "locator": "p.4", "independence_cluster_id": "press-release-1"}]}
        self.assertFalse(validate_document({"claims": [claim]})["valid"])
        claim["evidence"][1]["independence_cluster_id"] = "independent-study-2"
        claim["evidence"][1]["independence_reviewed"] = True
        self.assertTrue(validate_document({"claims": [claim]})["valid"])
    def test_independence_assertion_requires_human_review(self):
        claim = {"claim_id": "c2", "text": "independent", "status": "SUPPORTED",
                 "independence_asserted": True,
                 "evidence": [{"source_id": "s1", "direction": "SUPPORTS", "locator": "p.1", "independence_cluster_id": "study-1"},
                              {"source_id": "s2", "direction": "SUPPORTS", "locator": "p.2", "independence_cluster_id": "study-2"}]}
        self.assertFalse(validate_document({"claims": [claim]})["valid"])
        for evidence in claim["evidence"]:
            evidence["independence_reviewed"] = True
        self.assertTrue(validate_document({"claims": [claim]})["valid"])

    def test_retraction_target_claim_requires_locator_and_direction(self):
        claim = {"claim_id": "c1", "text": "paper retracted", "status": "REFUTED",
                 "evidence": [{"source_id": "notice", "direction": "CONTRADICTS", "locator": ""}]}
        self.assertFalse(validate_document({"claims": [claim]})["valid"])

    def test_published_date_and_retrieval_date_are_not_conflated(self):
        item = receipt()
        item["published_at"] = "2020-01-01"
        item["retrieved_at"] = "2026-12-04T00:00:00+09:00"
        self.assertTrue(validate_document({"receipts": [item]})["valid"])

    def test_prior_ci_status_is_not_a_receipt_field(self):
        item = receipt()
        item.pop("executed_at")
        item["prior_ci_success"] = True
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_empty_result_is_valid_only_with_verified_completion(self):
        item = receipt(pages=[{"page": 1, "returned_count": 0}])
        self.assertTrue(validate_document({"receipts": [item]})["valid"])
        item["provider_complete"] = None
        item["completeness_basis"] = "UNKNOWN"
        self.assertFalse(validate_document({"receipts": [item]})["valid"])

    def test_duplicate_query_attempt_ids_rejected(self):
        result = validate_document({"receipts": [receipt(), receipt()]})
        self.assertFalse(result["valid"])

    def test_partial_must_explain_why_it_is_partial(self):
        item = receipt(status="PARTIAL", provider_complete=True, pages_exhausted=True,
                       truncated=False, next_cursor=None)
        self.assertFalse(validate_document({"receipts": [item]})["valid"])
        item["next_cursor"] = "cursor-2"
        self.assertTrue(validate_document({"receipts": [item]})["valid"])

    def test_mixed_claim_requires_both_directions(self):
        claim = {"claim_id": "c1", "text": "mixed", "status": "MIXED",
                 "evidence": [{"source_id": "s1", "direction": "SUPPORTS", "locator": "sec 1"}]}
        self.assertFalse(validate_document({"claims": [claim]})["valid"])


if __name__ == "__main__":
    unittest.main()
