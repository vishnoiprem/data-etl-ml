#!/usr/bin/env python3
"""Run every project's tests and report one number.

The projects in this repository are separate — each has its own
`pytest.ini`, its own package name, its own virtual-environment
expectations — but they are all the same shape: a `src/` tree, a `tests/`
tree, and a suite that runs on its own.

This runs them all, one after the other, and reports:

- how many projects passed, failed, or could not be run at all
- how many tests passed and how many failed, across the lot
- the pass rate as a percentage
- which project failed, and why, so it can be fixed

The pass rate is the number that matters. A suite that passes does not
prove a project works — that is what the per-project regression scripts
are for — but a suite that *fails* proves the project is broken, and
this is the thing that says so across the whole set at once.

Usage:

    python3 test_all_projects.py            # every project
    python3 test_all_projects.py --fast     # skip the slow ones
    python3 test_all_projects.py supplier   # only projects matching a word
    python3 test_all_projects.py -v         # show each project's output
    python3 test_all_projects.py --clock 2026-12-01
                                             # run everything as if it
                                             # were another day

Exit status is 0 when every project passed, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECTS = ROOT / "projects"

#: The script that moves the clock, so a test that depends on today's
#: date is caught rather than discovered tomorrow.
CLOCK_PROBE = ROOT / "clock_probe.py"

#: Projects that need something the repo does not have (a database, a
#: broker, a network). Every project here runs on its own, so this is
#: empty — it is kept because a project added later may need it, and
#: the flag that reads it already exists.
SLOW: set[str] = set()

#: The pytest summary line looks like:
#:   64 passed in 0.19s
#:   3 failed, 58 passed, 1 skipped in 1.20s
#:   5 errors in 0.31s
_COUNT = re.compile(r"(\d+)\s+(passed|failed|error|errors|skipped|xfailed|xpassed)")

#: pytest ends its summary line with the time it took, like `in 1.20s`.
#: That is what distinguishes the totals from everything else.
_TIMING = re.compile(r"\bin\s+[\d.]+s\b")


@dataclass
class Result:
    """What happened to one project's tests."""

    name: str
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errored: int = 0
    seconds: float = 0.0
    status: str = "ok"
    detail: str = ""
    output: str = field(default="", repr=False)

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.skipped + self.errored

    @property
    def rate(self) -> float:
        """The share of the tests that passed, as a percentage."""
        if not self.total:
            return 100.0
        return (self.passed / self.total) * 100.0


def discover(pattern: str | None) -> list[Path]:
    """The projects that have a test suite, in a stable order.

    An absolute path is taken as one project, so the runner can be
    pointed at a project outside this repository. That is how the
    clock guard is tested: a throwaway project built to be a time
    bomb.
    """
    if pattern:
        candidate = Path(pattern)
        if candidate.is_absolute():
            if candidate.is_dir() and (candidate / "tests").is_dir():
                return [candidate]
            return []

    if not PROJECTS.is_dir():
        return []

    found = []
    for entry in sorted(PROJECTS.iterdir()):
        if not entry.is_dir():
            continue
        if not (entry / "tests").is_dir():
            continue
        if pattern and pattern.lower() not in entry.name.lower():
            continue
        found.append(entry)

    return found


def parse_counts(output: str) -> tuple[int, int, int, int]:
    """Pull the passed, failed, skipped and error counts out of pytest's output.

    pytest prints one summary line with the totals on it. It looks
    like `3 failed, 58 passed, 1 skipped in 1.20s`, and the order of
    the parts varies with what happened, so the line is scanned for
    every count it holds rather than being read position by position.

    The line is found by its ending — pytest always finishes the
    summary with the time it took, like `in 1.20s` — and it is the
    last line that does so. Anchoring on that is what tells the totals
    apart from the rest of the output, which is full of lines that
    mention a number and the word "passed".
    """
    passed = failed = skipped = errored = 0

    # The summary is the last line that ends with the time it took.
    # pytest prints nothing after it, and the warnings summary above it
    # can end the same way, so the last one is the right one.
    summary = ""
    for line in output.splitlines():
        stripped = line.strip()
        if _TIMING.search(stripped):
            summary = stripped

    for number, word in _COUNT.findall(summary):
        if word == "passed":
            passed += int(number)
        elif word == "failed":
            failed += int(number)
        elif word in ("error", "errors"):
            errored += int(number)
        elif word in ("skipped", "xfailed", "xpassed"):
            skipped += int(number)

    return passed, failed, skipped, errored


