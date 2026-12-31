#!/usr/bin/env python3
"""Strict structural and cross-record validation for the AUREN archive manifest."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


def validate_manifest(data: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = [
        f"schema:{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
        for error in validator.iter_errors(data)
    ]
    if errors:
        return sorted(errors)

    repositories = {item["full_name"] for item in data["repositories"]}
    ids = [item["id"] for item in data["repositories"]]
    if len(ids) != len(set(ids)):
        errors.append("repositories: duplicate repository id")
    if len(repositories) != len(data["repositories"]):
        errors.append("repositories: duplicate full_name")

    rows = data["pull_requests"]
    summary = data["inventory_summary"]
    row_counts = Counter(row["repository"] for row in rows)
    unknown = sorted(set(row_counts) - repositories)
    missing = sorted(repositories - set(row_counts))
    if unknown:
        errors.append("pull_requests: unknown repositories: " + ", ".join(unknown))
    if missing:
        errors.append("pull_requests: repositories with no records: " + ", ".join(missing))
    if summary["total_open_pull_requests"] != len(rows):
        errors.append("inventory_summary.total_open_pull_requests does not match pull_requests length")
    if summary["by_repository"] != dict(row_counts):
        errors.append("inventory_summary.by_repository does not match actual repository counts")
    if summary["draft_count"] != sum(1 for row in rows if row["draft"]):
        errors.append("inventory_summary.draft_count does not match pull_requests")
    if summary["ready_for_review_count"] != sum(1 for row in rows if not row["draft"]):
        errors.append("inventory_summary.ready_for_review_count does not match pull_requests")

    keys = [(row["repository"], row["number"]) for row in rows]
    if len(keys) != len(set(keys)):
        errors.append("pull_requests: duplicate (repository, number) identity")
    return sorted(errors)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="archive/snapshots/2026-12-20.open-pull-requests.json")
    parser.add_argument("--schema", default="archive/archive_manifest.schema.json")
    args = parser.parse_args()
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
        errors = validate_manifest(manifest, schema)
    except Exception as exc:
        print(f"archive validation could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"PASS: {len(manifest['pull_requests'])} PR records; {len(manifest['repositories'])} repositories; schema Draft 2020-12")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
