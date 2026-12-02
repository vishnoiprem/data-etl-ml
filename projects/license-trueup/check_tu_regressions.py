#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that the
suite fails. A defect that the suite still passes is not guarded by
anything, and the guard has to be written before the project is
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
    # -- the count ------------------------------------------------------------
    (
        "a login count is not discounted",
        "src/license_trueup/engine.py",
        "    if usage.source == UsageSource.LOGIN:\n        discount = 1 - LOGIN_ACTIVITY_RATIO",
        "    if usage.source == UsageSource.LOGIN:\n        discount = Decimal(\"0\")",
    ),
    (
        "the customer reported count is not used to cap the count",
        "src/license_trueup/engine.py",
        "        adjusted = usage.reported_seats\n",
        "        pass\n",
    ),
    (
        "the higher customer reported count is used to bill",
        "src/license_trueup/engine.py",
        "    if usage.reported_seats is not None and usage.reported_seats < adjusted:",
        "    if usage.reported_seats is not None and usage.reported_seats > adjusted:",
    ),
    (
        "the count is not rounded to a whole seat",
        "src/license_trueup/engine.py",
        "    adjusted = int(\n"
        "        (Decimal(usage.active_seats) * (1 - discount)).quantize(\n"
        "            Decimal(\"1\"), rounding=ROUND_HALF_UP\n"
        "        )\n"
        "    )",
        "    adjusted = int(Decimal(usage.active_seats) * (1 - discount))",
    ),
    # -- the grace ------------------------------------------------------------
    (
        "the grace is not applied to the count",
        "src/license_trueup/engine.py",
        "    grace = min(commitment.grace_seats, analysis.adjusted_seats)",
        "    grace = Decimal(\"0\")",
    ),
    (
        "the grace is applied to the money as well as the count",
        "src/license_trueup/engine.py",
        "    overage_seats = max(billable_seats - commitment.seats, 0)",
        "    overage_seats = max(analysis.adjusted_seats - commitment.seats, 0)",
    ),
    (
        "the grace can take the count below zero",
        "src/license_trueup/engine.py",
        "    grace = min(commitment.grace_seats, analysis.adjusted_seats)",
        "    grace = commitment.grace_seats",
    ),
    # -- the overage rate -----------------------------------------------------
    (
        "the overage multiplier is added rather than multiplied",
        "src/license_trueup/engine.py",
        "    rate = _money(\n"
        "        account.commitment.price_per_seat * policy.overage_multiplier\n"
        "    )",
        "    rate = _money(\n"
        "        account.commitment.price_per_seat\n"
        "        + account.commitment.price_per_seat * policy.overage_multiplier\n"
        "    )",
    ),
    (
        "the overage rate is not rounded before it is multiplied",
        "src/license_trueup/engine.py",
        "    rate = _money(\n"
        "        account.commitment.price_per_seat * policy.overage_multiplier\n"
        "    )\n"
        "    amount = _money(Decimal(overage_seats) * rate)",
        "    rate = account.commitment.price_per_seat * policy.overage_multiplier\n"
        "    amount = _money(Decimal(overage_seats) * rate)",
    ),
    # -- the banded licence ---------------------------------------------------
    (
        "the banded licence charges the overage at the first band it touches",
        "src/license_trueup/engine.py",
        "        amount = _money(Decimal(count) * band.price_per_seat)",
        "        amount = _money(\n"
        "            Decimal(count) * account.price_bands[0].price_per_seat\n"
        "        )",
    ),
    (
        "the banded licence charges the whole overage at the last band",
        "src/license_trueup/engine.py",
        "        upper = min(band.upto, lower + remaining)",
        "        upper = lower + remaining",
    ),
    (
        "the banded licence lines are numbered against the overage",
        "src/license_trueup/engine.py",
        "                description=f\"seats {lower + 1}-{upper}\",",
        "                description=f\"seats {count}\",",
    ),
    (
        "the banded licence is not looked up at all",
        "src/license_trueup/engine.py",
        "    if account.billing_basis == BillingBasis.BANDED:\n"
        "        amount, lines = _banded_amount(account, overage_seats, first_seat)\n"
        "        return amount, lines",
        "    if account.billing_basis == BillingBasis.BANDED:\n"
        "        return Decimal(\"0\"), []",
    ),
    # -- the flat licence -----------------------------------------------------
    (
        "a flat licence is billed for seats",
        "src/license_trueup/engine.py",
        "    if account.billing_basis == BillingBasis.FLAT:\n"
        "        return Decimal(\"0\"), []\n\n"
        "    if account.billing_basis == BillingBasis.BANDED:",
        "    if account.billing_basis == BillingBasis.BANDED:",
    ),
    # -- the churn discount ---------------------------------------------------
    (
        "the churn is measured against the paid term rather than the renewal",
        "src/license_trueup/engine.py",
        "    renewal = _renewal_value(account, seats)",
        "    renewal = _money(\n"
        "        account.commitment.term_value\n"
        "        * (Decimal(12) / Decimal(account.commitment.term_months))\n"
        "    )",
    ),
    (
        "the renewal is not valued at the seats the customer is using",
        "src/license_trueup/engine.py",
        "    if seats > commitment.seats and commitment.seats > 0:",
        "    if False:",
    ),
    (
        "the churn caused scales with the share rather than its square",
        "src/license_trueup/engine.py",
        "        caused = share * share",
        "        caused = share",
    ),
    (
        "the churn discount is not the whole churn",
        "src/license_trueup/engine.py",
        "    base = _money(renewal * account.churn_probability * caused)",
        "    base = _money(renewal * caused)",
    ),
    (
        "the discount multiplier is applied before the rounding",
        "src/license_trueup/engine.py",
        "    base = _money(renewal * account.churn_probability * caused)\n"
        "    return _money(base * policy.discount_multiplier)",
        "    return _money(\n"
        "        renewal * account.churn_probability * caused\n"
        "        * policy.discount_multiplier\n"
        "    )",
    ),
    # -- the window -----------------------------------------------------------
    (
        "a true-up outside the window is still billed",
        "src/license_trueup/engine.py",
        "    elif not within_window:\n"
        "        action = \"write-off\"\n"
        "        payable = Decimal(\"0\")",
        "    elif False:\n"
        "        action = \"write-off\"\n"
        "        payable = Decimal(\"0\")",
    ),
    (
        "the window runs from the start of the term rather than the end of the period",
        "src/license_trueup/engine.py",
        "    days_to_close = window - _days_since(usage.period_end, as_of)",
        "    days_to_close = window - _days_since(commitment.committed_from, as_of)",
    ),
    (
        "the window is measured from the day the decision is made",
        "src/license_trueup/engine.py",
        "    days_to_close = window - _days_since(usage.period_end, as_of)",
        "    days_to_close = window",
    ),
    # -- the decision ---------------------------------------------------------
    (
        "a low confidence count is billed anyway",
        "src/license_trueup/engine.py",
        "    elif usage.confidence < policy.max_confidence:\n"
        "        action = \"verify\"",
        "    elif False:\n"
        "        action = \"verify\"",
    ),
    (
        "an overage under the minimum is billed anyway",
        "src/license_trueup/engine.py",
        "    elif gross_overage < policy.minimum_churn_worth:\n"
        "        action = \"absorb\"",
        "    elif False:\n"
        "        action = \"absorb\"",
    ),
    (
        "an overage worth less than the churn is billed anyway",
        "src/license_trueup/engine.py",
        "    elif net_value <= 0:\n"
        "        action = \"absorb\"",
        "    elif False:\n"
        "        action = \"absorb\"",
    ),
    (
        "an overage over the share limit is billed anyway",
        "src/license_trueup/engine.py",
        "    elif overage_share(account, gross_overage) > policy.max_overage_share:\n"
        "        action = \"renegotiate\"",
        "    elif False:\n"
        "        action = \"renegotiate\"",
    ),
    (
        "a large overage is not escalated",
        "src/license_trueup/engine.py",
        "    elif gross_overage >= policy.dispute_threshold:\n"
        "        action = \"escalate\"",
        "    elif False:\n"
        "        action = \"escalate\"",
    ),
    (
        "a customer under the commitment is billed anyway",
        "src/license_trueup/engine.py",
        "    elif overage_seats <= 0:\n"
        "        action = \"none\"",
        "    elif False:\n"
        "        action = \"none\"",
    ),
    # -- the portfolio --------------------------------------------------------
    (
        "a written off overage is not counted as not billable",
        "src/license_trueup/engine.py",
        "    total_written_off = sum(\n"
        "        (p.gross_overage for p in positions if p.action in (\"write-off\", \"verify\")),\n"
        "        Decimal(\"0\"),\n"
        "    )",
        "    total_written_off = Decimal(\"0\")",
    ),
    (
        "the net value counts the overages that are never billed",
        "src/license_trueup/engine.py",
        "    total_net = sum(\n"
        "        (p.net_value for p in positions if p.action in (\"invoice\", \"escalate\")),\n"
        "        Decimal(\"0\"),\n"
        "    )",
        "    total_net = sum((p.net_value for p in positions), Decimal(\"0\"))",
    ),
    (
        "the churn total counts the overages that are never billed",
        "src/license_trueup/engine.py",
        "    total_churn = sum(\n"
        "        (p.churn_discount for p in positions if p.action == \"invoice\"),\n"
        "        Decimal(\"0\"),\n"
        "    )",
        "    total_churn = sum((p.churn_discount for p in positions), Decimal(\"0\"))",
    ),
    (
        "the gross total is not the sum of the overages",
        "src/license_trueup/engine.py",
        "    total_gross = sum((p.gross_overage for p in positions), Decimal(\"0\"))",
        "    total_gross = Decimal(\"0\")",
    ),
    (
        "the accounts needing a decision are not named",
        "src/license_trueup/engine.py",
        "            + \", \".join(p.account.name for p in verifies)",
        "            + \", \".join(\"an account\" for p in verifies)",
    ),
    # -- the report -----------------------------------------------------------
    (
        "the money shows the sign outside the dollar",
        "src/license_trueup/report.py",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"{sign}${abs(amount):,.2f}\"",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"${sign}{abs(amount):,.2f}\"",
    ),
    (
        "the churn discount is not shown",
        "src/license_trueup/report.py",
        "    lines.append(f\"  {_label('churn discount')}  {_money(position.churn_discount)}\")",
        "    pass",
    ),
    (
        "the net value is not shown",
        "src/license_trueup/report.py",
        "    lines.append(f\"  {_label('net value')}  {_money(position.net_value)}\")",
        "    pass",
    ),
    (
        "the decision is not shown",
        "src/license_trueup/report.py",
        "    lines.append(f\"DECISION: {position.action.upper()}\")",
        "    pass",
    ),
    (
        "the not billable total is not shown",
        "src/license_trueup/report.py",
        "    lines.append(f\"  {_label('not billable', 20)}  {_money(portfolio.total_written_off)}\")",
        "    pass",
    ),
    (
        "the warning does not name the accounts that need a decision",
        "src/license_trueup/report.py",
        "    problems: list[str] = []\n"
        "    for position in portfolio.positions:\n"
        "        if position.action in (\"escalate\", \"renegotiate\", \"verify\", \"write-off\"):\n"
        "            problems.append(\n"
        "                f\"{position.account.name}: {position.action} -- \"",
        "    problems: list[str] = []\n"
        "    for position in portfolio.positions:\n"
        "        if position.action in (\"escalate\", \"renegotiate\", \"verify\", \"write-off\"):\n"
        "            problems.append(\n"
        "                f\"{position.action} -- \"",
    ),
    (
        "the account list does not show the payable",
        "src/license_trueup/report.py",
        "            f\"{_cell(_money(position.payable), 14)}\"",
        "            f\"{_cell('', 14)}\"",
    ),
    (
        "the peak count is not shown",
        "src/license_trueup/report.py",
        "    lines.append(f\"  {_label('peak concurrent')}  {analysis.peak_seats}\")",
        "    pass",
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "tu"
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
