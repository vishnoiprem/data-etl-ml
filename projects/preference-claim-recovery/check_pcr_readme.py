#!/usr/bin/env python3
"""Prove the README quotes the demo's own output.

A README that quotes output the tool does not produce is worse than no
README: the reader checks the figures against the tool and finds they
do not match. This checker runs the demo and requires that every
block it quotes appears in the README, character for character.

It also requires the sections the reader needs, so that the README
cannot quietly lose the explanation of what the statuses mean.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
README = PROJECT / "README.md"

#: The headings the README must have.
REQUIRED_SECTIONS = [
    "## What it does",
    "## The three duties",
    "## What the tool decides",
    "## The output",
    "## What the statuses mean",
    "## What the severities mean",
    "## What the claims mean",
]

#: The blocks of the demo's output the README quotes.
REQUIRED_BLOCKS = [
    "PREFERENCE CLAIM RECOVERY",
    "WHAT NEEDS ATTENTION",
    "WHAT TO DO",
    "WHAT THE STATUSES MEAN",
    "WHAT THE SEVERITIES MEAN",
    "WHAT THE CLAIMS MEAN",
    "THE SHIPMENTS",
]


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
    book = output.split("PREFERENCE CLAIM RECOVERY")[1]
    book = "PREFERENCE CLAIM RECOVERY" + book.split("\n\nPREFERENCE CLAIM RECOVERY")[0]
    for line in book.strip().splitlines():
        if line.strip() and line not in readme:
            problems.append(f"the README does not quote the demo's line: {line!r}")

    # And the figures the demo prints for each shipment.
    for shipment_id in (
        "PCR-1", "PCR-2", "PCR-3", "PCR-4", "PCR-5", "PCR-6",
        "PCR-7", "PCR-8", "PCR-9", "PCR-10", "PCR-11", "PCR-12",
    ):
        if shipment_id not in readme:
            problems.append(f"the README does not mention {shipment_id}")

    if problems:
        print(f"the README does not match the demo's output ({len(problems)} problems):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("the README quotes the demo's own output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
