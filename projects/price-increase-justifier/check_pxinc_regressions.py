"""Break each defect on purpose and check the tests notice.

A passing test suite does not prove the tool works. A test that
cannot fail on the broken code is not guarding anything. So every
defect found while building this is listed here, put back into the
source one at a time, and the suite is run: if the suite still
passes, the defect is not guarded and the guard has to be written
before the project is finished.

The cure for an unguarded defect is always to find out *why* -- the
fixture did not isolate the rule -- and fix the fixture. Never to
weaken the assertion.

Run it with: python3 check_pxinc_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "pxinc"


def block(*lines: str) -> str:
    """A block of source, written as separate lines.

    Writing the defect text as one long string makes the checker
    unreadable and the lines too long for the linter. So the text is
    written as it appears in the source, one line at a time.
    """
    return "\n".join(lines) + "\n"


#: The defects, each one a thing that was wrong at some point and a
#: thing the suite must now catch if it comes back.
DEFECTS = [
    (
        "the benchmark can lift the yardstick above the contract cap",
        "engine.py",
        block(
            "    if cap is not None and benchmark is not None:",
            "        if cap <= benchmark:",
            "            return Reference.CONTRACT, cap",
            "        return Reference.BENCHMARK, benchmark",
        ),
        block(
            "    if cap is not None and benchmark is not None:",
            "        if cap >= benchmark:",
            "            return Reference.CONTRACT, cap",
            "        return Reference.BENCHMARK, benchmark",
        ),
    ),
    (
        "a line with no yardstick is given an excess of zero instead of none",
        "engine.py",
        block(
            "    if reference_pct is None:",
            "        excess = None",
            "    else:",
            "        excess = excess_over(line, reference_pct)",
        ),
        block(
            "    if reference_pct is None:",
            "        excess = 0.0",
            "    else:",
            "        excess = excess_over(line, reference_pct)",
        ),
    ),
    (
        "an excess can be negative",
        "engine.py",
        "    return max(0.0, line.current_price"
        " * (line.requested_increase_pct - reference_pct) / 100.0)",
        "    return line.current_price * (line.requested_increase_pct - reference_pct) / 100.0",
    ),
    (
        "the contract gap is not worked out when the market is the yardstick",
        "engine.py",
        block(
            "    contract_excess = (",
            "        excess_over(line, line.contract_cap_pct)"
            " if line.contract_cap_pct is not None else None",
            "    )",
        ),
        block(
            "    contract_excess = (",
            "        excess_over(line, line.contract_cap_pct)",
            "        if line.contract_cap_pct is not None and reference is Reference.CONTRACT",
            "        else None",
            "    )",
        ),
    ),
    (
        "the deadline is before the day the notice arrived",
        "engine.py",
        block(
            "    if deadline < notice.received_date:",
            "        deadline = notice.received_date",
            "    return deadline",
        ),
        "    return deadline\n",
    ),
    (
        "the deadline is the effective date, not the date for deciding",
        "engine.py",
        "    deadline = notice.effective_date - timedelta(days=policy.decision_lead_days)",
        "    deadline = notice.effective_date",
    ),
    (
        "the lines are ranked by the percentage rather than by the money",
        "engine.py",
        "            key=lambda v: (-v.money_at_stake, -v.increase_amount, v.line.line_name),",
        "            key=lambda v: (-v.line.requested_increase_pct, v.line.line_name),",
    ),
    (
        "the overspend is measured before the increase is applied",
        "model.py",
        block(
            "        if self.budgeted_spend is None:",
            "            return None",
            "        return self.requested_total - self.budgeted_spend",
        ),
        block(
            "        if self.budgeted_spend is None:",
            "            return None",
            "        return self.current_total - self.budgeted_spend",
        ),
    ),
    (
        "the overspend is counted once per line instead of once per basket",
        "engine.py",
        block(
            "        overspend_vs_budget=notice.overspend_vs_budget,",
        ),
        block(
            "        overspend_vs_budget=(",
            "            sum(",
            "                line.current_price * (1.0 + line.requested_increase_pct / 100.0)",
            "                - notice.budgeted_spend",
            "                for line in notice.lines",
            "            )",
            "            if notice.budgeted_spend is not None",
            "            else None",
            "        ),",
        ),
    ),
    (
        "a notice whose date has passed is judged on the price",
        "engine.py",
        block(
            "    if deadline < as_of:",
            "        return (",
            "            Outcome.TOO_LATE,",
            '            "the date for deciding has passed, so this can no longer be prevented",',
            "        )",
        ),
        "    pass\n",
    ),
    (
        "a short notice is not challenged",
        "engine.py",
        block(
            "    if short_notice:",
            "        if contract_gap > 0:",
            "            return (",
            "                Outcome.CHALLENGE,",
            '                "the ask is above what the contract says, and the notice was "',
            '                "shorter than the contract requires",',
            "            )",
        ),
        "    if False:\n        pass\n",
    ),
    (
        "a gap too small to be worth the effort is still pushed",
        "engine.py",
        block(
            "    if total_excess < policy.material_amount:",
            "        return (",
            "            Outcome.ACCEPT,",
            '            f"the ask is above what {yardstick} says, but only by "',
            '            f"{total_excess:.2f}, which is not worth the effort of arguing about",',
            "        )",
        ),
        "    if False:\n        pass\n",
    ),
    (
        "the reason names the contract when the market decided it",
        "engine.py",
        block(
            "    if contract_stake >= benchmark_stake:",
            '        yardstick = "the contract"',
            "    else:",
            '        yardstick = "the market"',
        ),
        block(
            '    yardstick = "the contract"',
        ),
    ),
    (
        "a notice with no yardstick is accepted rather than unclear",
        "engine.py",
        block(
            "    if not capped and not benchmarked:",
            "        return (",
            "            Outcome.NO_REFERENCE,",
            '            "nothing was said about what this is worth, so there is no way to say "',
            '            "whether the increase is fair",',
            "        )",
        ),
        "    pass\n",
    ),
    (
        "the enforceable gap is not totalled",
        "engine.py",
        block(
            "    enforceable = (",
            "        sum(v.excess_over_contract for v in ranked"
            " if v.excess_over_contract is not None)",
            "        if any(v.excess_over_contract is not None for v in ranked)",
            "        else None",
            "    )",
        ),
        "    enforceable = None\n",
    ),
    (
        "the report does not show the money in dispute",
        "report.py",
        block(
            "    elif verdict.disputed_excess > 0:",
            "        lines.append(",
            '            f"    in dispute                    {money(verdict.disputed_excess)}"',
            "        )",
        ),
        "    pass\n",
    ),
    (
        "the report does not show the contract gap on the line",
        "report.py",
        block(
            "    if (",
            "        verdict.excess_over_contract is not None",
            "        and verdict.excess_over_contract > 0",
            "        and verdict.reference is not Reference.CONTRACT",
            "    ):",
            "        lines.append(",
            '            f"        above the contract by {money(verdict.excess_over_contract)}"',
            "        )",
        ),
        "    pass\n",
    ),
    (
        "the report does not show the deadline",
        "report.py",
        block(
            "        lines.append(",
            '            f"    decide by {verdict.decision_deadline.isoformat()}"',
            '            f"   ({days} days from the notice)"',
            "        )",
        ),
        "        lines.append('    decide by the effective date')\n",
    ),
    (
        "the report does not say the deadline has passed",
        "report.py",
        '        lines.append("    the date for deciding has passed")',
        '        lines.append("    when you get to it")',
    ),
    (
        "the report does not show the short notice",
        "report.py",
        block(
            "    if verdict.notice_was_short:",
            "        lines.append(",
            '            f"    the notice was {notice.notice_days} days;"',
            '            f" the contract asks for {policy.contract_min_notice_days}"',
            "        )",
        ),
        "    pass\n",
    ),
    (
        "the report does not show the overspend",
        "report.py",
        block(
            "    if verdict.overspend_vs_budget is not None:",
            "        if verdict.overspend_vs_budget > 0:",
            "            lines.append(",
            '                f"    over the budget          {money(verdict.overspend_vs_budget)}"',
            "            )",
        ),
        "    if False:\n        pass\n",
    ),
    (
        "the report does not say how many of each verdict there are",
        "report.py",
        block(
            "    summary = \", \".join(",
            "        f\"{counts[outcome]} {outcome.value}\"",
            "        for outcome in Outcome",
            "        if counts[outcome]",
            "    )",
            "    lines.append(f\"  {summary}\")",
        ),
        "    pass\n",
    ),
]


def run_tests(root: Path) -> bool:
    """Run the suite in the copy at `root`. True if it passed."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-x", "-q"],
        cwd=root,
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )
    return result.returncode == 0


