#!/usr/bin/env python3
"""Fail-closed static audit for the proposed AUREN migration registry.

This command does not apply SQL and does not authorize production migrations.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "database" / "migration_registry.proposed.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def audit_registry(data, root):
    blockers = []
    entries = data.get("provisional_migrations")
    if not isinstance(entries, list) or not entries:
        return ["REGISTRY_EMPTY_OR_INVALID"]

    versions = {}
    ids = {}
    represented_sources = set()
    for item in entries:
        if not isinstance(item, dict):
            blockers.append("MIGRATION_ENTRY_NOT_OBJECT")
            continue
        version = item.get("canonical_version")
        migration_id = item.get("migration_id")
        if not isinstance(version, int) or version < 1:
            blockers.append("INVALID_CANONICAL_VERSION")
        elif version in versions:
            blockers.append(f"DUPLICATE_CANONICAL_VERSION:{version}")
        else:
            versions[version] = item
        if not isinstance(migration_id, str) or not migration_id.strip():
            blockers.append(f"MISSING_MIGRATION_ID:{version}")
        elif migration_id in ids:
            blockers.append(f"DUPLICATE_MIGRATION_ID:{migration_id}")
        else:
            ids[migration_id] = version

        sources = item.get("source_prs", [])
        if isinstance(sources, list):
            represented_sources.update(x for x in sources if isinstance(x, int))
        if isinstance(item.get("source_pr"), int):
            represented_sources.add(item["source_pr"])

        if item.get("status") == "EXISTING_BASELINE":
            if version not in (1, 2, 3) or item.get("source") != "main":
                blockers.append(f"INVALID_BASELINE_DECLARATION:{version}")
            continue

        path_value = item.get("migration_file")
        checksum = item.get("sha256")
        if not path_value:
            blockers.append(f"MISSING_MIGRATION_FILE:{version}")
            continue
        if not isinstance(path_value, str) or Path(path_value).is_absolute() or ".." in Path(path_value).parts:
            blockers.append(f"UNSAFE_MIGRATION_PATH:{version}")
            continue
        if not isinstance(checksum, str) or not HEX64.fullmatch(checksum):
            blockers.append(f"MISSING_OR_INVALID_SHA256:{version}")
            continue
        path = (root / path_value).resolve()
        if root.resolve() not in path.parents:
            blockers.append(f"MIGRATION_PATH_ESCAPES_REPOSITORY:{version}")
            continue
        if not path.is_file():
            blockers.append(f"MIGRATION_FILE_NOT_FOUND:{version}:{path_value}")
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != checksum:
            blockers.append(f"MIGRATION_CHECKSUM_MISMATCH:{version}")

    if versions:
        expected = set(range(1, max(versions) + 1))
        missing = sorted(expected - set(versions))
        if missing:
            blockers.append("CANONICAL_VERSION_GAP:" + ",".join(map(str, missing)))

    for collision in data.get("known_v4_collisions", []):
        sources = collision.get("source_prs", [])
        if isinstance(collision.get("source_pr"), int):
            sources = list(sources) + [collision["source_pr"]]
        for source in sources:
            if source not in represented_sources:
                blockers.append(f"UNMAPPED_V4_SOURCE_PR:{source}")

    policy = data.get("policy", {})
    if policy.get("version_is_not_migration_identity") is not True:
        blockers.append("UNSAFE_VERSION_IDENTITY_POLICY")
    if policy.get("require_sha256_checksum") is not True:
        blockers.append("CHECKSUM_POLICY_DISABLED")
    if policy.get("never_silently_ignore_version_collision") is not True:
        blockers.append("COLLISION_POLICY_DISABLED")
    if policy.get("production_migration_authorized") is not False:
        blockers.append("UNEXPECTED_PRODUCTION_AUTHORIZATION")

    # Preserve deterministic output for CI and audit records.
    return sorted(set(blockers))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--require-ready", action="store_true",
                        help="exit 2 unless every migration has an exact file and SHA-256")
    args = parser.parse_args()
    data = json.loads(args.registry.read_text(encoding="utf-8"))
    blockers = audit_registry(data, ROOT)
    ready = not blockers
    result = {
        "status": "READY_FOR_SEPARATE_INTEGRATION_REVIEW" if ready else "HOLD",
        "runtime_migration_enforced": False,
        "production_migration_authorized": False,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.require_ready and not ready:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
