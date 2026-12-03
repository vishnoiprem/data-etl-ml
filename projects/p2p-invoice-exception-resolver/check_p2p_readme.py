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
    "## What the exceptions mean",
    "## What the severities mean",
]

#: The blocks of the demo's output the README quotes.
REQUIRED_BLOCKS = [
    "P2P INVOICE EXCEPTION RESOLVER",
    "WHAT NEEDS ATTENTION",
    "WHAT TO DO",
    "WHAT THE EXCEPTIONS MEAN",
    "WHAT THE SEVERITIES MEAN",
    "THE INVOICES",
]

#: Every invoice the demo carries.
INVOICE_NUMBERS = (
    "INV-2026-9001",
    "INV-2026-9002",
    "INV-2026-9003",
    "INV-2026-9004",
    "INV-2026-9005",
    "INV-2026-9006",
    "INV-2026-9007",
    "INV-2026-9008",
    "INV-2026-9009",
    "INV-2026-9010",
    "INV-2026-9011",
    "INV-2026-9012",
    "CN-2026-0121",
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
    book = output.split("P2P INVOICE EXCEPTION RESOLVER")[1]
    book = "P2P INVOICE EXCEPTION RESOLVER" + book.split("\n\nTHE INVOICES")[0]
    for line in book.strip().splitlines():
        if line.strip() and line not in readme:
            problems.append(f"the README does not quote the demo's line: {line!r}")

    # And every invoice in the demo has to be in the README.
    for number in INVOICE_NUMBERS:
        if number not in readme:
            problems.append(f"the README does not mention {number!r}")

    if problems:
        print(f"the README does not match the demo's output ({len(problems)} problems):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("the README quotes the demo's own output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
