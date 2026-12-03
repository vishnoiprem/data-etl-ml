#!/usr/bin/env python3
"""Prove that the tsd tests actually guard the defects they were written for.

Each check below reverts one defect -- puts the broken behaviour back
into the source, runs the test suite, and insists that the suite
FAILS. A check that passes means the defect is unguarded: either the
test does not exercise the rule, or it exercises it too weakly to see
the difference.

The build is not finished until every check here fails for the right
reason.

    python3 check_tsd_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
TESTS = ROOT / "tests"

#: Every file a revert may touch.
WORKING_FILES = [
    SRC / "tsd" / "model.py",
    SRC / "tsd" / "engine.py",
    SRC / "tsd" / "report.py",
]


class Revert:
    """One defect, put back, and the test that has to notice."""

    def __init__(self, name: str, path: Path, old: str, new: str, why: str) -> None:
        self.name = name
        self.path = path
        self.old = old
        self.new = new
        self.why = why


REVERTS: list[Revert] = [
    # ---------------------------------------------------------------- D1
    Revert(
        name="D1: a blocked line is listed under WHAT COSTS MONEY",
        path=SRC / "tsd" / "model.py",
        old="return tuple(i for i in self.changes if i.impact is Impact.COSTS_MONEY)",
        new="return tuple(i for i in self.changes if i.impact in _COSTED)",
        why="the costing list used to take every change that was not neutral",
    ),
    # ---------------------------------------------------------------- D2
    Revert(
        name="D2: the headline describes the net as a share of itself",
        path=SRC / "tsd" / "report.py",
        old=(
            '        f"  {money(book.total_cost_of_costing)} of the changes cost money and"\n'
            '        f" {money(book.total_saving)} of them save money, a net"\n'
            '        f" {money(abs(total))} {\'more to pay\' if total >= 0 else \'less to pay\'}"'
        ),
        new=(
            '        f"  {money(total)} of that costs money and"\n'
            '        f" {money(book.total_saving)} of it saves money"'
        ),
        why="the wording tied the two parts to the net instead of to the changes",
    ),
    # ---------------------------------------------------------------- D3
    Revert(
        name="D3: the duty totals cover different lines from the cost",
        path=SRC / "tsd" / "model.py",
        old=(
            "        return sum(i.old_duty for i in self.changes if i.impact not in _NOT_COSTED)"
        ),
        new="        return sum(i.old_duty for i in self.changes)",
        why="a blocked line's old duty was in the total but its money was not",
    ),
    # ---------------------------------------------------------------- D3b
    Revert(
        name="D3b: the new-duty total covers different lines from the cost",
        path=SRC / "tsd" / "model.py",
        old=(
            "        return sum(i.new_duty for i in self.changes if i.impact not in _NOT_COSTED)"
        ),
        new="        return sum(i.new_duty for i in self.changes)",
        why="a blocked line's new duty was in the total but its money was not",
    ),
    # ---------------------------------------------------------------- D4
    Revert(
        name="D4: the net figure is printed twice in the headline",
        path=SRC / "tsd" / "report.py",
        old=(
            '    lines.append(\n'
            '        f"  duty before the change {money(book.total_old_duty)},"\n'
            '        f" after it {money(book.total_new_duty)},"\n'
            '        f" which is {money(abs(book.net_duty))}"\n'
            '        f" {\'more\' if book.net_duty >= 0 else \'less\'}"\n'
            '    )'
        ),
        new="    pass",
        why="the duty line repeated the net that had just been printed",
    ),
    # ---------------------------------------------------------------- D5
    Revert(
        name="D5: the reason for a measure change does not mention the rate",
        path=SRC / "tsd" / "engine.py",
        old=(
            '            f" {new.additional_measure * 100:g}%, which a preference does"\n'
            '            f" not reduce"\n'
            '            + _rate_movement(old, new, rate_change)'
        ),
        new=(
            '            f" {new.additional_measure * 100:g}%, which a preference does"\n'
            '            f" not reduce"'
        ),
        why="a rate that came down alongside a measure was hidden",
    ),
    # ---------------------------------------------------------------- D6
    Revert(
        name="D6: the reason for a removed measure does not mention the rate",
        path=SRC / "tsd" / "engine.py",
        old=(
            '            f" {old.additional_measure * 100:g}%"\n'
            '            + _rate_movement(old, new, rate_change)'
        ),
        new='            f" {old.additional_measure * 100:g}%"',
        why="the same rate movement was hidden when the measure came off",
    ),
    # ---------------------------------------------------------------- D7
    Revert(
        name="D7: an unchanged line gets the full detail block",
        path=SRC / "tsd" / "report.py",
        old=(
            "    if change.kind is ChangeKind.UNCHANGED:\n"
            "        # Nothing happened, so there is nothing to say in detail. But\n"
            "        # the reader still wants to know the line is there and what\n"
            "        # is on it, because \"not in the list of changes\" and \"not in\n"
            "        # the schedule\" are different things.\n"
            "        trade = impact.trade\n"
            "        if trade is None or trade.value <= 0:\n"
            "            lines.append(f\"  {change.code}  {change.new_description}\")\n"
            "            lines.append(\"    has not changed, and nothing is imported under it\")\n"
            "        else:\n"
            "            lines.append(f\"  {change.code}  {change.new_description}\")\n"
            "            lines.append(\n"
            "                f\"    has not changed, and {money(trade.value)} of trade is on it\"\n"
            "            )\n"
            "        return lines"
        ),
        new="    pass",
        why="the unchanged lines buried the changes among the noise",
    ),
    # ---------------------------------------------------------------- D8
    Revert(
        name="D8: the tool finds the changes but does not say what to do",
        path=SRC / "tsd" / "report.py",
        old="    lines.extend(_action_lines(book))",
        new="    pass",
        why="a tool that finds a problem and stops there has done half a job",
    ),
    # ---------------------------------------------------------------- D9
    Revert(
        name="D9: the preferential rate applies to trade that does not qualify",
        path=SRC / "tsd" / "engine.py",
        old=(
            "    if trade.qualifies and line.preferential_rate is not None:\n"
            "        rate = line.preferential_rate\n"
            "    else:\n"
            "        rate = line.rate"
        ),
        new=(
            "    rate = line.preferential_rate"
            " if line.preferential_rate is not None else line.rate"
        ),
        why="a preference only applies to shipments that qualify for it",
    ),
    # --------------------------------------------------------------- D10
    Revert(
        name="D10: the additional measure is charged instead of added on top",
        path=SRC / "tsd" / "engine.py",
        old="    return trade.value * (rate + line.additional_measure)",
        new="    return trade.value * max(rate, line.additional_measure)",
        why="a measure is charged on top of the rate, not instead of it",
    ),
    # --------------------------------------------------------------- D11
    Revert(
        name="D11: a removed line is a saving rather than a block",
        path=SRC / "tsd" / "engine.py",
        old=(
            "    if change.kind is ChangeKind.REMOVED:\n"
            "        return LineImpact(\n"
            "            change=change,\n"
            "            trade=trade,\n"
            "            impact=Impact.BLOCKS,\n"
            "            money=0.0,"
        ),
        new=(
            "    if change.kind is ChangeKind.REMOVED:\n"
            "        return LineImpact(\n"
            "            change=change,\n"
            "            trade=trade,\n"
            "            impact=Impact.SAVES_MONEY,\n"
            "            money=-_duty_for(change.old_line, trade),"
        ),
        why="a removed line is a block, not a saving of the duty that was paid",
    ),
    # --------------------------------------------------------------- D12
    Revert(
        name="D12: a change to a line the business does not use is neutral",
        path=SRC / "tsd" / "engine.py",
        old=(
            "    if trade is None or trade.value <= 0:\n"
            "        return LineImpact(\n"
            "            change=change,\n"
            "            impact=Impact.NOTHING_DOES,"
        ),
        new=(
            "    if trade is None or trade.value <= 0:\n"
            "        return LineImpact(\n"
            "            change=change,\n"
            "            impact=Impact.NEUTRAL,"
        ),
        why="'does not touch this business' is not the same as 'moved but no money'",
    ),
    # --------------------------------------------------------------- D13
    Revert(
        name="D13: a restriction does not come before the rate",
        path=SRC / "tsd" / "engine.py",
        old=(
            "    if old.restricted and not new.restricted:\n"
            "        kind = ChangeKind.UNRESTRICTED\n"
            "    elif new.restricted and not old.restricted:\n"
            "        kind = ChangeKind.RESTRICTED\n"
            "    elif _measure_changed(old, new):"
        ),
        new=(
            "    if _measure_changed(old, new):"
        ),
        why="a restricted line is a block whatever the rate does",
    ),
    # --------------------------------------------------------------- D14
    Revert(
        name="D14: a measure change does not come before the rate",
        path=SRC / "tsd" / "engine.py",
        old=(
            "    elif _measure_changed(old, new):\n"
            "        if old.additional_measure == 0.0:\n"
            "            kind = ChangeKind.MEASURE_ADDED\n"
            "        elif new.additional_measure == 0.0:\n"
            "            kind = ChangeKind.MEASURE_REMOVED\n"
            "        else:\n"
            "            kind = ChangeKind.MEASURE_CHANGED\n"
            "    elif _rate_changed(old, new):\n"
            "        kind = ChangeKind.RATE_UP if rate_change > 0 else ChangeKind.RATE_DOWN"
        ),
        new=(
            "    elif _rate_changed(old, new):\n"
            "        kind = ChangeKind.RATE_UP if rate_change > 0 else ChangeKind.RATE_DOWN\n"
            "    elif _measure_changed(old, new):\n"
            "        if old.additional_measure == 0.0:\n"
            "            kind = ChangeKind.MEASURE_ADDED\n"
            "        elif new.additional_measure == 0.0:\n"
            "            kind = ChangeKind.MEASURE_REMOVED\n"
            "        else:\n"
            "            kind = ChangeKind.MEASURE_CHANGED"
        ),
        why="the measure is the bigger change and has to be the one that is said",
    ),
    # --------------------------------------------------------------- D15
    Revert(
        name="D15: a line that is new to the schedule is treated as a cost",
        path=SRC / "tsd" / "engine.py",
        old=(
            "    if change.kind is ChangeKind.ADDED:\n"
            "        # Nothing was imported under the line before, so there is no\n"
            "        # old duty to compare against. The change costs nothing; it\n"
            "        # only opens a door.\n"
            "        return LineImpact(\n"
            "            change=change,\n"
            "            trade=trade,\n"
            "            impact=Impact.NEUTRAL,"
        ),
        new=(
            "    if change.kind is ChangeKind.ADDED:\n"
            "        return LineImpact(\n"
            "            change=change,\n"
            "            trade=trade,\n"
            "            impact=Impact.COSTS_MONEY,"
        ),
        why="nothing was imported under the line before, so there is no old duty",
    ),
    # --------------------------------------------------------------- D16
    Revert(
        name="D16: the material threshold is applied to the wrong side of the money",
        path=SRC / "tsd" / "model.py",
        old=(
            "        return tuple("
            "i for i in self.changes if abs(i.money) >= self.policy.material_amount)"
        ),
        new=(
            "        return tuple("
            "i for i in self.changes if i.money >= self.policy.material_amount)"
        ),
        why="a saving of more than the threshold is worth telling someone about",
    ),
    # --------------------------------------------------------------- D17
    Revert(
        name="D17: the change reaches the trade under the lines that did not change",
        path=SRC / "tsd" / "model.py",
        old=(
            "        changed = {i.change.code for i in self.changes}\n"
            "        return sum(t.value for t in self.trade if t.code in changed)"
        ),
        new="        return sum(t.value for t in self.trade)",
        why="the share has to be the trade the change actually touches",
    ),
    # --------------------------------------------------------------- D18
    Revert(
        name="D18: the summary prints the number of lines changed without the trade",
        path=SRC / "tsd" / "report.py",
        old=(
            '    lines.append(\n'
            '        f"  the change reaches {money(book.trade_under_changed_lines)} of trade,"\n'
            '        f" which is {_rate(book.trade_under_changed_lines_share)} of the book"\n'
            '        f" -- the other {_rate(1.0 - book.trade_under_changed_lines_share)}"\n'
            '        f" is not touched at all"\n'
            '    )'
        ),
        new="    pass",
        why="the reader has to know how much of the book the change reaches",
    ),
]


def run_tests(root: Path) -> tuple[bool, str]:
    """Run the suite in a copy of the project. Returns (passed, output)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(root / "tests"), "-p", "no:cacheprovider",
         "--no-header", "-x", "-q"],
        capture_output=True,
        text=True,
        cwd=str(root),
    )
    return result.returncode == 0, result.stdout + result.stderr


