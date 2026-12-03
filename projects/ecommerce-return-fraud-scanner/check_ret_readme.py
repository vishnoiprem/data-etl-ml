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
    "## What the findings mean",
    "## What the severities mean",
]

#: The blocks of the demo's output the README quotes.
REQUIRED_BLOCKS = [
    "ECOMMERCE RETURN FRAUD SCANNER",
    "WHAT NEEDS ATTENTION",
    "WHAT TO DO",
    "WHAT THE FINDINGS MEAN",
    "WHAT THE SEVERITIES MEAN",
    "THE RETURNS",
    "THE CUSTOMERS",
]

#: Every return the demo carries.
RETURN_IDS = (
    "RET-2001",
    "RET-2002",
    "RET-2003",
    "RET-2004",
    "RET-2005",
    "RET-2006",
    "RET-2007",
    "RET-2008",
    "RET-2009",
    "RET-2010",
    "RET-2011",
    "RET-2013",
    "RET-2014",
    "RET-2015",
    "RET-2016",
)

#: Every customer the demo carries.
CUSTOMER_IDS = (
    "CUST-100",
    "CUST-101",
    "CUST-102",
    "CUST-103",
    "CUST-104",
    "CUST-105",
    "CUST-106",
    "CUST-107",
    "CUST-108",
    "CUST-109",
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

    # The headline block the demo prints has to be in the README word
    # for word.
    book = output.split("ECOMMERCE RETURN FRAUD SCANNER")[1]
    book = "ECOMMERCE RETURN FRAUD SCANNER" + book.split("\n\nTHE RETURNS")[0]
    for line in book.strip().splitlines():
        if line.strip() and line not in readme:
            problems.append(f"the README does not quote the demo's line: {line!r}")

    # And every return and customer in the demo has to be in the
    # README.
    for number in RETURN_IDS:
        if number not in readme:
            problems.append(f"the README does not mention {number!r}")

    for number in CUSTOMER_IDS:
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
