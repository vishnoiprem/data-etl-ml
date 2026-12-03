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
    "PAYROLL GHOST EMPLOYEE EXPOSURE",
    "WHAT NEEDS ATTENTION",
    "WHAT TO DO",
    "WHAT THE FINDINGS MEAN",
    "WHAT THE SEVERITIES MEAN",
    "THE EMPLOYEES",
]

#: Every employee the demo carries.
EMPLOYEE_IDS = (
    "EMP-1001",
    "EMP-1042",
    "EMP-1078",
    "EMP-1105",
    "EMP-1106",
    "EMP-1150",
    "EMP-1151",
    "EMP-1188",
    "EMP-1211",
    "EMP-1240",
    "EMP-1290",
    "EMP-1317",
    "EMP-1345",
    "EMP-1346",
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
    book = output.split("PAYROLL GHOST EMPLOYEE EXPOSURE")[1]
    book = "PAYROLL GHOST EMPLOYEE EXPOSURE" + book.split("\n\nTHE EMPLOYEES")[0]
    for line in book.strip().splitlines():
        if line.strip() and line not in readme:
            problems.append(f"the README does not quote the demo's line: {line!r}")

    # And every employee in the demo has to be in the README.
    for employee_id in EMPLOYEE_IDS:
        if employee_id not in readme:
            problems.append(f"the README does not mention {employee_id!r}")

    if problems:
        print(f"the README does not match the demo's output ({len(problems)} problems):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("the README quotes the demo's own output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
