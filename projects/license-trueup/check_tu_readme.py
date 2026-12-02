#!/usr/bin/env python3
"""Check the README quotes the demo's own output.

A README that shows made-up output is worse than one that shows
nothing: it tells the reader the tool produces numbers it does not
produce. Every block of report output in the README has to be
something the demo actually prints, character for character.

The check is deliberately strict. A block that the demo prints in a
different order, or with different spacing, or with a different
number, is a failure.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

#: The fenced blocks in the README.
BLOCK = re.compile(r"```(?:[a-z]*)\n(.*?)```", re.DOTALL)


def is_report_output(text: str) -> bool:
    """Whether a fenced block is report output rather than a command.

    The demo prints accounts, an account list and a summary. It does
    not print shell commands, so a block with a command in it is not
    report output.

    The README also quotes *fragments* of the output -- a LINES table
    on its own, a list of reasons on its own -- because a whole block
    for four lines of it is unreadable. Those fragments are still
    output, and they drift just as easily, so they are checked too.
    """
    if "====" in text:
        return True
    stripped = text.lstrip()
    for prefix in ("ACCOUNT:", "ACCOUNT LIST", "SUMMARY", "LINES", "DECISION:", "WHY"):
        if stripped.startswith(prefix):
            return True
    # The tail of the regression checker's own output.
    if stripped.startswith("41 of 41 defects are guarded"):
        return True
    if stripped.startswith("every defect found while building"):
        return True
    return False


def normalise(text: str) -> str:
    """Strip trailing whitespace from every line.

    The report pads its table cells, so the demo's lines end in
    spaces. A markdown file cannot be relied on to keep trailing
    spaces -- editors strip them and git warns about them -- so the
    comparison ignores them. Everything else is compared exactly:
    the words, the numbers, the order, the spacing between columns.
    """
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def main() -> int:
    completed = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if completed.returncode != 0:
        print(completed.stdout + completed.stderr)
        print("  BROKEN       the demo did not run")
        return 1

    demo = normalise(completed.stdout)

    # The README also quotes the regression checker's own tail. That
    # is not the demo's output, so it is checked against the checker's
    # output instead.
    regressed = subprocess.run(
        [sys.executable, "check_tu_regressions.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=600,
    )
    checker = normalise(regressed.stdout)

    readme = (ROOT / "README.md").read_text()

    blocks = BLOCK.findall(readme)
    outputs = [b for b in blocks if is_report_output(b)]

    if not outputs:
        print("  BROKEN       the README quotes no output at all")
        return 1

    failures: list[str] = []
    for output in outputs:
        normalised = normalise(output)
        if normalised.startswith("41 of 41 defects are guarded"):
            if normalised not in checker:
                failures.append(output.strip().splitlines()[0])
            continue
        if normalised not in demo:
            failures.append(output.strip().splitlines()[0] if output.strip() else "(empty)")

    print(f"checked {len(blocks)} block(s) / {len(outputs)} of them are report output")

    if failures:
        print()
        print("these blocks are not what the demo prints:")
        for line in failures:
            print(f"  - {line}")
        return 1

    print("every output block in the README is what the demo prints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
