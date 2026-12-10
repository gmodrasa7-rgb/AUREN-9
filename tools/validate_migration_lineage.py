#!/usr/bin/env python3
"""Static, fail-closed audit of AUREN's migration lineage inventory.

No database is opened. No SQL is executed. Candidate branches are not fetched or
rebased by this tool; their immutable GitHub commit/blob references are recorded.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "database" / "migration_lineage.v2.json"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
EXPECTED_POLICY = {
    "version_number_is_not_global_migration_identity": True,
    "canonical_version_assignment_for_unresolved_sources": False,
    "require_exact_source_commit_and_blob_identity": True,
    "require_rebase_and_semantic_review_before_canonical_assignment": True,
    "do_not_rewrite_applied_history": True,
    "no_automatic_migration_execution": True,
    "production_migration_authorized": False,
}


def git_blob_sha1(content):
    payload = b"blob " + str(len(content)).encode("ascii") + b"\\0" + content
    return hashlib.sha1(payload).hexdigest()


def audit_registry(data, root=ROOT):
    errors = []
    if data.get("registry_version") != 2:
        errors.append("REGISTRY_VERSION_UNSUPPORTED")
    if data.get("status") != "EVIDENCE_INVENTORY_NOT_MIGRATION_PLAN":
        errors.append("REGISTRY_STATUS_UNSAFE")

    policy = data.get("policy")
    if not isinstance(policy, dict):
        errors.append("POLICY_MISSING")
    else:
        for key, expected in EXPECTED_POLICY.items():
            if policy.get(key) is not expected:
                errors.append("POLICY_MISMATCH:" + key)

    baseline = data.get("baseline")
    if not isinstance(baseline, dict):
        return errors + ["BASELINE_MISSING"]
    if baseline.get("branch") != "main":
        errors.append("BASELINE_BRANCH_NOT_MAIN")
    if not HEX40.fullmatch(str(baseline.get("commit", ""))):
        errors.append("BASELINE_COMMIT_INVALID")
    if baseline.get("schema_version") != 5:
        errors.append("BASELINE_SCHEMA_VERSION_NOT_V5")

    schema_path = baseline.get("schema_file")
    if not isinstance(schema_path, str) or Path(schema_path).is_absolute() or ".." in Path(schema_path).parts:
        errors.append("BASELINE_SCHEMA_PATH_UNSAFE")
    else:
        target = (root / schema_path).resolve()
        if root.resolve() not in target.parents or not target.is_file():
            errors.append("BASELINE_SCHEMA_FILE_MISSING")
        else:
            actual_blob = git_blob_sha1(target.read_bytes())
            if actual_blob != baseline.get("schema_git_blob_sha1"):
                errors.append("BASELINE_SCHEMA_BLOB_MISMATCH")

    migrations = baseline.get("migrations")
    if not isinstance(migrations, list) or [m.get("version") for m in migrations] != [1, 2, 3, 4, 5]:
        errors.append("BASELINE_MIGRATION_SEQUENCE_INVALID")
    elif any(not isinstance(m.get("description"), str) or not m["description"] for m in migrations):
        errors.append("BASELINE_MIGRATION_DESCRIPTION_INVALID")

    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return errors + ["CANDIDATE_INVENTORY_EMPTY"]
    seen_prs = set()
    seen_heads = set()
    for item in candidates:
        if not isinstance(item, dict):
            errors.append("CANDIDATE_NOT_OBJECT")
            continue
        pr = item.get("source_pr")
        if not isinstance(pr, int) or pr < 1:
            errors.append("CANDIDATE_PR_INVALID")
        elif pr in seen_prs:
            errors.append("CANDIDATE_PR_DUPLICATE:" + str(pr))
        else:
            seen_prs.add(pr)
        head, base, blob = item.get("head"), item.get("base"), item.get("git_blob_sha1")
        if not all(isinstance(x, str) and HEX40.fullmatch(x) for x in (head, base, blob)):
            errors.append("CANDIDATE_GIT_IDENTITY_INVALID:" + str(pr))
        if head in seen_heads:
            errors.append("CANDIDATE_HEAD_DUPLICATE:" + str(pr))
        seen_heads.add(head)
        if item.get("namespace") not in ("schema_migrations", "sync_schema_migrations"):
            errors.append("CANDIDATE_NAMESPACE_INVALID:" + str(pr))
        versions = item.get("original_versions")
        if not isinstance(versions, list) or not versions or any(not isinstance(v, int) or v < 1 for v in versions):
            errors.append("CANDIDATE_SOURCE_VERSIONS_INVALID:" + str(pr))
        if "canonical_version" in item:
            errors.append("UNREVIEWED_CANONICAL_VERSION_ASSIGNED:" + str(pr))
        if item.get("status") not in ("STALE_BASE_UNRECONCILED", "STALE_BASE_RECONCILED_SEPARATELY"):
            errors.append("CANDIDATE_STATUS_INVALID:" + str(pr))
        if not isinstance(item.get("path"), str) or not item["path"]:
            errors.append("CANDIDATE_PATH_MISSING:" + str(pr))
        if not isinstance(item.get("feature"), str) or not item["feature"]:
            errors.append("CANDIDATE_FEATURE_MISSING:" + str(pr))

    by_blob = {}
    for item in candidates:
        if isinstance(item, dict) and isinstance(item.get("git_blob_sha1"), str):
            by_blob.setdefault(item["git_blob_sha1"], []).append(item.get("source_pr"))
    equivalent = sorted(sorted(v) for v in by_blob.values() if len(v) > 1)
    if equivalent != [[35, 38, 43]]:
        errors.append("EQUIVALENT_SOURCE_BLOB_GROUPS_CHANGED")

    sync = [x for x in candidates if isinstance(x, dict) and x.get("source_pr") == 66]
    if len(sync) != 1 or sync[0].get("namespace") != "sync_schema_migrations":
        errors.append("SYNC_NAMESPACE_COLLISION")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    args = parser.parse_args()
    data = json.loads(args.registry.read_text(encoding="utf-8"))
    errors = audit_registry(data)
    result = {
        "status": "FAIL" if errors else "PASS_WITH_UNRESOLVED_CANDIDATES",
        "errors": errors,
        "candidate_count": len(data.get("candidates", [])),
        "canonical_versions_assigned_to_candidates": 0,
        "sql_executed": False,
        "database_opened": False,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
