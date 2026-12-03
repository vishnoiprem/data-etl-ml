#!/usr/bin/env python3
"""Prove the README quotes the demo's own output.

A README that quotes output the tool does not produce is worse than no
README: the reader checks the figures against the tool and finds they do
not match. This checker runs the demo and requires that the blocks it
quotes appear in the README, character for character.

It also requires the sections the reader needs, so that the README cannot
quietly lose the explanation of what the resolutions mean.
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
    "## What the resolutions mean",
    "## What the severities mean",
]

#: The blocks of the demo's output the README quotes.
REQUIRED_BLOCKS = [
    "THE BOOK OF CARGO INSURANCE CLAIMS",
    "WHAT THE BOOK LOOKS LIKE",
    "WHAT FALLS DUE SOON",
    "WHAT CAN BE RECOVERED",
    "WHAT STILL NEEDS WORK",
    "WHAT THE INSURER DECLINED",
    "WHAT HAS BEEN SETTLED",
    "WHAT THE RESOLUTIONS MEAN",
    "WHAT THE SEVERITIES MEAN",
]

#: Every claim the demo carries.
REFERENCES = (
    "CLM-2026-0114",
    "CLM-2026-0121",
    "CLM-2026-0133",
    "CLM-2026-0140",
    "CLM-2026-0144",
    "CLM-2026-0147",
    "CLM-2025-0987",
    "CLM-2026-0151",
    "CLM-2026-0155",
    "CLM-2026-0158",
    "CLM-2026-0162",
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

    # The headline the README quotes has to be the headline the tool prints.
    headline = [
        line
        for line in output.splitlines()
        if "is at stake in this book" in line
    ]
    if not headline:
        problems.append("the demo prints no headline")
    else:
        if headline[0] not in readme:
            problems.append(f"the README does not quote the headline: {headline[0]!r}")

    # And every claim in the demo has to be in the README.
    for reference in REFERENCES:
        if reference not in readme:
            problems.append(f"the README does not mention {reference!r}")
        if reference not in output:
            problems.append(f"the demo does not carry {reference!r}")

    # The two glossaries are quoted in full, so every line of them has to
    # be in the README. They are the part of the report a reader is most
    # likely to quote back, and the part most likely to drift.
    for heading in ("WHAT THE RESOLUTIONS MEAN", "WHAT THE SEVERITIES MEAN"):
        if heading not in output:
            problems.append(f"the demo does not produce {heading!r}")
            continue
        tail = output.split(heading)[1]
        for line in tail.splitlines():
            if not line.strip():
                continue
            if line.startswith("  ") and not line.startswith("      "):
                # A sub-heading, not prose.
                if line not in readme:
                    problems.append(f"the README does not quote {heading}'s entry: {line!r}")
                continue
            if line.strip() and line not in readme:
                problems.append(f"the README does not quote {heading}'s line: {line!r}")

    if problems:
        print(f"the README does not match the demo's output ({len(problems)} problems):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("the README quotes the demo's own output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
