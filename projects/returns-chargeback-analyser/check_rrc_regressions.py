#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that
the suite fails. A defect that the suite still passes is not guarded
by anything, and the guard has to be written before the project is
finished.

The rule that keeps this honest: a revert that changes no behaviour
passes the suite, and a test that asserts a figure appears *somewhere*
passes whatever the total says. Both are failures here, not passes.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# (label, file relative to the project root, old text, new text)
REVERTS: list[tuple[str, str, str, str]] = [
    (
        # A carrier's failure must not be offered as a fix. The rule
        # that decides this lives in one place -- `can_be_fixed` -- and
        # the selector asks the cost rather than repeating it, so this
        # revert opens the one gate that matters.
        "a carrier's failure is offered as a fix",
        "src/rrc/engine.py",
        "            or (\n"
        "                responsibility is Responsibility.CARD_SCHEME\n"
        "                and policy.fights_chargebacks\n"
        "            )\n"
        "        )\n"
        "    )",
        "            or (\n"
        "                responsibility is Responsibility.CARD_SCHEME\n"
        "                and policy.fights_chargebacks\n"
        "            )\n"
        "            or responsibility is Responsibility.CARRIER\n"
        "        )\n"
        "    )",
    ),
    (
        "a carrier's failure is priced as if it could be fixed",
        "src/rrc/engine.py",
        "    if can_be_fixed:\n"
        "        # The fix is a one-off and the saving is a run rate, so they\n"
        "        # are compared over the horizon.\n"
        "        fix_cost = reason.fix_cost or 0.0\n"
        "        avoided = net_cost * months * (reason.fix_effectiveness or 0.0)\n"
        "        saving = avoided - fix_cost\n"
        "        pays_back = saving > 0",
        "    if reason.fix_cost is not None and reason.fix_effectiveness is not None:\n"
        "        # The fix is a one-off and the saving is a run rate, so they\n"
        "        # are compared over the horizon.\n"
        "        fix_cost = reason.fix_cost or 0.0\n"
        "        avoided = net_cost * months * (reason.fix_effectiveness or 0.0)\n"
        "        saving = avoided - fix_cost\n"
        "        pays_back = saving > 0",
    ),
    (
        "the fix candidate is chosen from every reason, not just the "
        "business's own",
        "src/rrc/engine.py",
        "    candidates = [\n"
        "        c\n"
        "        for c in costs\n"
        "        if c.can_be_fixed\n"
        "        and c.pays_back\n"
        "        and c.saving >= policy.material_amount",
        "    candidates = [\n"
        "        c\n"
        "        for c in costs\n"
        "        if c.pays_back\n"
        "        and c.saving >= 0.0",
    ),
    (
        "a fix that costs more than it saves says it saves a negative",
        "src/rrc/report.py",
        "    if cost.saving >= 0.0:\n"
        "        return [\n"
        "            f\"      it would save            {money(cost.saving)}\"\n"
        "            f\" over {policy.horizon_months} periods\"\n"
        "        ]",
        "    if True:\n"
        "        return [\n"
        "            f\"      it would save            {money(cost.saving)}\"\n"
        "            f\" over {policy.horizon_months} periods\"\n"
        "        ]",
    ),
    (
        "the other fixes that pay back are not shown",
        "src/rrc/report.py",
        "    others = [c for c in verdict.candidate_fixes if c is not verdict.to_fix]\n"
        "    if others:",
        "    others = []\n"
        "    if others:",
    ),
    (
        "the fixes that pay back are not counted as candidates",
        "src/rrc/model.py",
        "        material = self.policy.material_amount\n"
        "        return tuple(\n"
        "            c\n"
        "            for c in self.costs\n"
        "            if c.can_be_fixed\n"
        "            and c.pays_back\n"
        "            and c.saving >= material\n"
        "        )",
        "        return (self.to_fix,) if self.to_fix is not None else ()",
    ),
    (
        "the fixes that do not pay back are not shown",
        "src/rrc/model.py",
        "        material = self.policy.material_amount\n"
        "        return tuple(\n"
        "            c\n"
        "            for c in self.costs\n"
        "            if c.fix_cost > 0\n"
        "            and c.can_be_fixed\n"
        "            and not (c.pays_back and c.saving >= material)\n"
        "        )",
        "        return ()",
    ),
    (
        "a fix that saves too little is not shown",
        "src/rrc/model.py",
        "            if c.fix_cost > 0\n"
        "            and c.can_be_fixed\n"
        "            and not (c.pays_back and c.saving >= material)",
        "            if c.fix_cost > 0\n"
        "            and c.can_be_fixed\n"
        "            and not c.pays_back",
    ),
    (
        "a fix that comes out ahead is said to cost more than it saves",
        "src/rrc/report.py",
        "            if cost.pays_back:\n"
        "                # It comes out ahead, but by so little that it is not a\n"
        "                # difference. Saying only that it \"does not pay back\"\n"
        "                # would be wrong -- it does pay back -- and saying\n"
        "                # nothing about why it was turned down would leave the\n"
        "                # reader to work it out from two numbers.\n"
        "                lines.append(\n"
        "                    f\"      it comes out ahead by {money(cost.saving)},\"\n"
        "                    f\" which is less than the {money(policy.material_amount)}\"\n"
        "                    f\" the business says is worth acting on\"\n"
        "                )",
        "            if False:\n"
        "                lines.append(\n"
        "                    f\"      it comes out ahead by {money(cost.saving)},\"\n"
        "                    f\" which is less than the {money(policy.material_amount)}\"\n"
        "                    f\" the business says is worth acting on\"\n"
        "                )",
    ),
    (
        "a return loses the margin as well as the refund",
        "src/rrc/engine.py",
        "        # already in the refund, so it is not counted twice.\n"
        "        margin_lost = 0.0",
        "        # already in the refund, so it is not counted twice.\n"
        "        margin_lost = category.margin_per_sale * count",
    ),
    (
        "a chargeback does not lose the margin",
        "src/rrc/engine.py",
        "        margin_lost = category.margin_per_sale * count\n"
        "\n"
        "        second_sale = 0.0",
        "        margin_lost = 0.0\n"
        "\n"
        "        second_sale = 0.0",
    ),
    (
        "the goods that come back are not stock again",
        "src/rrc/engine.py",
        "        goods_back = reason.goods_cost * count if reason.resaleable else 0.0\n"
        "        goods_lost = reason.goods_cost * count if not reason.resaleable else 0.0",
        "        goods_back = 0.0\n"
        "        goods_lost = reason.goods_cost * count",
    ),
    (
        "the chargeback does not lose the goods",
        "src/rrc/engine.py",
        "        # The goods never come back and the money is gone.\n"
        "        goods_back = 0.0\n"
        "        goods_lost = reason.goods_cost * count",
        "        # The goods never come back and the money is gone.\n"
        "        goods_back = 0.0\n"
        "        goods_lost = 0.0",
    ),
    (
        "there is no second sale",
        "src/rrc/engine.py",
        "        second_sale = (\n"
        "            category.margin_per_sale * reason.second_sale_share * count\n"
        "            if reason.resaleable\n"
        "            else 0.0\n"
        "        )",
        "        second_sale = 0.0",
    ),
    (
        "the second sale is the whole margin, not a share of it",
        "src/rrc/engine.py",
        "            category.margin_per_sale * reason.second_sale_share * count",
        "            category.margin_per_sale * count",
    ),
    (
        "the goods that cannot be sold again are still stock",
        "src/rrc/engine.py",
        "        goods_back = reason.goods_cost * count if reason.resaleable else 0.0",
        "        goods_back = reason.goods_cost * count",
    ),
    (
        "postage the customer pays is charged to the business",
        "src/rrc/engine.py",
        "    postage_total = reason.postage_cost * count if reason.business_pays_postage else 0.0",
        "    postage_total = reason.postage_cost * count",
    ),
    (
        "a recovery the business has not said is guessed at",
        "src/rrc/engine.py",
        "    if reason.recoverable is not None:\n"
        "        recovered += reason.recoverable * reason.count\n"
        "\n"
        "    if category.case is Case.CHARGEBACK and policy.fights_chargebacks:",
        "    # A recovery that has not been said is a hope, and a hope is\n"
        "    # not a number -- but a guess is.\n"
        "    recovered += (reason.recoverable or reason.refund_amount) * reason.count\n"
        "\n"
        "    if category.case is Case.CHARGEBACK and policy.fights_chargebacks:",
    ),
    (
        "a return is appealed even though the refund is already given",
        "src/rrc/engine.py",
        "    if category.case is Case.CHARGEBACK and policy.fights_chargebacks:\n"
        "        at_stake = reason.refund_amount * reason.count",
        "    if policy.fights_chargebacks:\n"
        "        at_stake = reason.refund_amount * reason.count",
    ),
    (
        "a chargeback is recovered even when the business does not fight it",
        "src/rrc/engine.py",
        "    if category.case is Case.CHARGEBACK and policy.fights_chargebacks:\n"
        "        at_stake = reason.refund_amount * reason.count",
        "    if category.case is Case.CHARGEBACK:\n"
        "        at_stake = reason.refund_amount * reason.count",
    ),
    (
        "a recovery bigger than the loss makes the cost negative",
        "src/rrc/engine.py",
        "    if net_cost < 0:\n"
        "        recovery_surplus = -net_cost\n"
        "        net_cost = 0.0\n"
        "    else:\n"
        "        recovery_surplus = 0.0",
        "    if net_cost < 0:\n"
        "        recovery_surplus = 0.0\n"
        "    else:\n"
        "        recovery_surplus = 0.0",
    ),
    (
        "the saving is not measured over the horizon",
        "src/rrc/engine.py",
        "        avoided = net_cost * months * (reason.fix_effectiveness or 0.0)",
        "        avoided = net_cost * (reason.fix_effectiveness or 0.0)",
    ),
    (
        "the saving does not subtract the cost of the fix",
        "src/rrc/engine.py",
        "        saving = avoided - fix_cost\n"
        "        pays_back = saving > 0",
        "        saving = avoided\n"
        "        pays_back = saving > 0",
    ),
    (
        "the cost after the fix is not on the horizon basis",
        "src/rrc/engine.py",
        "    cost_after_fix = net_cost * months - (saving if can_be_fixed else 0.0)",
        "    cost_after_fix = net_cost - (saving if can_be_fixed else 0.0)",
    ),
    (
        "a saving below the material amount is still offered as a fix",
        "src/rrc/engine.py",
        "        if c.can_be_fixed\n"
        "        and c.pays_back\n"
        "        and c.saving >= policy.material_amount",
        "        if c.can_be_fixed\n"
        "        and c.pays_back",
    ),
    (
        "the horizon is hard-coded to a year",
        "src/rrc/engine.py",
        "    months = policy.horizon_months",
        "    months = 12",
    ),
    (
        "the reason says a change of mind would cost more to fix",
        "src/rrc/engine.py",
        "        elif unfixable and not others:\n"
        "            reason_text = (\n"
        '                f"nothing is worth putting right: the customer changed their"\n'
        '                f" mind, so there is no fix to make and the"\n'
        '                f" {dearest.net_cost:,.2f} a period is the cost of doing"\n'
        '                f" business"\n'
        "            )",
        "        elif unfixable and not others:\n"
        "            reason_text = (\n"
        '                f"nothing is worth putting right: the dearest reason costs"\n'
        '                f" {dearest.net_cost:,.2f} a period, and putting it right"\n'
        '                f" would cost more than it saves"\n'
        "            )",
    ),
    (
        "the report calls goods that cannot be sold again stock",
        "src/rrc/report.py",
        "    elif any(r.resaleable for r in category.reasons):\n"
        '        lines.append("    the goods come back, so they are stock again")\n'
        "    else:",
        "    else:\n"
        '        lines.append("    the goods come back, so they are stock again")\n'
        "    if False:",
    ),
    (
        "the report does not say the category costs a period",
        "src/rrc/report.py",
        '        f"    costs {money(verdict.total_cost)} a period",\n'
        '        f"    {money(verdict.total_cost_over)} over {policy.horizon_months} periods",',
        '        f"    costs {money(verdict.total_cost)}",\n'
        '        f"    {money(verdict.total_cost_over)} over {policy.horizon_months} periods",',
    ),
    (
        "the book does not say the period cost is a period cost",
        "src/rrc/report.py",
        '        lines.append(f"      costs {money(verdict.total_cost)} a period")',
        '        lines.append(f"      costs {money(verdict.total_cost)}")',
    ),
    (
        "the second sale is not shown in the report",
        "src/rrc/report.py",
        "    if cost.second_sale:\n"
        '        lines.append(f"        the second sale           {money(cost.second_sale)}")',
        "    if False:\n"
        '        lines.append(f"        the second sale           {money(cost.second_sale)}")',
    ),
    (
        "the recovery is not split into what was claimed and what was won",
        "src/rrc/report.py",
        "    if cost.recovered_claimed:\n"
        "        lines.append(\n"
        '            f"        claimed back              {money(cost.recovered_claimed)}"\n'
        "        )\n"
        "    if cost.recovered_appealed:\n"
        "        lines.append(\n"
        '            f"        won on appeal             {money(cost.recovered_appealed)}"\n'
        "        )",
        "    if cost.recovered:\n"
        "        lines.append(f\"        recovered                {money(cost.recovered)}\")",
    ),
    (
        "the book does not show the horizon cost",
        "src/rrc/report.py",
        '    lines.append(\n'
        '        f"  {money(plan.total_cost_over)}"\n'
        '        f" compared over {plan.policy.horizon_months} periods"\n'
        '    )',
        '    lines.append(\n'
        '        f"  {money(plan.total_cost)}"\n'
        '        f" compared over {plan.policy.horizon_months} periods"\n'
        '    )',
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "rrc"
        shutil.copytree(
            ROOT,
            base,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
        )

        print("baseline: suite passes")
        ok, output = run_suite(base)
        if not ok:
            print(output)
            print("  BROKEN       the suite does not pass before anything is broken")
            return 1

        caught = 0
        uncaught: list[str] = []

        for label, relpath, old, new in REVERTS:
            target = base / relpath
            original = target.read_text()
            if old not in original:
                uncaught.append(f"{label} (the code to break is not there)")
                print(f"  NOT GUARDED {label} (the code to break is not there)")
                continue

            target.write_text(original.replace(old, new, 1))
            ok, output = run_suite(base)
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
