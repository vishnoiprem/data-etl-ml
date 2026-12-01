"""Prove that every defect found while building this is guarded by a test.

The way it works: take a copy of the source, break it in the way it was
broken when the defect was found, and run the test suite against the
broken copy. If the suite still passes, the defect is not guarded and
the copy is worthless.

A revert that changes no behaviour passes the suite without guarding
anything, so every revert below is checked for that too: if the broken
copy passes, that is a failure of this script, not a pass.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the test suite in a copy of the project."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-x"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, proc.stdout + proc.stderr


REVERTS: list[tuple[str, str, str, str]] = [
    # --- The total cost does not count the spread -------------------
    (
        "the total cost is the fee alone again",
        "src/remittance_fx_optimizer/model.py",
        """        return self.fee + self.spread_cost""",
        """        return self.fee""",
    ),
    (
        "the spread cost is not measured again",
        "src/remittance_fx_optimizer/model.py",
        """        received_in_sending_currency = self.receive_amount / self.fx_rate
        return self.amount - received_in_sending_currency""",
        """        return 0.0""",
    ),
    (
        "the spread cost is measured against the wrong thing again",
        "src/remittance_fx_optimizer/model.py",
        """        received_in_sending_currency = self.receive_amount / self.fx_rate
        return self.amount - received_in_sending_currency""",
        """        received_in_sending_currency = self.receive_amount / self.fx_rate
        return self.fee - received_in_sending_currency""",
    ),
    (
        "the amount sent is not carried on the quote again",
        "src/remittance_fx_optimizer/routing.py",
        """        amount=payment.amount,
        fx_spread=combined_spread,""",
        """        amount=0.0,
        fx_spread=combined_spread,""",
    ),
    (
        "the result reports the fee as the cheapest again",
        "src/remittance_fx_optimizer/model.py",
        """        return self.chosen.total_cost""",
        """        return self.chosen.fee""",
    ),
    # --- The routes are scored on the fee alone ---------------------
    (
        "the winner is the route with the lowest fee again",
        "src/remittance_fx_optimizer/routing.py",
        """    best = min(usable, key=lambda q: q.total_cost)""",
        """    best = min(usable, key=lambda q: q.fee)""",
    ),
    (
        "the savings are not counted on the total cost again",
        "src/remittance_fx_optimizer/routing.py",
        """    return round(other.total_cost - chosen.total_cost, 2)""",
        """    return round(other.fee - chosen.fee, 2)""",
    ),
    # --- The report does not show what it costs ---------------------
    (
        "the report does not show the total cost again",
        "src/remittance_fx_optimizer/report.py",
        """    lines += _section("WHAT IT COSTS")""",
        """    pass""",
    ),
    (
        "the report shows the fee as the total cost again",
        "src/remittance_fx_optimizer/report.py",
        '        f"  Total cost                  '
        '{chosen.total_cost:,.2f} {payment.send_currency}"',
        '        f"  Total cost                  '
        '{chosen.fee:,.2f} {payment.send_currency}"',
    ),
    (
        "the report does not show the cost of the exchange rate again",
        "src/remittance_fx_optimizer/report.py",
        '        f"  Cost of the exchange rate   '
        '{chosen.spread_cost:,.2f} {payment.send_currency}"',
        '        f"  Cost of the exchange rate   '
        '{0.0:,.2f} {payment.send_currency}"',
    ),
    (
        "the report does not say the spread is not on the statement again",
        "src/remittance_fx_optimizer/report.py",
        """        "which is not charged on the statement. It comes out of what the recipient \"""",
        """        "which is charged on the statement. It comes out of what the recipient \"""",
    ),
    (
        "the queue does not total the exchange rates again",
        "src/remittance_fx_optimizer/report.py",
        """    lines.append(f"  Cost of the exchange rates   {total_spread:,.2f}")""",
        """    lines.append(f"  Cost of the exchange rates   {0.0:,.2f}")""",
    ),
    (
        "the queue does not total the cost again",
        "src/remittance_fx_optimizer/report.py",
        """    lines.append(f"  Total cost to the customers  {total_cost:,.2f}")""",
        """    lines.append(f"  Total cost to the customers  {total_fees:,.2f}")""",
    ),
    (
        "the queue rows do not show the total cost again",
        "src/remittance_fx_optimizer/report.py",
        """                f"{result.chosen.total_cost:>9,.2f}  \"""",
        """                f"{result.chosen.fee:>9,.2f}  \"""",
    ),
    (
        "the alternatives table does not show the total cost again",
        "src/remittance_fx_optimizer/report.py",
        '            f"  {\'ROUTE\':<28}{\'FEE\':>9}{\'SPREAD\':>8}'
        '{\'TOTAL COST\':>11}  RECIPIENT GETS"',
        '            f"  {\'ROUTE\':<28}{\'FEE\':>9}{\'SPREAD\':>8}'
        '{\'\':>11}  RECIPIENT GETS"',
    ),
    # --- The spread shown is not the spread charged -----------------
    (
        "the report shows the route's spread instead of the one charged again",
        "src/remittance_fx_optimizer/report.py",
        """    lines.append(f"  Rate spread                 {chosen.fx_spread:.2%}")""",
        """    lines.append(f"  Rate spread                 {chosen.route.fx_spread:.2%}")""",
    ),
    (
        "the combined spread is never computed again",
        "src/remittance_fx_optimizer/routing.py",
        """    combined_spread = fx_quote.spread + route.fx_spread""",
        """    combined_spread = route.fx_spread""",
    ),
    # --- An unidentified recipient can be paid instantly ------------
    (
        "an unidentified recipient can be paid on a same-day route again",
        "src/remittance_fx_optimizer/routing.py",
        """    elif (
        not payment.recipient_identified
        and route.delivery_speed.needs_identified_recipient
    ):""",
        """    elif False:""",
    ),
    (
        "a same-day route does not need an identified recipient again",
        "src/remittance_fx_optimizer/model.py",
        """        return self is DeliverySpeed.SAME_DAY""",
        """        return False""",
    ),
    (
        "the rejection does not say the recipient is unidentified again",
        "src/remittance_fx_optimizer/routing.py",
        """            f"The route pays the recipient the same day, which needs a named "
            f"account, and the recipient has not been identified.\"""",
        """            f"The route cannot be used for this payment.\"""",
    ),
    # --- The report runs off the page -------------------------------
    (
        "the report runs off the page again",
        "src/remittance_fx_optimizer/report.py",
        """WIDTH = 78""",
        """WIDTH = 200""",
    ),
    (
        "a long route name pushes the page out again",
        "src/remittance_fx_optimizer/report.py",
        """    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…\"""",
        """    return text.ljust(width)""",
    ),
    (
        "a long reason runs off the page again",
        "src/remittance_fx_optimizer/report.py",
        """            lines += _wrap(
                f"{rejected.route.name}: {rejected.disqualification}", indent="    "
            )""",
        """            lines.append(f"    {rejected.route.name}: {rejected.disqualification}")""",
    ),
    (
        "a long note runs off the page again",
        "src/remittance_fx_optimizer/report.py",
        """        for note in result.notes:
            lines += _wrap(note, indent="  - ")""",
        """        for note in result.notes:
            lines.append(f"  - {note}")""",
    ),
]


def main() -> int:
    baseline_ok, output = run_suite(HERE)
    if not baseline_ok:
        print("baseline: suite FAILS - fix the suite before checking anything")
        print(output)
        return 1
    print("baseline: suite passes")

    uncaught = 0
    for name, relative, old, new in REVERTS:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "rfx"
            shutil.copytree(
                HERE,
                root,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
            )
            target = root / relative
            text = target.read_text()
            if old not in text:
                print(f"  BROKEN   {name} (the code to break is not there)")
                uncaught += 1
                continue
            target.write_text(text.replace(old, new, 1))

            still_passes, _ = run_suite(root)
            if still_passes:
                print(f"  NOT GUARDED  {name}")
                uncaught += 1
            else:
                print(f"  caught      {name}")

    print()
    if uncaught:
        print(f"{uncaught} defect(s) are not guarded by a test")
        return 1
    print("every defect found while building this is guarded by a test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
