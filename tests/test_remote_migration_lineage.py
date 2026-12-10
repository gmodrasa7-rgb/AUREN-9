import copy
import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from urllib.request import Request

from tools.verify_migration_lineage_remote import (
    VerificationError, api_json, verify_registry,
)

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "database" / "migration_lineage.v2.json").read_text(encoding="utf-8"))


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload if size < 0 else self.payload[:size]


def fake_github_api(data, *, changed_head_pr=None, changed_base_pr=None,
                    wrong_blob_pr=None, wrong_baseline_blob=False):
    repository = data["baseline"]["repository"]
    commits = {data["baseline"]["commit"]}
    blobs = {
        (data["baseline"]["commit"], data["baseline"]["schema_file"]):
            data["baseline"]["schema_git_blob_sha1"]
    }
    pulls = {}
    for item in data["candidates"]:
        commits.update((item["head"], item["base"]))
        blobs[(item["head"], item["path"])] = item["git_blob_sha1"]
        pulls[item["source_pr"]] = {
            "head": {
                "sha": item["head"],
                "ref": item["branch"],
                "repo": {"full_name": repository},
            },
            "base": {"sha": item["base"]},
        }

    def opener(request, timeout=15):
        parsed = urlsplit(request.full_url)
        prefix = "/repos/" + repository + "/"
        if not parsed.path.startswith(prefix):
            raise AssertionError("unexpected repository path")
        endpoint = parsed.path[len(prefix):]
        if endpoint.startswith("commits/"):
            sha = endpoint.split("/", 1)[1]
            if sha not in commits:
                raise AssertionError("unexpected commit")
            return FakeResponse({"sha": sha})
        if endpoint.startswith("pulls/"):
            pr = int(endpoint.split("/", 1)[1])
            result = copy.deepcopy(pulls[pr])
            if pr == changed_head_pr:
                result["head"]["sha"] = "f" * 40
            if pr == changed_base_pr:
                result["base"]["sha"] = "e" * 40
            return FakeResponse(result)
        if endpoint.startswith("contents/"):
            path = unquote(endpoint[len("contents/"):])
            ref = parse_qs(parsed.query).get("ref", [""])[0]
            blob = blobs.get((ref, path))
            if blob is None:
                raise AssertionError("unexpected content lookup")
            if wrong_baseline_blob and ref == data["baseline"]["commit"]:
                blob = "0" * 40
            if any(item["source_pr"] == wrong_blob_pr and
                   item["head"] == ref and item["path"] == path
                   for item in data["candidates"]):
                blob = "0" * 40
            return FakeResponse({"type": "file", "sha": blob})
        raise AssertionError("unexpected endpoint: " + endpoint)

    def fetcher(url, token):
        request = Request(url, headers={"Authorization": "Bearer " + token})
        with opener(request) as response:
            return json.loads(response.read().decode("utf-8"))

    return fetcher


class RemoteMigrationLineageTests(unittest.TestCase):
    def verify(self, fetcher=None, **kwargs):
        return verify_registry(
            REGISTRY["baseline"]["repository"],
            REGISTRY,
            "test-token",
            fetcher=fetcher or fake_github_api(REGISTRY, **kwargs),
        )

    def test_all_source_pr_heads_bases_and_blobs_match(self):
        result = self.verify()
        self.assertEqual(result["status"], "PASS_REMOTE_READBACK")
        self.assertEqual(result["verified_count"], 8)
        self.assertEqual(result["baseline"]["status"], "REMOTE_VERIFIED")
        self.assertFalse(result["database_opened"])
        self.assertFalse(result["sql_executed"])
        self.assertFalse(result["write_requests_sent"])

    def test_current_source_pr_head_must_match_recorded_head(self):
        result = self.verify(changed_head_pr=9)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("PR_HEAD_MISMATCH", result["candidates"][0]["error"])

    def test_current_pr_base_advance_is_reported_not_misclassified(self):
        result = self.verify(changed_base_pr=9)
        self.assertEqual(result["status"], "PASS_REMOTE_READBACK")
        candidate = result["candidates"][0]
        self.assertFalse(candidate["base_snapshot_current"])
        self.assertTrue(candidate["base_commit_exists"])

    def test_remote_candidate_blob_mismatch_fails_closed(self):
        result = self.verify(wrong_blob_pr=66)
        candidate = next(x for x in result["candidates"] if x["source_pr"] == 66)
        self.assertEqual(candidate["status"], "FAIL")
        self.assertIn("CANDIDATE_BLOB_SHA_MISMATCH", candidate["error"])

    def test_remote_baseline_blob_mismatch_fails_closed(self):
        result = self.verify(wrong_baseline_blob=True)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["baseline"]["status"], "FAIL")

    def test_missing_token_fails_closed_without_api_calls(self):
        def forbidden(*args, **kwargs):
            raise AssertionError("API must not be called without a token")
        result = verify_registry(
            REGISTRY["baseline"]["repository"], REGISTRY, "", fetcher=forbidden,
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["error"], "GITHUB_TOKEN_MISSING")

    def test_api_helper_rejects_missing_token(self):
        with self.assertRaisesRegex(VerificationError, "GITHUB_TOKEN_MISSING"):
            api_json("https://api.github.com", "")


if __name__ == "__main__":
    unittest.main()