def run_project(path: Path, verbose: bool, clock: str | None = None) -> Result:
    """Run one project's tests.

    With `clock` set to a date, the project's own modules are run with
    the clock moved to that date. That catches a test which depends on
    today's date: it passes today and fails tomorrow, and the failure
    looks like a bug in the code rather than a bug in the test.
    """
    name = path.name
    result = Result(name=name)

    if clock:
        command = [
            sys.executable,
            str(CLOCK_PROBE),
            clock,
            "-p",
            "no:cacheprovider",
        ]
    else:
        # No -q here on purpose. Several projects set `addopts = -q` in
        # their own pytest.ini, and a second -q makes pytest so quiet it
        # stops printing the summary line the counts come from.
        command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"]

    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=path,
            capture_output=True,
            text=True,
            timeout=900,
        )
    except subprocess.TimeoutExpired:
        result.status = "timeout"
        result.detail = "took longer than 15 minutes"
        result.seconds = time.monotonic() - started
        return result
    except OSError as exc:
        result.status = "broken"
        result.detail = f"could not be run: {exc}"
        result.seconds = time.monotonic() - started
        return result

    result.seconds = time.monotonic() - started
    output = completed.stdout + completed.stderr
    result.output = output

    result.passed, result.failed, result.skipped, result.errored = parse_counts(output)

    # pytest exits 5 when it collected no tests at all. That is not a
    # pass. A project with no tests has not been tested, and saying it
    # has would put a hundred percent of nothing into the rate.
    if completed.returncode == 5:
        result.status = "empty"
        result.detail = "no tests were collected"
        return result

    if completed.returncode == 0:
        result.status = "ok"
        if result.total == 0:
            # pytest said it was happy but the totals could not be
            # read, so the counts cannot be trusted.
            result.status = "empty"
            result.detail = "no tests were collected"
        return result

    result.status = "failed"

    # Say what went wrong, not just that something did.
    for line in output.splitlines():
        if line.startswith("ERROR ") or line.startswith("E   ") or "ModuleNotFoundError" in line:
            result.detail = line.strip()
            break
    if not result.detail:
        result.detail = f"{result.failed} failed, {result.errored} errored"

    return result


