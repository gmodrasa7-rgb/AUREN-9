#!/usr/bin/env python3
"""Fail CI when GitHub Actions workflows use mutable action references."""
import re
import sys
from pathlib import Path

USES = re.compile(r"^\\s*uses:\\s*([^\\s#]+)", re.MULTILINE)
FULL_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


def workflow_files(root):
    paths = set()
    workflow_dir = root / ".github" / "workflows"
    if workflow_dir.exists():
        paths.update(workflow_dir.rglob("*.yml"))
        paths.update(workflow_dir.rglob("*.yaml"))
    paths.update(root.rglob("action.yml"))
    paths.update(root.rglob("action.yaml"))
    return sorted(p for p in paths if ".git" not in p.parts)


def find_unpinned_references(root):
    problems = []
    for path in workflow_files(Path(root)):
        text = path.read_text(encoding="utf-8")
        for match in USES.finditer(text):
            spec = match.group(1)
            if spec.startswith(("./", "docker://")):
                continue
            if "@" not in spec:
                ref = "<missing-ref>"
            else:
                _, ref = spec.rsplit("@", 1)
            if not FULL_SHA.fullmatch(ref):
                line = text.count("\\n", 0, match.start()) + 1
                problems.append(f"{path}:{line}: mutable action reference {spec}")
    return problems


def main():
    root = Path(__file__).resolve().parents[1]
    problems = find_unpinned_references(root)
    if problems:
        print("\\n".join(problems))
        return 1
    print("All GitHub Actions and local composite-action dependencies use full commit SHAs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
