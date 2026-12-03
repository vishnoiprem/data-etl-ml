#!/usr/bin/env python3
"""Prove that the qta tests actually guard the defects they were written for.

Each check below reverts one defect -- puts the broken behaviour back
into the source, runs the test suite, and insists that the suite
FAILS. A check that passes means the defect is unguarded: either the
test does not exercise the rule, or it exercises it too weakly to see
the difference.

The build is not finished until every check here fails for the right
reason.

    python3 check_qta_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"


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
        name="D1: the shortfall is summed across quotas in different measures",
        path=SRC / "qta" / "model.py",
        old=(
            "        totals: dict[Measure, float] = {}\n"
            "        for verdict in self.verdicts:\n"
            "            if verdict.shortfall:\n"
            "                totals[verdict.measure] = (\n"
            "                    totals.get(verdict.measure, 0.0) + verdict.shortfall\n"
            "                )\n"
            "        return totals"
        ),
        new=(
            "        return {\n"
            "            Measure.UNITS: sum(v.shortfall for v in self.verdicts)\n"
            "        }"
        ),
        why="tonnes and dollars do not add up to a quantity",
    ),
    # ---------------------------------------------------------------- D2
    Revert(
        name="D2: a tariff-rate quota is filed as stopping trade",
        path=SRC / "qta" / "model.py",
        old=(
            "        if not blocks_trade(self.quota.kind):\n"
            "            return False\n"
            "        return self.status in (\n"
            "            Status.BREACHED,\n"
            "            Status.EXHAUSTED,\n"
            "            Status.TIGHT,\n"
            "        )"
        ),
        new=(
            "        return self.status in (\n"
            "            Status.BREACHED,\n"
            "            Status.EXHAUSTED,\n"
            "            Status.TIGHT,\n"
            "        )"
        ),
        why="goods over a tariff-rate quota are charged at the ordinary rate",
    ),
    # ---------------------------------------------------------------- D3
    Revert(
        name="D3: the headroom is the quota limit less what everybody used",
        path=SRC / "qta" / "model.py",
        old="        return self.quota.remaining_for_all - self.consumed",
        new="        return self.quota.remaining_for_all",
        why="the business's own use is not available to it again",
    ),
    # ---------------------------------------------------------------- D4
    Revert(
        name="D4: the burn rate is measured against the days in the period",
        path=SRC / "qta" / "model.py",
        old="        return self.consumed / days",
        new="        return self.consumed / self.quota.days_in_period",
        why="a business that used a year's quota in a month is not on a year's pace",
    ),
    # ---------------------------------------------------------------- D5
    Revert(
        name="D5: a quota that runs out before the notice period is not tight",
        path=SRC / "qta" / "engine.py",
        old=(
            "    if line.daily_burn > 0:\n"
            "        days_of_headroom = line.available_to_business / line.daily_burn\n"
            "        if days_of_headroom <= policy.notice_days:\n"
            "            # The quota runs out inside the notice period.\n"
            "            return Status.TIGHT"
        ),
        new="    pass",
        why="the forecast fitting does not mean the quota will last",
    ),
    # ---------------------------------------------------------------- D6
    Revert(
        name="D6: the tight threshold is compared against a share of a share",
        path=SRC / "qta" / "engine.py",
        old=(
            "        share_left = line.available_to_business / expected\n"
            "        if share_left <= policy.tight_threshold:"
        ),
        new=(
            "        share_left = line.available_to_business / quota.remaining_for_all\n"
            "        if share_left <= 1.0 - policy.tight_threshold:"
        ),
        why="TIGHT has to be reachable, or it is a status nothing ever carries",
    ),
    # ---------------------------------------------------------------- D7
    Revert(
        name="D7: a tariff-rate quota that is used up is critical",
        path=SRC / "qta" / "engine.py",
        old=(
            "        return Severity.CRITICAL if blocking else Severity.HIGH\n"
            "\n"
            "    if status is Status.BREACHED:"
        ),
        new=(
            "        return Severity.CRITICAL\n"
            "\n"
            "    if status is Status.BREACHED:"
        ),
        why="nothing is stopped, so it cannot be the worst thing in the book",
    ),
    # ---------------------------------------------------------------- D8
    Revert(
        name="D8: the reason for a tight quota does not say what does not fit",
        path=SRC / "qta" / "engine.py",
        old=(
            "        return (\n"
            "            f\"only {_describe_quantity(line, line.available_to_business)} is\"\n"
            "            f\" left for this business and the forecast is\"\n"
            "            f\" {_describe_quantity(line, expected)}, so\"\n"
            "            f\" {_describe_quantity(line, shortfall)} of it cannot be imported\"\n"
            "        )"
        ),
        new=(
            "        return (\n"
            "            f\"only {_describe_quantity(line, line.available_to_business)} is\"\n"
            "            f\" left for this business, and the forecast is\"\n"
            "            f\" {_describe_quantity(line, expected)}\"\n"
            "        )"
        ),
        why="the reader is not going to do the subtraction",
    ),
    # ---------------------------------------------------------------- D9
    Revert(
        name="D9: a forecast in units is compared against a headroom in value",
        path=SRC / "qta" / "engine.py",
        old=(
            "    if line.quota.measure.value == \"value\":\n"
            "        return line.forecast.value if line.forecast else 0.0\n"
            "    return line.forecast.quantity if line.forecast else 0.0"
        ),
        new="    return line.forecast.quantity if line.forecast else 0.0",
        why="a quota measured in value is compared in value",
    ),
    # --------------------------------------------------------------- D10
    Revert(
        name="D10: a quota whose period has ended can still be drawn on",
        path=SRC / "qta" / "engine.py",
        old=(
            "    if line.days_left <= 0:\n"
            "        # The period is over. Nothing can be drawn on it, whatever\n"
            "        # the forecast says.\n"
            "        return Status.EXHAUSTED"
        ),
        new="    pass",
        why="a quota that has run out cannot be drawn on whatever the forecast says",
    ),
    # --------------------------------------------------------------- D11
    Revert(
        name="D11: a quota that has been breached is not critical",
        path=SRC / "qta" / "engine.py",
        old=(
            "    if status is Status.BREACHED:\n"
            "        # The business has already gone over. Whatever it imported\n"
            "        # over the cap either cannot be released or has to be paid\n"
            "        # for at the ordinary rate.\n"
            "        return Severity.CRITICAL if blocking else Severity.HIGH"
        ),
        new=(
            "    if status is Status.BREACHED:\n"
            "        return Severity.HIGH"
        ),
        why="the business is already over the cap and cannot release the goods",
    ),
    # --------------------------------------------------------------- D12
    Revert(
        name="D12: the reason for a used-up tariff-rate quota says nothing is left",
        path=SRC / "qta" / "engine.py",
        old=(
            "        if not blocks_trade(quota.kind):\n"
            "            # A tariff-rate quota that is used up does not stop the\n"
            "            # goods. Saying \"there is nothing left\" would be wrong,\n"
            "            # because the goods are still importable.\n"
            "            return (\n"
            "                f\"the preferential rate is no longer available:\""
        ),
        new=(
            "        if False:\n"
            "            return (\n"
            "                f\"the preferential rate is no longer available:\""
        ),
        why="the goods are still importable at the ordinary rate",
    ),
    # --------------------------------------------------------------- D13
    Revert(
        name="D13: the negative headroom is clamped away",
        path=SRC / "qta" / "model.py",
        old="        return self.quota.remaining_for_all - self.consumed",
        new="        return max(0.0, self.quota.remaining_for_all - self.consumed)",
        why="a negative headroom is a fact: the business is over the cap",
    ),
    # --------------------------------------------------------------- D14
    Revert(
        name="D14: the headroom is not kept apart by measure",
        path=SRC / "qta" / "model.py",
        old=(
            "        totals: dict[Measure, float] = {}\n"
            "        for verdict in self.verdicts:\n"
            "            totals[verdict.measure] = (\n"
            "                totals.get(verdict.measure, 0.0) + verdict.headroom\n"
            "            )\n"
            "        return totals"
        ),
        new=(
            "        return {Measure.UNITS: sum(v.headroom for v in self.verdicts)}"
        ),
        why="tonnes and dollars do not add up to a quantity",
    ),
    # --------------------------------------------------------------- D15
    Revert(
        name="D15: the report runs the blocked and the costing quotas together",
        path=SRC / "qta" / "report.py",
        old=(
            "    blocking = book.blocking\n"
            "    if not blocking:\n"
            "        lines.append(\"  none\")\n"
            "    else:\n"
            "        for verdict in blocking:\n"
            "            lines.append(f\"  {verdict.quota.quota_id} - {verdict.reason_text}\")"
        ),
        new=(
            "    blocking = book.blocked\n"
            "    if not blocking:\n"
            "        lines.append(\"  none\")\n"
            "    else:\n"
            "        for verdict in blocking:\n"
            "            lines.append(f\"  {verdict.quota.quota_id} - {verdict.reason_text}\")"
        ),
        why="a tariff-rate quota that is used up costs money, it does not stop trade",
    ),
    # --------------------------------------------------------------- D16
    Revert(
        name="D16: the forecast is not marked as an expectation",
        path=SRC / "qta" / "report.py",
        old=(
            "            f\"  (expected, not yet used)\""
        ),
        new="            f\"\"",
        why="a forecast is not a fact and must not be introduced as one",
    ),
    # --------------------------------------------------------------- D17
    Revert(
        name="D17: the three numbers are not shown apart",
        path=SRC / "qta" / "report.py",
        old=(
            "    lines.append(\n"
            "        f\"    {'other importers have used':<26}\"\n"
            "        f\" {_quantity(quota.used_by_all):>16} {quota.measure.value}\"\n"
            "    )"
        ),
        new=(
            "    lines.append(\n"
            "        f\"    {'used so far':<26}\"\n"
            "        f\" {_quantity(quota.used_by_all):>16} {quota.measure.value}\"\n"
            "    )"
        ),
        why="the limit, everybody's use and the business's own use are three numbers",
    ),
    # --------------------------------------------------------------- D18
    Revert(
        name="D18: the notice period is not consulted",
        path=SRC / "qta" / "engine.py",
        old=(
            "    if line.days_left <= policy.notice_days:\n"
            "        # The period is nearly over and there is still quota left, but\n"
            "        # the business needs longer than that to find another source.\n"
            "        return Status.WATCH"
        ),
        new="    pass",
        why="a business that cannot react in time has to be told early",
    ),
    # --------------------------------------------------------------- D19
    Revert(
        name="D19: the quota that is left for everybody is never negative",
        path=SRC / "qta" / "model.py",
        old="        return max(0.0, self.limit - self.used_by_all)",
        new="        return self.limit - self.used_by_all",
        why="a negative number of units left would be a lie the tool works around",
    ),
    # --------------------------------------------------------------- D20
    Revert(
        name="D20: the action for a used-up quota says to find another source",
        path=SRC / "qta" / "engine.py",
        old=(
            "    if status is Status.EXHAUSTED:\n"
            "        if quota.kind is QuotaKind.ABSOLUTE:\n"
            "            return (\n"
            "                \"the quota is closed -- find another source, another tariff\"\n"
            "                \" line, or another origin, because these goods cannot be\"\n"
            "                \" imported until the period resets\"\n"
            "            )\n"
            "        return (\n"
            "            \"the preferential rate is no longer available -- the goods can\"\n"
            "            \" still come in, but at the ordinary rate\"\n"
            "        )"
        ),
        new=(
            "    if status is Status.EXHAUSTED:\n"
            "        return (\n"
            "            \"the quota is closed -- find another source, another tariff\"\n"
            "            \" line, or another origin, because these goods cannot be\"\n"
            "            \" imported until the period resets\"\n"
            "        )"
        ),
        why="a tariff-rate quota that is used up does not need another source",
    ),
    # --------------------------------------------------------------- D21
    Revert(
        name="D21: the action for a tight quota does not say where the shortfall goes",
        path=SRC / "qta" / "engine.py",
        old=(
            "        if shortfall > 0:\n"
            "            if quota.kind is QuotaKind.ABSOLUTE:\n"
            "                return (\n"
            "                    f\"book the space now, and find another source for the\"\n"
            "                    f\" {_describe_quantity(line, shortfall)} that does not fit\"\n"
            "                    f\" -- only\"\n"
            "                    f\" {line.available_to_business:,.2f} {quota.measure.value}\"\n"
            "                    f\" is left for this business\"\n"
            "                )\n"
            "            return (\n"
            "                f\"book the space now, and expect the\"\n"
            "                f\" {_describe_quantity(line, shortfall)} that does not fit to\"\n"
            "                f\" be charged at the ordinary rate\"\n"
            "            )"
        ),
        new=(
            "        if False:\n"
            "            pass"
        ),
        why=(
            "a plan that only says 'book the space' cannot work when part of"
            " the trade does not fit"
        ),
    ),
    # --------------------------------------------------------------- D22
    Revert(
        name="D22: the problems are ordered by status rather than by severity",
        path=SRC / "qta" / "engine.py",
        old=(
            "    severity_order = {\n"
            "        Severity.CRITICAL: 0,\n"
            "        Severity.HIGH: 1,\n"
            "        Severity.MEDIUM: 2,\n"
            "        Severity.LOW: 3,\n"
            "        Severity.NONE: 4,\n"
            "    }\n"
            "    verdicts.sort(\n"
            "        key=lambda v: (\n"
            "            severity_order[v.severity],\n"
            "            -abs(v.shortfall),\n"
            "            v.quota.quota_id,\n"
            "        )\n"
            "    )"
        ),
        new=(
            "    status_order = {\n"
            "        Status.BREACHED: 0,\n"
            "        Status.EXHAUSTED: 1,\n"
            "        Status.TIGHT: 2,\n"
            "        Status.WATCH: 3,\n"
            "        Status.CLEAR: 4,\n"
            "        Status.UNKNOWN: 5,\n"
            "    }\n"
            "    verdicts.sort(\n"
            "        key=lambda v: (status_order[v.status], -abs(v.shortfall), v.quota.quota_id)\n"
            "    )"
        ),
        why="the reader works down the list, and the worst thing must be at the top of it",
    ),
    # --------------------------------------------------------------- D23
    Revert(
        name="D23: the report calls the other importers everybody",
        path=SRC / "qta" / "report.py",
        old=(
            "    lines.append(\n"
            "        f\"    {'other importers have used':<26}\"\n"
            "        f\" {_quantity(quota.used_by_all):>16} {quota.measure.value}\"\n"
            "    )"
        ),
        new=(
            "    lines.append(\n"
            "        f\"    {'everybody has used':<26}\"\n"
            "        f\" {_quantity(quota.used_by_all):>16} {quota.measure.value}\"\n"
            "    )"
        ),
        why=(
            "the other importers are not everybody, and this business's own"
            " use is not in the number"
        ),
    ),
    # --------------------------------------------------------------- D24
    Revert(
        name="D24: the reason for a used-up quota blames everybody",
        path=SRC / "qta" / "engine.py",
        old=(
            "                f\"the quota of {_describe_quantity(line, quota.limit)} has been\"\n"
            "                f\" used up: the other importers have drawn\"\n"
            "                f\" {_describe_quantity(line, quota.used_by_all)} and this\"\n"
            "                f\" business {_describe_quantity(line, line.consumed)}, so there\"\n"
            "                f\" is nothing left to draw on\""
        ),
        new=(
            "                f\"the quota of {_describe_quantity(line, quota.limit)} has been\"\n"
            "                f\" used up by everyone, so there is nothing left to draw on\""
        ),
        why="the number is only the other importers, and this business drew its own share on top",
    ),
    # --------------------------------------------------------------- D25
    Revert(
        name="D25: the reason for a used-up tariff-rate quota says the business took it all",
        path=SRC / "qta" / "engine.py",
        old=(
            "                f\"the preferential rate is no longer available:\"\n"
            "                f\" {_describe_quantity(line, quota.remaining_for_all)} was\"\n"
            "                f\" left after the other importers had drawn\"\n"
            "                f\" {_describe_quantity(line, quota.used_by_all)}, and this\"\n"
            "                f\" business has drawn {_describe_quantity(line, line.consumed)},\"\n"
            "                f\" so anything over the cap is charged at the ordinary rate\""
        ),
        new=(
            "                f\"the preferential rate is no longer available:\"\n"
            "                f\" {_describe_quantity(line, quota.remaining_for_all)} was\"\n"
            "                f\" left and the business has taken it, so anything over\"\n"
            "                f\" the cap is charged at the ordinary rate\""
        ),
        why="the business took more than was left, and saying it took it all hides the excess",
    ),
    # --------------------------------------------------------------- D26
    Revert(
        name="D26: the over-subscribed quota is not shown",
        path=SRC / "qta" / "report.py",
        old=(
            "    if verdict.oversubscribed:\n"
            "        # The quota as a whole is over-drawn. Saying so is what keeps\n"
            "        # the reader from adding the two draws up and wondering where\n"
            "        # the excess went.\n"
            "        lines.append(\n"
            "            f\"    {'the quota is over by':<26}\"\n"
            "            f\" {_quantity(verdict.oversubscribed):>16} {quota.measure.value}\"\n"
            "            f\"  (the other importers and this business together)\"\n"
            "        )"
        ),
        new="    pass",
        why="the reader has to be able to see where the excess went",
    ),
    # --------------------------------------------------------------- D27
    Revert(
        name="D27: a business over the cap is shown a negative headroom instead of the overage",
        path=SRC / "qta" / "report.py",
        old=(
            "    if verdict.overdrawn:\n"
            "        # The business has gone over the cap on its own. That is its\n"
            "        # own deficit and it has to be shown as such, and there is\n"
            "        # nothing left for it besides.\n"
            "        lines.append(\n"
            "            f\"    {'over the cap by':<26}\"\n"
            "            f\" {_quantity(verdict.overdrawn):>16} {quota.measure.value}\"\n"
            "        )\n"
            "    elif verdict.headroom > 0:"
        ),
        new=(
            "    if verdict.headroom > 0:"
        ),
        why="a business that has gone over the cap has to be told how far over",
    ),
    # --------------------------------------------------------------- D28
    Revert(
        name="D28: a quota used up by the others is shown as the business's negative headroom",
        path=SRC / "qta" / "report.py",
        old=(
            "    else:\n"
            "        # The quota has gone, but not because this business went over\n"
            "        # it. Saying \"left for this business: -610\" would blame the\n"
            "        # business for the other importers' use of the quota.\n"
            "        lines.append(\n"
            "            f\"    {'left for this business':<26}\"\n"
            "            f\" {'the quota has gone':>16}\"\n"
            "        )"
        ),
        new=(
            "    else:\n"
            "        lines.append(\n"
            "            f\"    {'left for this business':<26}\"\n"
            "            f\" {_quantity(verdict.headroom):>16} {quota.measure.value}\"\n"
            "        )"
        ),
        why="a negative headroom blames the business for the other importers' use of the quota",
    ),
    # --------------------------------------------------------------- D29
    Revert(
        name="D29: the quota is not over by both draws together",
        path=SRC / "qta" / "model.py",
        old=(
            "        return max(0.0, self.quota.used_by_all + self.consumed - self.quota.limit)"
        ),
        new="        return 0.0",
        why="the two draws are against one limit, and the reader has to be able to add them up",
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
            root = Path(tmp) / "qta"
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
