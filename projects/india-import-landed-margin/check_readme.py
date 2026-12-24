#!/usr/bin/env python3
"""Prove the README quotes the demo's own output.

A README that quotes output the tool does not produce is worse than no
README: the reader checks the figures against the tool and finds they
do not match. This checker runs the demo and requires that every
block it quotes appears in the README, character for character.

It also requires the sections the reader needs, so that the README
cannot quietly lose the explanation of what the numbers mean -- and
so that a README which stops warning about the contested duty rate
fails the check.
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
    "## What the tool decides",
    "## The output",
    "## What the numbers mean",
    "## What this does not do",
]

#: The blocks of the demo's output the README quotes.
REQUIRED_BLOCKS = [
    "WHAT A FIRST IMPORT ORDER INTO INDIA REALLY COSTS",
    "HOW MUCH TO ORDER, AND WHETHER IT WORKS AT ALL",
    "WHAT IT COSTS TO BRING IT IN",
    "WHAT IT EARNS BACK",
    "THE VERDICT",
    "HOW MUCH TO ORDER",
    "WHAT THE OPTIONS LOOK LIKE",
    "WHAT TO DO",
]

#: The words the README must carry, so that the warnings cannot be
#: quietly dropped.
REQUIRED_PHRASES = [
    "contested",
    "creditable",
    "chargeable weight",
    "MOQ",
]

#: The sibling project this one must stay distinguishable from. The
#: repo has two landed-cost tools and they charge duty on different
#: bases for different customs regimes; a reader who finds one must be
#: able to tell it apart from the other without reading the source.
REQUIRED_SIBLING = [
    "landed-cost-duty-calculator",
    "CIF",
    "goods value",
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


def _count_tests(path: Path) -> int:
    """How many test functions the file has.

    The tests live inside classes, so the definitions are indented.
    """
    count = 0
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("def test_") and "(" in stripped:
            count += 1
    return count


def _count_reverts() -> int:
    """How many defects the regression checker guards."""
    sys.path.insert(0, str(PROJECT))
    from check_regressions import REVERTS

    return len(REVERTS)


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

    for phrase in REQUIRED_PHRASES:
        if phrase not in readme:
            problems.append(f"the README does not mention {phrase!r}")

    for phrase in REQUIRED_SIBLING:
        if phrase not in readme:
            problems.append(
                f"the README does not mention the sibling project {phrase!r} -- "
                "a reader cannot tell the two landed-cost tools apart"
            )

    # Every line the demo prints that is worth quoting has to be in the
    # README word for word. The demo's own output is the only source
    # of truth for the figures.
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        # The rules and separators are decoration; the figures are
        # not. Skip the banner and the horizontal rules.
        if set(stripped) <= {"=", "-"}:
            continue
        if stripped.startswith("rates quoted as at"):
            continue
        if stripped not in readme:
            problems.append(f"the README does not quote the demo's line: {stripped!r}")

    # The README quotes how many tests and how many defects there are.
    # Those numbers drift the moment a test is added, and a README that
    # under-counts its own guards is quietly wrong, so they are counted
    # here rather than trusted.
    engine_tests = _count_tests(PROJECT / "tests" / "test_engine.py")
    if f"{engine_tests} tests" not in readme:
        problems.append(
            f"the README does not say that test_engine.py has {engine_tests} tests"
        )

    reverts = _count_reverts()
    if f"{reverts} defects" not in readme:
        problems.append(
            f"the README does not say that there are {reverts} defects guarded"
        )

    if problems:
        print(f"the README does not match the demo's output ({len(problems)} problems):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("the README quotes the demo's own output")
    return 0


if __name__ == "__main__":
    sys.exit(main())