def apply(revert: Revert, root: Path) -> bool:
    """Put the broken behaviour back. Returns whether it applied."""
    path = root / revert.path.relative_to(ROOT)
    if not path.exists():
        return False
    text = path.read_text()
    if text.count(revert.old) != 1:
        return False
    path.write_text(text.replace(revert.old, revert.new))
    return True


def main() -> int:
    """Revert each defect in turn and insist the suite notices."""
    failures: list[tuple[str, str]] = []
    unguarded: list[str] = []

    print("Checking that every defect is guarded by a test...")
    print()

    for revert in REVERTS:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tsd"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("__pycache__"))
            if not apply(revert, root):
                unguarded.append(f"{revert.name} -- the revert did not apply")
                print(f"  UNGUARDED  {revert.name}")
                print("              the revert did not apply to the source")
                continue
            passed, output = run_tests(root)
            if passed:
                unguarded.append(f"{revert.name} -- the suite still passed")
                print(f"  UNGUARDED  {revert.name}")
                print("              the suite still passed with the defect put back")
            else:
                last = [ln for ln in output.splitlines() if ln.strip()][-1]
                print(f"  guarded    {revert.name}")
                print(f"              {last}")

    print()
    if unguarded:
        print(f"{len(unguarded)} of {len(REVERTS)} defects are NOT guarded:")
        for item in unguarded:
            print(f"  - {item}")
        return 1

    print(f"All {len(REVERTS)} defects are guarded. Every test fails when its defect is put back.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
