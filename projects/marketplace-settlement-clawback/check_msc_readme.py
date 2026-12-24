#!/usr/bin/env python3
"""Prove the README quotes the demo's own output.

A README that quotes output the tool does not produce is worse than no
README: the reader checks the figures against the tool and finds they
do not match. This checker runs the demo and requires that every
block it quotes appears in the README, character for character.

It also requires the sections the reader needs, so that the README
cannot quietly lose the explanation of what the severities mean.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
README = PROJECT / "README.md"

#: The headings the README must have.
REQUIRED_SECTIONS = [
    "## What it does",
    "## The checks",
    "## What the tool decides",
    "## The output",
    "## What the leaks mean",
    "## What the severities mean",
]

#: The blocks of the demo's output the README quotes.
REQUIRED_BLOCKS = [
    "MARKETPLACE SETTLEMENT CLAWBACK",
    "WHAT NEEDS ATTENTION",
    "WHAT TO DO",
    "WHAT THE LEAKS MEAN",
    "WHAT THE SEVERITIES MEAN",
    "THE LEAKS",
]

#: Every settlement line the demo carries.
LINE_IDS = (
    "SL-0001",
    "SL-0002",
    "SL-0003",
    "SL-0004",
    "SL-0005",
    "SL-0006",
    "SL-0007",
    "SL-0008",
    "SL-0009",
    "SL-0010",
    "SL-0011",
    "SL-0012",
    "SL-0013",
    "SL-0014",
    "SL-0015",
    "SL-0016",
    "SL-0017",
    "SL-0018",
    "SL-0019",
    "SL-0020",
    "SL-0021",
    "SL-0022",
    "SL-0023",
    "SL-0024",
    "SL-0025",
    "SL-0026",
    "SL-0901",
)


def _demo_output() -> str:
    """The demo's output."""
    result = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=PROJECT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(f"the demo failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout


def main() -> int:
    """Check the README against the demo."""
    if not README.exists():
        print("the README does not exist")
        return 1

    readme = README.read_text()
    output = _demo_output()
    problems: list[str] = []

    for section in REQUIRED_SECTIONS:
        if section not in readme:
            problems.append(f"the README has no {section!r} section")

    for block in REQUIRED_BLOCKS:
        if block not in readme:
            problems.append(f"the README does not mention {block!r}")
        if block not in output:
            problems.append(f"the demo does not produce {block!r}")

    # The book the demo prints has to be in the README word for word.
    book = output.split("MARKETPLACE SETTLEMENT CLAWBACK")[1]
    book = "MARKETPLACE SETTLEMENT CLAWBACK" + book.split("\n\nTHE LEAKS")[0]
    for line in book.strip().splitlines():
        if line.strip() and line not in readme:
            problems.append(f"the README does not quote the demo's line: {line!r}")

    # And every settlement line in the demo has to be in the README.
    for line_id in LINE_IDS:
        if line_id not in readme:
            problems.append(f"the README does not mention {line_id!r}")

    if problems:
        print(f"the README does not match the demo's output ({len(problems)} problems):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("the README quotes the demo's own output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