def apply_defect(source: str, old: str, new: str) -> str:
    """The source with the defect put back in."""
    if old not in source:
        raise AssertionError(f"the defect text is not in the source:\n{old!r}")
    return source.replace(old, new, 1)


def main() -> int:
    """Break each defect and check the suite notices."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "project"
        shutil.copytree(
            ROOT,
            work,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache"),
        )

        if not run_tests(work):
            print("FAIL: the suite does not pass on the clean source.")
            return 1
        print("The suite passes on the clean source.")

        failures: list[str] = []
        for name, filename, old, new in DEFECTS:
            target = work / "src" / "pxinc" / filename
            original = target.read_text()
            target.write_text(apply_defect(original, old, new))
            passed = run_tests(work)
            target.write_text(original)
            if passed:
                failures.append(name)
                print(f"  NOT GUARDED  {name}")
            else:
                print(f"  guarded      {name}")

        print()
        if failures:
            print(f"FAIL: {len(failures)} of {len(DEFECTS)} defects are not guarded:")
            for name in failures:
                print(f"  - {name}")
            print()
            print("The cure is to find out why the fixture did not isolate the")
            print("rule, and fix the fixture. Never to weaken the assertion.")
            return 1
        print(f"All {len(DEFECTS)} defects are guarded by a test.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
