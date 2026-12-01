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

#: The headings the report prints, so a block of report output can be
#: told apart from a block of shell commands or Python.
MARKERS = (
    "THE QUOTAS",
    "WHAT NEEDS ATTENTION",
    "WHAT STOPS TRADE",
    "WHAT COSTS MONEY",
    "WHAT TO DO",
    "WHAT THE STATUSES MEAN",
    "WHAT THE SEVERITIES MEAN",
    "WHAT THE KINDS OF QUOTA MEAN",
    "THE QUOTA",
)


def is_report_output(text: str) -> bool:
    """Whether a fenced block is report output rather than a command.

    The demo prints a report. It does not print shell commands or
    Python, so a block with either in it is not report output.
    """
    return any(marker in text for marker in MARKERS)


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

    demo = completed.stdout
    readme = (ROOT / "README.md").read_text()

    blocks = BLOCK.findall(readme)
    outputs = [b for b in blocks if is_report_output(b)]

    if not outputs:
        print("  BROKEN       the README quotes no output at all")
        return 1

    failures: list[str] = []
    for output in outputs:
        if output.strip() not in demo:
            first = output.strip().splitlines()[0] if output.strip() else "(empty)"
            failures.append(first)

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
