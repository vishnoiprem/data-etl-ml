#!/usr/bin/env python3
"""Break the runner on purpose, and check the tests notice.

A runner that says "everything passes" when something is broken is worse
than no runner, because it is believed. Every defect found while
building this is listed below, and each one is put back here to check
that the tests catch it.

The rule that keeps this honest: a revert that changes no behaviour
passes the suite, and that is a failure here, not a pass. A runner that
counts the tests wrong is just as bad as one that misses a failure —
both give a number that is not true.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# (label, file relative to the project root, old text, new text)
REVERTS: list[tuple[str, str, str, str]] = [
    (
        "a failure is not counted",
        "test_all_projects.py",
        '        elif word == "failed":\n            failed += int(number)',
        '        elif word == "failed":\n            failed += 0',
    ),
    (
        "the failed count is not added to the total",
        "test_all_projects.py",
        "        return self.passed + self.failed + self.skipped + self.errored",
        "        return self.passed + self.skipped + self.errored",
    ),
    (
        "the pass rate is always a hundred",
        "test_all_projects.py",
        "        return (self.passed / self.total) * 100.0",
        "        return 100.0",
    ),
    (
        "the pass rate is a whole number",
        "test_all_projects.py",
        "        return (self.passed / self.total) * 100.0",
        "        return round((self.passed / self.total) * 100.0)",
    ),
    (
        "a failing project is reported as passing",
        "test_all_projects.py",
        '    if completed.returncode == 0:\n        result.status = "ok"',
        '    if True:\n        result.status = "ok"',
    ),
    (
        "the exit status is always zero",
        "test_all_projects.py",
        "    return 1\n\n    print(\"  every project's tests pass\")",
        "    return 0\n\n    print(\"  every project's tests pass\")",
    ),
    (
        "the failed project is not named",
        "test_all_projects.py",
        '        for result in bad_projects + broken_projects + empty_projects:\n'
        '            print(f"    - {result.name}: {result.detail}")\n'
        '        print()\n'
        '        print("  run one on its own to see the whole failure:")\n'
        '        first = (bad_projects + broken_projects + empty_projects)[0]\n'
        '        print(f"    cd projects/{first.name} && python3 -m pytest -q")',
        '        for result in bad_projects + broken_projects + empty_projects:\n'
        '            print("    - a project failed")\n'
        '        print()\n'
        '        print("  run one on its own to see the whole failure:")\n'
        '        print("    cd projects/ && python3 -m pytest -q")',
    ),
    (
        "a project with no tests is counted as a pass",
        "test_all_projects.py",
        '    if completed.returncode == 5:\n'
        '        result.status = "empty"\n'
        '        result.detail = "no tests were collected"',
        '    if completed.returncode == 99:\n'
        '        result.status = "empty"\n'
        '        result.detail = "no tests were collected"',
    ),
    (
        "the warnings summary is read as the totals",
        "test_all_projects.py",
        "    summary = \"\"\n"
        "    for line in output.splitlines():\n"
        "        stripped = line.strip()\n"
        "        if _TIMING.search(stripped):\n"
        "            summary = stripped",
        "    summary = \"\"\n"
        "    for line in output.splitlines():\n"
        "        stripped = line.strip()\n"
        "        if _TIMING.search(stripped) and not summary:\n"
        "            summary = stripped",
    ),
    (
        "the projects are not found at all",
        "test_all_projects.py",
        "        if not (entry / \"tests\").is_dir():\n            continue",
        "        if True:\n            continue",
    ),
    (
        "the clock is not moved when the clock is asked for",
        "test_all_projects.py",
        "        command = [\n"
        "            sys.executable,\n"
        "            str(CLOCK_PROBE),\n"
        "            clock,\n"
        "            \"-p\",\n"
        "            \"no:cacheprovider\",\n"
        "        ]",
        "        command = [sys.executable, \"-m\", \"pytest\", \"-p\", \"no:cacheprovider\"]",
    ),
    (
        "the clock probe does not move the clock",
        "clock_probe.py",
        "    class _FakeDate(datetime.date):\n"
        "        @classmethod\n"
        "        def today(cls) -> datetime.date:\n"
        "            return target",
        "    class _FakeDate(datetime.date):\n"
        "        @classmethod\n"
        "        def today(cls) -> datetime.date:\n"
        "            return datetime.date.today()",
    ),
    (
        "the check clock flag does not move the clock",
        "test_all_projects.py",
        "    if offset is None and args.check_clock:\n        offset = \"1\"",
        "    if False:\n        offset = \"1\"",
    ),
]


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the root tests in a copy of the project."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    print("baseline: suite passes")
    ok, output = run_suite(ROOT)
    if not ok:
        print(output)
        print("  BROKEN       the suite does not pass before anything is broken")
        return 1

    caught = 0
    uncaught: list[str] = []

    for label, relpath, old, new in REVERTS:
        target = ROOT / relpath
        original = target.read_text()
        if old not in original:
            uncaught.append(f"{label} (the code to break is not there)")
            print(f"  NOT GUARDED {label} (the code to break is not there)")
            continue

        target.write_text(original.replace(old, new, 1))
        try:
            ok, output = run_suite(ROOT)
        finally:
            target.write_text(original)

        if ok:
            uncaught.append(label)
            print(f"  NOT GUARDED {label} again")
        else:
            caught += 1
            print(f"  caught      {label} again")

    print()
    print(f"{caught} of {len(REVERTS)} defects are guarded by a test")

    if uncaught:
        print()
        print("these defects are not guarded by anything:")
        for label in uncaught:
            print(f"  - {label}")
        return 1

    print("every defect found while building this is guarded by a test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