def report(results: list[Result], verbose: bool, clock: str | None = None) -> int:
    """Print the results, and return the number to exit with."""
    width = max((len(r.name) for r in results), default=10)
    width = max(width, 10)

    print()
    print("=" * (width + 46))
    print("  EVERY PROJECT, TESTED")
    if clock:
        print(f"  (the clock is set to {clock})")
    print("=" * (width + 46))
    print()

    for result in results:
        mark = {"ok": "  ok  ", "empty": "empty ", "failed": "FAIL  ", "timeout": "TIME "}.get(
            result.status, "????? "
        )
        if result.status == "ok":
            line = f"  {result.passed:>5} passed"
            if result.skipped:
                line += f", {result.skipped} skipped"
            line += f" in {result.seconds:>5.1f}s"
        else:
            line = f"{result.detail[:38]:<40}"
        print(f"{mark} {result.name:<{width}}  {line}")

        if result.status != "ok" and result.detail:
            print(f"        {result.detail[:100]}")

    print()
    print("-" * (width + 46))

    total_passed = sum(r.passed for r in results)
    total_failed = sum(r.failed for r in results)
    total_skipped = sum(r.skipped for r in results)
    total_errored = sum(r.errored for r in results)
    total = total_passed + total_failed + total_skipped + total_errored

    ok_projects = [r for r in results if r.status == "ok"]
    bad_projects = [r for r in results if r.status == "failed"]
    empty_projects = [r for r in results if r.status == "empty"]
    broken_projects = [r for r in results if r.status in ("timeout", "broken")]

    rate = (total_passed / total * 100.0) if total else 100.0

    print(f"  projects   {len(ok_projects)} ok, {len(bad_projects)} failed, "
          f"{len(empty_projects)} empty, {len(broken_projects)} could not run")
    print(f"  tests      {total_passed} passed, {total_failed} failed, "
          f"{total_skipped} skipped, {total_errored} errored")
    print(f"  pass rate  {rate:.2f}%  ({total_passed} of {total})")
    print()

    if bad_projects or broken_projects or empty_projects:
        print("  to fix:")
        for result in bad_projects + broken_projects + empty_projects:
            print(f"    - {result.name}: {result.detail}")
        print()
        print("  run one on its own to see the whole failure:")
        first = (bad_projects + broken_projects + empty_projects)[0]
        print(f"    cd projects/{first.name} && python3 -m pytest -q")
        print()
        return 1

    print("  every project's tests pass")
    print()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run every project's tests and report the pass rate.",
    )
    parser.add_argument(
        "pattern",
        nargs="?",
        default=None,
        help="only run projects whose name contains this",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="show each project's full output",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="also run the projects that need a database or a broker",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the results as JSON",
    )
    parser.add_argument(
        "--clock",
        default=None,
        metavar="YYYY-MM-DD",
        help=(
            "run every project as if it were this date, to catch tests "
            "that depend on today's date"
        ),
    )
    parser.add_argument(
        "--clock-offset",
        default=None,
        metavar="DAYS",
        help=(
            "run every project as if it were this many days from now; "
            "use --check-clock to run the whole sweep a day out"
        ),
    )
    parser.add_argument(
        "--check-clock",
        action="store_true",
        help=(
            "run every project as if it were tomorrow, to catch a test "
            "that depends on today's date"
        ),
    )
    args = parser.parse_args()

    # The clock can be set to a date, or to a number of days from now.
    # A day is the useful offset: it catches a test that hardcodes
    # today's date, and it leaves a recency window — measured in
    # hours — with fixtures that still make sense.
    clock = args.clock
    offset = args.clock_offset
    if offset is None and args.check_clock:
        offset = "1"
    if clock is None and offset is not None:
        import datetime

        clock = (
            datetime.date.today() + datetime.timedelta(days=int(offset))
        ).isoformat()

    found = discover(args.pattern)
    if not found:
        if args.pattern:
            print(f"no project matches {args.pattern!r}")
        else:
            print("no projects found")
        return 1

    selected = [
        p
        for p in found
        if args.all or args.pattern or p.name not in SLOW
    ]
    skipped = [p.name for p in found if p not in selected]

    if not selected:
        # Only reachable when every project that matched needs a live
        # service, which means no pattern was given.
        print("nothing to run: every project needs a live service")
        print(f"  {', '.join(p.name for p in found)}")
        print("  run with --all to include them")
        return 1

    results: list[Result] = []
    for path in selected:
        result = run_project(path, args.verbose, clock)
        results.append(result)
        if args.verbose:
            print(result.output)
            print("-" * 60)

    if args.json:
        print(
            json.dumps(
                [
                    {
                        "name": r.name,
                        "status": r.status,
                        "passed": r.passed,
                        "failed": r.failed,
                        "skipped": r.skipped,
                        "errored": r.errored,
                        "seconds": round(r.seconds, 2),
                        "detail": r.detail,
                    }
                    for r in results
                ],
                indent=2,
            )
        )
        total = sum(r.total for r in results)
        rate = (sum(r.passed for r in results) / total * 100.0) if total else 100.0
        return 0 if all(r.status == "ok" for r in results) else 1

    code = report(results, args.verbose, clock)

    if skipped:
        print(f"  skipped {len(skipped)} project(s) that need a live service: "
              f"{', '.join(skipped)}")
        print("  run with --all to include them")
        print()

    return code


if __name__ == "__main__":
    raise SystemExit(main())
