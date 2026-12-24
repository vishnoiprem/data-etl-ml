"""Create a Jira Epic -> Story -> Sub-task tree from a YAML spec.

Idempotent: every issue gets a label `auto-<hash>` derived from its path in the spec,
so re-running skips anything that already exists in the project.

    python bulk_create.py spec.example.yaml --dry-run
    python bulk_create.py spec.example.yaml
"""
import argparse
import hashlib

import yaml

from jira_client import JiraClient

LEVELS = [("epics", "Epic"), ("stories", "Story"), ("subtasks", "Sub-task")]


def fingerprint(project: str, path: tuple[str, ...]) -> str:
    # Idempotency label, not a security primitive: it only has to be stable
    # and unlikely to collide across distinct spec paths.
    digest = hashlib.sha1("|".join((project, *path)).encode(), usedforsecurity=False).hexdigest()
    return "auto-" + digest[:12]


def walk(spec: dict):
    """Yield (depth, issue_dict, path_of_summaries) depth-first."""
    def rec(items, depth, path):
        for it in items or []:
            p = path + (it["summary"],)
            yield depth, it, p
            if depth + 1 < len(LEVELS):
                yield from rec(it.get(LEVELS[depth + 1][0]), depth + 1, p)
    yield from rec(spec.get("epics"), 0, ())


def run(spec: dict, client: JiraClient | None, dry_run: bool) -> dict[tuple, str]:
    project = spec["project"]
    defaults = spec.get("defaults", {})
    keys: dict[tuple, str] = {}
    for depth, it, path in walk(spec):
        fp = fingerprint(project, path)
        type_name = it.get("type") or LEVELS[depth][1]
        indent = "  " * depth
        existing = [] if dry_run else client.search_keys(f'project = "{project}" AND labels = "{fp}"')
        if existing:
            keys[path] = existing[0]
            print(f"{indent}= {existing[0]} exists: {it['summary']}")
            continue
        if dry_run:
            keys[path] = f"DRY-{len(keys) + 1}"
            print(f"{indent}+ [{type_name}] {it['summary']}")
            continue
        key = client.create_issue(
            project, type_name, it["summary"], it.get("description", ""),
            labels=[fp, *defaults.get("labels", []), *it.get("labels", [])],
            parent=keys.get(path[:-1]),
            priority=it.get("priority", defaults.get("priority")),
            assignee_id=it.get("assignee_id", defaults.get("assignee_id")),
        )
        keys[path] = key
        print(f"{indent}+ {key} [{type_name}] {it['summary']}")
    return keys


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with open(a.spec) as f:
        spec = yaml.safe_load(f)
    run(spec, None if a.dry_run else JiraClient(), a.dry_run)
