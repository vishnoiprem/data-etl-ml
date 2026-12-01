#!/usr/bin/env python3
"""Prove that the add tests actually guard the defects they were written for.

Each check below reverts one defect -- puts the broken behaviour back
into the source, runs the test suite, and insists that the suite
FAILS. A check that passes means the defect is unguarded: either the
test does not exercise the rule, or it exercises it too weakly to see
the difference.

The build is not finished until every check here fails for the right
reason.

    python3 check_add_regressions.py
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
        name="D1: both halves of a capped shipment are charged at the full rate",
        path=SRC / "add" / "engine.py",
        old=(
            "    duty_under_cap = _duty_on(units_under_cap, base_unit_value, rate_under)\n"
            "    duty_over_cap = _duty_on(units_over_cap, base_unit_value, order.final_rate)\n"
        ),
        new=(
            "    duty_under_cap = _duty_on(units_under_cap, base_unit_value, order.final_rate)\n"
            "    duty_over_cap = _duty_on(units_over_cap, base_unit_value, order.final_rate)\n"
        ),
        why="the units inside the cap are charged at the low rate",
    ),
    # ---------------------------------------------------------------- D2
    Revert(
        name="D2: the shortfall is measured against the deposit paid alone",
        path=SRC / "add" / "engine.py",
        old=(
            "    covered = shipment.deposit_paid + cash_deposit\n"
            "    shortfall = max(0.0, final_duty - covered)\n"
        ),
        new=(
            "    covered = shipment.deposit_paid + cash_deposit\n"
            "    shortfall = max(0.0, final_duty - shipment.deposit_paid)\n"
        ),
        why="the cash deposit is money the business has already put up",
    ),
    # ---------------------------------------------------------------- D3
    Revert(
        name="D3: the covered amount is the deposit paid alone",
        path=SRC / "add" / "engine.py",
        old=(
            "    covered = shipment.deposit_paid + cash_deposit\n"
            "    shortfall = max(0.0, final_duty - covered)\n"
        ),
        new=(
            "    covered = shipment.deposit_paid\n"
            "    shortfall = max(0.0, final_duty - covered)\n"
        ),
        why="the deposit collected at the border is covered money too",
    ),
    # ---------------------------------------------------------------- D4
    Revert(
        name="D4: the reason no longer says the two halves are charged differently",
        path=SRC / "add" / "engine.py",
        old=(
            "    if units_over_cap > 0:\n"
            "        cap_note = (\n"
            "            f\" {units_under_cap:,.0f} units are under the cap of\"\n"
            "            f\" {order.cap_quantity:,.0f} and {units_over_cap:,.0f} are over it,\"\n"
            "            f\" so the two are charged at different rates\"\n"
            "        )\n"
            "    else:\n"
            "        cap_note = \"\"\n"
        ),
        new=(
            "    cap_note = \"\"\n"
        ),
        why="the reader has to know a capped shipment is charged at two rates",
    ),
    # ---------------------------------------------------------------- D5
    Revert(
        name="D5: the reason says 'the deposit' instead of the covered amount",
        path=SRC / "add" / "engine.py",
        old=(
            "        return (\n"
            "            f\"the {covered:,.2f} put up against the final duty of\"\n"
            "            f\" {final_duty:,.2f} does not cover it, so {shortfall:,.2f} is still\"\n"
            "            f\" owed.{cap_note}\"\n"
            "        )\n"
        ),
        new=(
            "        return (\n"
            "            f\"the deposit of {shipment.deposit_paid:,.2f} put up against the\"\n"
            "            f\" final duty of {final_duty:,.2f} does not cover it, so\"\n"
            "            f\" {shortfall:,.2f} is still owed.{cap_note}\"\n"
            "        )\n"
        ),
        why="the covered amount is the deposit paid plus the cash deposit collected",
    ),
    # ---------------------------------------------------------------- D6
    Revert(
        name="D6: the report drops the line showing the money put up against the duty",
        path=SRC / "add" / "report.py",
        old=(
            "    lines.append(\n"
            "        f\"    {'put up against it':<26}\"\n"
            "        f\" {money(exposure.covered):>16}\"\n"
            "    )\n"
        ),
        new="",
        why="the reader cannot check the cover without the covered amount",
    ),
    # ---------------------------------------------------------------- D7
    Revert(
        name="D7: the report labels a capped duty with one rate",
        path=SRC / "add" / "report.py",
        old=(
            "    if order.cap_quantity > 0:\n"
            "        # A capped measure is charged at two rates, so the duty cannot\n"
            "        # be labelled with one of them.\n"
            "        lines.append(\n"
            "            f\"    {'duty under the cap at ' + _rate(order.under_cap_rate):<26}\"\n"
            "            f\" {money(exposure.duty_under_cap):>16}\"\n"
            "        )\n"
            "        lines.append(\n"
            "            f\"    {'duty over the cap at ' + _rate(order.final_rate):<26}\"\n"
            "            f\" {money(exposure.duty_over_cap):>16}\"\n"
            "        )\n"
        ),
        new="",
        why="a capped duty is two rates on two halves of the quantity",
    ),
    # ---------------------------------------------------------------- D8
    Revert(
        name="D8: an order with no cap is charged at the under-cap rate",
        path=SRC / "add" / "engine.py",
        old=(
            "    if order.cap_quantity > 0:\n"
            "        rate_under = order.under_cap_rate\n"
            "    else:\n"
            "        rate_under = order.final_rate\n"
        ),
        new=(
            "    if order.cap_quantity > 0:\n"
            "        rate_under = order.under_cap_rate\n"
            "    else:\n"
            "        rate_under = order.under_cap_rate\n"
        ),
        why="an order with no cap is charged at the full rate on everything",
    ),
    # ---------------------------------------------------------------- D9
    Revert(
        name="D9: the cover is measured against the cash deposit alone",
        path=SRC / "add" / "engine.py",
        old=(
            "    cover = covered / final_duty if final_duty > MONEY_EPSILON else 0.0\n"
            "\n"
            "    # A shipment below the de minimis value is not dutiable at all.\n"
        ),
        new=(
            "    cover = (\n"
            "        cash_deposit / final_duty if final_duty > MONEY_EPSILON else 0.0\n"
            "    )\n"
            "\n"
            "    # A shipment below the de minimis value is not dutiable at all.\n"
        ),
        why="a properly deposited shipment is not an exposure",
    ),
    # ---------------------------------------------------------------- D10
    Revert(
        name="D10: the status is decided before the de minimis is applied",
        path=SRC / "add" / "engine.py",
        old=(
            "    # A shipment below the de minimis value is not dutiable at all.\n"
            "    if declared_value < policy.de_minimis_value:\n"
            "        final_duty = 0.0\n"
            "        shortfall = 0.0\n"
            "        cash_deposit = 0.0\n"
            "        cover = 0.0\n"
            "\n"
            "    status = _status_for(\n"
        ),
        new=(
            "    status = _status_for(\n"
        ),
        why="a shipment below the de minimis is not dutiable at all",
    ),
    # ---------------------------------------------------------------- D11
    Revert(
        name="D11: a shipment below the de minimis still shows a duty",
        path=SRC / "add" / "engine.py",
        old=(
            "    if declared_value < policy.de_minimis_value:\n"
            "        final_duty = 0.0\n"
            "        shortfall = 0.0\n"
            "        cash_deposit = 0.0\n"
            "        cover = 0.0\n"
        ),
        new=(
            "    if declared_value < policy.de_minimis_value:\n"
            "        final_duty = 0.0\n"
            "        shortfall = 0.0\n"
        ),
        why="the report must not show a duty on a shipment that has none",
    ),
    # ---------------------------------------------------------------- D12
    Revert(
        name="D12: the report calls the covered amount 'the deposit covers'",
        path=SRC / "add" / "report.py",
        old=(
            "    if exposure.final_duty > 0:\n"
            "        lines.append(\n"
            "            f\"    {'the duty is covered by':<26}\"\n"
            "            f\" {exposure.cover * 100:>15.1f}%\"\n"
            "        )\n"
        ),
        new=(
            "    if exposure.final_duty > 0:\n"
            "        lines.append(\n"
            "            f\"    {'the deposit covers':<26}\"\n"
            "            f\" {exposure.cover * 100:>15.1f}%\"\n"
            "        )\n"
        ),
        why="the cover is not the deposit, it is everything put up against the duty",
    ),
    # ---------------------------------------------------------------- D13
    Revert(
        name="D13: an order the authority has not valued assesses no duty",
        path=SRC / "add" / "engine.py",
        old=(
            "    base_unit_value = (\n"
            "        order.authority_unit_value\n"
            "        if order.authority_unit_value > 0\n"
            "        else shipment.declared_unit_value\n"
            "    )\n"
        ),
        new=(
            "    base_unit_value = order.authority_unit_value\n"
        ),
        why="the declaration is the base when the authority has not stated one",
    ),
    # ---------------------------------------------------------------- D14
    Revert(
        name="D14: the status is decided on the deposit alone, not the cover",
        path=SRC / "add" / "engine.py",
        old=(
            "    cover = covered / final_duty if final_duty > 0 else 0.0\n"
            "    if cover < policy.cover_threshold:\n"
        ),
        new=(
            "    cover = cash_deposit / final_duty if final_duty > 0 else 0.0\n"
            "    if cover < policy.cover_threshold:\n"
        ),
        why="the cover threshold is measured against everything put up",
    ),
    # ---------------------------------------------------------------- D15
    Revert(
        name="D15: the repricing branch is reached only after the cover is checked",
        path=SRC / "add" / "engine.py",
        old=(
            "    if repricing_ratio >= policy.credibility_threshold:\n"
            "        # The authority has worked out a value so far above the\n"
            "        # declared one that the shipment cannot be let through on the\n"
            "        # declaration. This is not a duty calculation; it is a\n"
            "        # decision about the paperwork.\n"
            "        return Status.REPRICING\n"
            "\n"
            "    if final_duty <= MONEY_EPSILON:\n"
        ),
        new=(
            "    if final_duty <= MONEY_EPSILON:\n"
        ),
        why="a declaration the authority will not accept is the more serious problem",
    ),
    # ---------------------------------------------------------------- D16
    Revert(
        name="D16: the cap already used is not taken off before this shipment",
        path=SRC / "add" / "engine.py",
        old=(
            "    room = order.cap_quantity - shipment.cap_used_before\n"
            "    if room <= 0:\n"
            "        return 0.0, shipment.quantity\n"
        ),
        new=(
            "    room = order.cap_quantity\n"
            "    if room <= 0:\n"
            "        return 0.0, shipment.quantity\n"
        ),
        why="the cap is for the period, and earlier shipments come off it first",
    ),
    # ---------------------------------------------------------------- D17
    Revert(
        name="D17: a shipment inside the cap is charged over the cap as well",
        path=SRC / "add" / "engine.py",
        old=(
            "    if shipment.quantity <= room:\n"
            "        return shipment.quantity, 0.0\n"
            "    return room, shipment.quantity - room\n"
        ),
        new=(
            "    if shipment.quantity <= room:\n"
            "        return shipment.quantity, room\n"
            "    return room, shipment.quantity - room\n"
        ),
        why="a shipment that does not cross the cap has no units over it",
    ),
    # ---------------------------------------------------------------- D18
    Revert(
        name="D18: the money already paid is not added to the covered amount",
        path=SRC / "add" / "engine.py",
        old=(
            "    covered = shipment.deposit_paid + cash_deposit\n"
            "    shortfall = max(0.0, final_duty - covered)\n"
        ),
        new=(
            "    covered = cash_deposit\n"
            "    shortfall = max(0.0, final_duty - covered)\n"
        ),
        why="money trued up from an earlier shipment is covered money",
    ),
    # ---------------------------------------------------------------- D19
    Revert(
        name="D19: the report stops stating the authority's value over the declared one",
        path=SRC / "add" / "report.py",
        old=(
            "    lines.append(\n"
            "        f\"    {'authority over declared':<26}\"\n"
            "        f\" {exposure.repricing_ratio:>15.2f}x\"\n"
            "    )\n"
        ),
        new="",
        why="the difference between the two bases is the whole risk",
    ),
    # ---------------------------------------------------------------- D20
    Revert(
        name="D20: the report no longer shows the declared value",
        path=SRC / "add" / "report.py",
        old=(
            "    lines.append(\n"
            "        f\"    {'declared value':<26}\"\n"
            "        f\" {money(exposure.declared_value):>16}\"\n"
            "    )\n"
        ),
        new="",
        why="every figure has to say which base it is on",
    ),
    # ---------------------------------------------------------------- D21
    Revert(
        name="D21: a shipment that covers the duty is filed as an exposure",
        path=SRC / "add" / "engine.py",
        old=(
            "    if final_duty <= MONEY_EPSILON:\n"
            "        # No duty is due, so there is nothing outstanding.\n"
            "        return Status.CLEAR\n"
        ),
        new=(
            "    if final_duty <= MONEY_EPSILON:\n"
            "        # No duty is due, so there is nothing outstanding.\n"
            "        return Status.EXPOSURE\n"
        ),
        why="a shipment with no duty is clear, not an exposure",
    ),
    # ---------------------------------------------------------------- D22
    Revert(
        name="D22: the book sorts by shortfall instead of by severity",
        path=SRC / "add" / "engine.py",
        old=(
            "    exposures.sort(\n"
            "        key=lambda e: (severity_order[e.severity], -e.shortfall, e.order.order_id)\n"
            "    )\n"
        ),
        new=(
            "    exposures.sort(\n"
            "        key=lambda e: (-e.shortfall, severity_order[e.severity], e.order.order_id)\n"
            "    )\n"
        ),
        why="the reader works down the list from the worst problem",
    ),
    # ---------------------------------------------------------------- D23
    Revert(
        name="D23: the under-deposited reason says the duty is covered",
        path=SRC / "add" / "engine.py",
        old=(
            "        return (\n"
            "            f\"the {covered:,.2f} put up against the duty of {final_duty:,.2f}\"\n"
            "            f\" leaves {shortfall:,.2f} still owed, and the authority has valued\"\n"
            "            f\" the goods at {authority_value:,.2f} against a declared\"\n"
            "            f\" {declared_value:,.2f}, which is {repricing_ratio:.2f} times\"\n"
            "            f\" the declaration, so the duty will be assessed on the larger base\"\n"
            "        )\n"
        ),
        new=(
            "        return (\n"
            "            f\"the {covered:,.2f} put up against the duty covers it, but the\"\n"
            "            f\" authority has valued the goods at {authority_value:,.2f} against a\"\n"
            "            f\" declared {declared_value:,.2f}, which is\"\n"
            "            f\" {repricing_ratio:.2f} times\"\n"
            "            f\" the declaration, so the duty will be assessed on the larger base\"\n"
            "        )\n"
        ),
        why="a shipment with money still owed cannot say the duty is covered",
    ),
    # ---------------------------------------------------------------- D24
    Revert(
        name="D24: the under-deposited action says the deposit is enough",
        path=SRC / "add" / "engine.py",
        old=(
            "        return (\n"
            "            f\"set aside {shortfall:,.2f} for the part of the duty the deposit\"\n"
            "            f\" does not reach, and check the declared value against the\"\n"
            "            f\" authority's before the next shipment, because the duty is\"\n"
            "            f\" assessed on the larger number\"\n"
            "        )\n"
        ),
        new=(
            "        return (\n"
            "            \"the deposit is enough, but check the declared value against the\"\n"
            "            \" authority's before the next shipment, because the duty is\"\n"
            "            \" assessed on the larger number\"\n"
            "        )\n"
        ),
        why="the action has to agree with the reason",
    ),
    # ---------------------------------------------------------------- D25
    Revert(
        name="D25: the exposure action blames the deposit for the difference",
        path=SRC / "add" / "engine.py",
        old=(
            "        return (\n"
            "            f\"set aside {shortfall:,.2f} for the part of the assessment the\"\n"
            "            f\" deposit does not reach, and ask the exporter to confirm the\"\n"
            "            f\" price basis before the next shipment\"\n"
            "        )\n"
        ),
        new=(
            "        return (\n"
            "            f\"set aside {shortfall:,.2f} for the difference between the\"\n"
            "            f\" deposit and the assessment, and ask the exporter to confirm\"\n"
            "            f\" the price basis before the next shipment\"\n"
            "        )\n"
        ),
        why="the money put up is the deposit paid plus the cash deposit collected",
    ),
    # ---------------------------------------------------------------- D26
    Revert(
        name="D26: the status legend calls the covered money 'the deposit'",
        path=SRC / "add" / "report.py",
        old=(
            "        Status.EXPOSURE,\n"
            "        \"the money put up against the duty does not reach the assessment\",\n"
        ),
        new=(
            "        Status.EXPOSURE,\n"
            "        \"the deposit will not cover the final assessment\",\n"
        ),
        why="the covered amount is not the deposit alone",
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


def _summary(output: str) -> str:
    """The line that says how the suite failed.

    The last line pytest prints is a count, which does not say which
    test noticed. The line with the FAILED marker does.
    """
    for line in output.splitlines():
        if line.startswith("FAILED ") or line.startswith("ERROR "):
            return line.strip()
    for line in reversed(output.splitlines()):
        if line.strip():
            return line.strip()
    return "the suite failed"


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
            root = Path(tmp) / "add"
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
                print(f"  guarded    {revert.name}")
                print(f"              {_summary(output)}")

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
