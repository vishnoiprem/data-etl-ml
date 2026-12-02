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

Run it with: python3 check_cxexit_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "cxexit"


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
        "the remaining months are counted from the start of the term, not from today",
        "engine.py",
        block(
            "    if contract.end_date <= as_of:",
            "        return 0.0",
            "    return (contract.end_date - as_of).days / DAYS_PER_MONTH",
        ),
        block(
            "    if contract.end_date <= as_of:",
            "        return 0.0",
            "    return (contract.end_date - contract.start_date).days / DAYS_PER_MONTH",
        ),
    ),
    (
        "the remaining months are the whole term whatever has been paid for",
        "engine.py",
        block(
            "    if contract.end_date <= as_of:",
            "        return 0.0",
            "    return (contract.end_date - as_of).days / DAYS_PER_MONTH",
        ),
        block(
            "    if contract.end_date <= as_of:",
            "        return 0.0",
            "    total = contract.months_used + (",
            "        (contract.end_date - contract.start_date).days / DAYS_PER_MONTH",
            "    )",
            "    return max(0.0, total - contract.months_used)",
        ),
    ),
    (
        "the old supplier is paid past the end of its term",
        "engine.py",
        block(
            "    if expires_in is not None and expires_in < notice_days:",
            "        # The contract ends before the notice runs out, so the old",
            "        # supplier is not paid beyond its term. The exit date stays",
            "        # the notice date: that is when the business's notice takes",
            "        # effect, and the penalty is still payable because the",
            "        # business terminated rather than let the contract finish.",
            "        days_paid_for = float(expires_in)",
        ),
        "    pass\n",
    ),
    (
        "a contract that cannot be terminated is given ways out anyway",
        "engine.py",
        block(
            "    if earliest is None:",
            "        options = options_for(contract, alternative, policy, as_of)",
            "    else:",
            "        # A contract that cannot be terminated has no ways out. Building",
            "        # them anyway would put a leaving cost on a contract the",
            "        # business cannot leave, and the report would have to hide them.",
            "        options = ()",
        ),
        block(
            "    options = options_for(contract, alternative, policy, as_of)",
        ),
    ),
    (
        "letting the contract run out is offered as a way of leaving",
        "engine.py",
        block(
            "    return tuple(sorted(options, key=lambda o: (o.total_cost, o.notice_days)))",
        ),
        block(
            "    expires_in = days_to_expiry(contract, as_of)",
            "    if expires_in is not None:",
            "        options.append(",
            "            _option(",
            "                contract,",
            "                alternative,",
            "                policy,",
            "                \"letting the contract run out\",",
            "                expires_in,",
            "                as_of,",
            "            )",
            "        )",
            "",
            "    return tuple(sorted(options, key=lambda o: (o.total_cost, o.notice_days)))",
        ),
    ),
    (
        "work that stops is treated as a replacement whose cost is unknown",
        "model.py",
        block(
            "        if self.replacement is Replacement.STOP:",
            "            return True",
            "        return self.monthly_cost is not None",
        ),
        "        return self.monthly_cost is not None\n",
    ),
    (
        "the saving counts contracts the tool did not say to leave",
        "model.py",
        block(
            "        return sum(",
            "            -v.best_difference",
            "            for v in self.verdicts",
            "            if v.outcome is Outcome.LEAVE and v.best_difference is not None",
            "        )",
        ),
        block(
            "        return sum(",
            "            -v.best_difference",
            "            for v in self.verdicts",
            "            if v.best_difference is not None",
            "        )",
        ),
    ),
    (
        "the replacement is paid for before the old contract has finished",
        "engine.py",
        block(
            "    overlap_days = days_paid_for - lead",
            "    served_notice = notice_days",
        ),
        block(
            "    overlap_days = days_paid_for",
            "    served_notice = notice_days",
        ),
    ),
    (
        "the replacement cost is taken from the raw figure rather than the effective one",
        "engine.py",
        block(
            "    replacement_monthly = alternative.effective_monthly_cost",
        ),
        block(
            "    replacement_monthly = (",
            "        alternative.monthly_cost if alternative.monthly_cost is not None else 0.0",
            "    )",
        ),
    ),
    (
        "the report shows ways out for a contract that cannot be terminated",
        "report.py",
        block(
            "    if verdict.outcome is Outcome.CANNOT_LEAVE:",
            "        # A contract that cannot be terminated has no ways out. Showing",
            "        # them anyway invites somebody to serve notice on a contract that",
            "        # cannot be terminated.",
            "        lines.append(\"    this contract cannot be terminated, so there are none\")",
            "        lines.append(",
            "            f\"    it ends on {contract.end_date.isoformat()}\"",
            "            if contract.end_date is not None",
            "            else \"    it has no end date\"",
            "        )",
            "    elif not verdict.options:",
        ),
        "    if not verdict.options:\n",
    ),
    (
        "the report quotes a leaving cost it cannot compare",
        "report.py",
        block(
            "        if verdict.outcome is Outcome.CANNOT_LEAVE:",
            "            lines.append(",
            "                f\"      staying costs {money(verdict.stay_cost)}, no way out\"",
            "            )",
            "        elif verdict.outcome is Outcome.NOT_ENOUGH_TO_SAY:",
            "            lines.append(",
            "                f\"      staying costs {money(verdict.stay_cost)}, cannot compare\"",
            "            )",
            "        else:",
            "            lines.append(",
            "                f\"      staying costs {money(verdict.stay_cost)},\"",
            "                f\" leaving costs {money(verdict.options[0].total_cost)}\"",
            "            )",
        ),
        block(
            "        if verdict.options:",
            "            lines.append(",
            "                f\"      staying costs {money(verdict.stay_cost)},\"",
            "                f\" leaving costs {money(verdict.options[0].total_cost)}\"",
            "            )",
            "        else:",
            "            lines.append(",
            "                f\"      staying costs {money(verdict.stay_cost)}, no way out\"",
            "            )",
        ),
    ),
    (
        "the report does not say the contract ends on its own",
        "report.py",
        block(
            "    if verdict.can_wait_it_out:",
            "        lines.append(",
            "            f\"    or do nothing and wait    {verdict.days_until_expiry} days\"",
            "            f\"   (it ends on its own)\"",
            "        )",
        ),
        "    pass\n",
    ),
    (
        "the report does not say why the business might want out",
        "report.py",
        block(
            "    if alternative.reason:",
            "        lines.append(\"  WHY SOMEONE MIGHT WANT OUT\")",
            "        lines.append(f\"    {alternative.reason}\")",
            "        lines.append(\"\")",
        ),
        "    pass\n",
    ),
    (
        "a difference of nothing is described as a difference of zero",
        "engine.py",
        block(
            "    if difference == 0:",
            "        return (",
            "            Outcome.STAY,",
            "            \"leaving and staying cost exactly the same\",",
            "        )",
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
            target = work / "src" / "cxexit" / filename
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
