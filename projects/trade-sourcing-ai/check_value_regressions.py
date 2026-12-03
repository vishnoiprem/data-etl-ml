#!/usr/bin/env python3
"""Break the value code on purpose, and check the tests notice.

Every defect that was found while building this is listed below. Each
one is a real mistake that was made, found by running the thing and
reading the output, and fixed. The fix is in the source code; the test
is the guard.

This script puts each defect back, runs the suite, and checks that the
suite fails. A defect that the suite still passes is not guarded by
anything, and the guard has to be written before the project is
finished.

The rule that keeps this honest: a test that recomputes a summary from
the summary's own fields passes whatever the summary says. Both of the
tests that used to do that here were rewritten to compare against the
*decision*, which is an independent source of truth.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

#: The sibling project this one reasons over. The corpus module loads it
#: by path relative to the project root, so the copy has to bring it
#: along or nothing imports.
SIBLING = ROOT.parent / "realtime-stock-pipeline"


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=900,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


# (label, file relative to the project root, old text, new text)
REVERTS: list[tuple[str, str, str, str]] = [
    # --- The summary contradicts the rows above it ------------------
    (
        "the summary sums the naive baseline again",
        "src/trade_sourcing_ai/value.py",
        "    total_captured = sum(r.captured_margin_usd for r in reports)",
        "    total_captured = sum(r.margin_captured_vs_naive_usd for r in reports)",
    ),
    (
        "the summary does not report both baselines",
        "src/trade_sourcing_ai/value.py",
        """        "total_margin_captured_vs_naive_usd": round(
            sum(r.margin_captured_vs_naive_usd for r in reports), 2
        ),
""",
        "",
    ),
    (
        "the summary does not say which baseline it used",
        "src/trade_sourcing_ai/value.py",
        '        "margin_captured_measured_against": measured_against,\n',
        "",
    ),
    # --- The rule is stated twice, so it drifts ----------------------
    (
        "the captured margin is not the stronger baseline",
        "src/trade_sourcing_ai/value.py",
        """        return max(
            self.margin_captured_vs_naive_usd,
            self.margin_captured_vs_status_quo_usd,
        )""",
        "        return self.margin_captured_vs_naive_usd",
    ),
    (
        "the captured margin names the wrong baseline",
        "src/trade_sourcing_ai/value.py",
        (
            '        if self.margin_captured_vs_naive_usd '
            '>= self.margin_captured_vs_status_quo_usd:\n'
            '            return "cheapest quote"\n'
            '        return "status quo shortlist"'
        ),
        '        return "cheapest quote"',
    ),
    (
        "the scenarios measure against the naive baseline only",
        "src/trade_sourcing_ai/value.py",
        "    captures = report.captured_margin_usd",
        "    captures = report.margin_captured_vs_naive_usd",
    ),
    (
        "the payback measures against the naive baseline only",
        "src/trade_sourcing_ai/value.py",
        "    captured = max(margin_vs_naive, margin_vs_status_quo)",
        "    captured = margin_vs_naive",
    ),
    # --- The price parser can be made to burn time -----------------
    # The obvious spelling of the number pattern is `[\d,]+(?:\.\d+)?`.
    # The outer group and the inner optional group can both consume the
    # same digits, so a match that fails makes the engine try every way
    # of splitting the run between them -- quadratic in the length of
    # the string. The string arrives over HTTP from
    # `POST /quotes/compare`, so the cost is the caller's to pay.
    (
        "the price pattern is ambiguous again",
        "src/trade_sourcing_ai/quotes.py",
        '    rf"(?<![\\d.,]){_NUMBER_PATTERN}\\s*(?:US\\$|\\$|USD)\\b", re.IGNORECASE',
        '    r"([\\d,]+(?:\\.\\d+)?)\\s*(?:US\\$|\\$|USD)\\b", re.IGNORECASE',
    ),
]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "projects"
        base.mkdir(parents=True)
        project = base / "trade-sourcing-ai"
        shutil.copytree(
            ROOT,
            project,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
        )
        # The sibling project has to sit alongside, or the corpus cannot
        # load the trade-finder modules and every test errors out.
        shutil.copytree(
            SIBLING,
            base / "realtime-stock-pipeline",
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
        )

        print("baseline: suite passes")
        ok, output = run_suite(project)
        if not ok:
            print(output)
            print("  BROKEN       the suite does not pass before anything is broken")
            return 1

        caught = 0
        uncaught: list[str] = []

        for label, relpath, old, new in REVERTS:
            target = project / relpath
            original = target.read_text()
            if old not in original:
                uncaught.append(f"{label} (the code to break is not there)")
                print(f"  NOT GUARDED {label} (the code to break is not there)")
                continue

            target.write_text(original.replace(old, new, 1))
            ok, output = run_suite(project)
            target.write_text(original)

            if ok:
                uncaught.append(label)
                print(f"  NOT GUARDED {label} again")
            else:
                caught += 1
                print(f"  caught      {label} again")

        print()
        print(f"{caught} of {len(REVERTS)} defects are guarded by a test")

        if uncaught:
            print()
            print("these defects are not guarded by anything:")
            for label in uncaught:
                print(f"  - {label}")
            return 1

        print("every defect found while building this is guarded by a test")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
