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

    The demo prints reports and nothing else -- no shell commands and
    no Python -- so a block with either in it is not report output.
    """
    if "12-MONTH FORECAST" in text:
        return True
    if "BUSINESS IS LOSING MONEY" in text:
        return True
    if "HEALTHY BUSINESS" in text:
        return True
    if "BUSINESS NEEDS ATTENTION" in text:
        return True
    if "WORKABLE BUSINESS" in text:
        return True
    # The findings block: the advice, with its severity labels.
    if "[CRITICAL]" in text or "[WARNING]" in text or "[INFO]" in text:
        return True
    # The summary block: the headline banner and the tier table, which
    # is the block a reader adds up to check against the headline.
    if "MRR $" in text and "tier" in text:
        return True
    if "MRR $" in text and "Gross profit" in text:
        return True
    return False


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
    demo_lines = demo.splitlines()
    for output in outputs:
        body = output.strip()
        if body in demo:
            continue

        # A block may quote part of a report -- the first few rows of
        # the tier table, say. The lines still have to be a
        # *contiguous* run of the demo's own lines, in the order the
        # demo prints them. Checking each line on its own would let a
        # block quote the right lines in the wrong order, or with one
        # of them changed.
        lines = body.splitlines()
        found = False
        for start in range(len(demo_lines) - len(lines) + 1):
            if demo_lines[start : start + len(lines)] == lines:
                found = True
                break
        if found:
            continue
        failures.append(lines[0] if lines else "(empty)")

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
