import copy
import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from tools.verify_remote_migration_lineage import verify_remote_registry

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "database" / "migration_lineage.v2.json").read_text(encoding="utf-8"))


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def fake_github_api(data, *, changed_head_pr=None, wrong_blob_pr=None, missing_pr=None):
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
            "head": {"sha": item["head"], "repo": {"full_name": repository}},
            "base": {"sha": item["base"]},
        }

    def opener(request, timeout=20):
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
            if pr == missing_pr:
                raise AssertionError("unexpected missing PR")
            result = copy.deepcopy(pulls[pr])
            if pr == changed_head_pr:
                result["head"]["sha"] = "f" * 40
            return FakeResponse(result)
        if endpoint.startswith("contents/"):
            path = unquote(endpoint[len("contents/"):])
            ref = parse_qs(parsed.query).get("ref", [""])[0]
            blob = blobs.get((ref, path))
            if blob is None:
                raise AssertionError("unexpected content lookup")
            if any(item["source_pr"] == wrong_blob_pr and
                   item["head"] == ref and item["path"] == path
                   for item in data["candidates"]):
                blob = "0" * 40
            return FakeResponse({"type": "file", "sha": blob})
        raise AssertionError("unexpected endpoint: " + endpoint)

    return opener


class RemoteMigrationLineageTests(unittest.TestCase):
    def test_all_recorded_remote_identities_match(self):
        result = verify_remote_registry(
            REGISTRY, REGISTRY["baseline"]["repository"], "test-token",
            fake_github_api(REGISTRY),
        )
        self.assertEqual(result["status"], "PASS_REMOTE_IDENTITIES")
        self.assertEqual(result["remote_verified_candidate_count"], 8)
        self.assertEqual(result["baseline_commit_and_blob"], "REMOTE_VERIFIED")
        self.assertFalse(result["database_opened"])
        self.assertFalse(result["sql_executed"])

    def test_current_source_pr_head_must_match_recorded_head(self):
        result = verify_remote_registry(
            REGISTRY, REGISTRY["baseline"]["repository"], "test-token",
            fake_github_api(REGISTRY, changed_head_pr=9),
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("PR9:RECORDED_HEAD_DIFFERS_FROM_CURRENT_PR_HEAD", result["errors"])

    def test_remote_blob_mismatch_fails_closed(self):
        result = verify_remote_registry(
            REGISTRY, REGISTRY["baseline"]["repository"], "test-token",
            fake_github_api(REGISTRY, wrong_blob_pr=66),
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("PR66:BLOB_SHA_MISMATCH", result["errors"])

    def test_missing_token_fails_without_network_access(self):
        def forbidden_opener(*args, **kwargs):
            raise AssertionError("network must not be called without a token")
        result = verify_remote_registry(
            REGISTRY, REGISTRY["baseline"]["repository"], "", forbidden_opener,
        )
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["errors"], ["GITHUB_TOKEN_MISSING"])

    def test_invalid_repository_fails_closed(self):
        result = verify_remote_registry(REGISTRY, "../other/repo", "test-token")
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["errors"], ["REPOSITORY_INVALID"])


if __name__ == "__main__":
    unittest.main()
