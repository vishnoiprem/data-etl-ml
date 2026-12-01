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


REVERTS: list[tuple[str, str, str]] = [
    (
        "a duplicated invoice is reported as unpaid again",
        "src/audit/engine.py",
        """        if invoice.number in duplicated_invoices:
            continue
""",
        "",
    ),
    (
        "the invoiced total counts the surviving list again",
        "src/audit/model.py",
        """        return sum(i.amount for i in self.invoices)""",
        """        return sum(i.amount for i in self.invoices if i.number not in self.paid_numbers)""",
    ),
    (
        "the paid total counts the surviving list again",
        "src/audit/model.py",
        """        return sum(p.amount for p in self.payments)""",
        """        return sum(p.amount for p in self.payments if p.reference not in self.paid_refs)""",
    ),
    (
        "a reference claims an invoice belonging to another supplier again",
        "src/audit/engine.py",
        """    return payment.supplier.name == invoice.supplier.name""",
        """    return True""",
    ),
    (
        "a duplicate pair is matched to two invoices again",
        "src/audit/engine.py",
        """    unmatched_payments = [
        p for p in payments if id(p) not in duplicate_payments
    ]""",
        """    unmatched_payments = list(payments)""",
    ),
    (
        "the duplicate window is ignored again",
        "src/audit/engine.py",
        """                abs((first.paid_on - second.paid_on).days) <= policy.duplicate_window_days""",
        """                True""",
    ),
    (
        "a reversed duplicate is not worth chasing first again",
        "src/audit/engine.py",
        """        reversible = 1 if (finding.payments and finding.payments[0].method.is_reversible) else 0""",
        """        reversible = 0""",
    ),
    (
        "a finding below the threshold is not put last again",
        "src/audit/engine.py",
        """        return (-int(finding.amount >= policy.minimum_amount), -reversible, -finding.amount)""",
        """        return (-reversible, -finding.amount)""",
    ),
    (
        "a disputed invoice is reported as unpaid again",
        "src/audit/engine.py",
        """        if invoice.disputed:
            continue
""",
        "",
    ),
    (
        "an invoice too old to chase is reported as unpaid again",
        "src/audit/engine.py",
        """        if age > policy.write_off_days:
            continue
""",
        "",
    ),
    (
        "a card payment is treated as irreversible again",
        "src/audit/model.py",
        """        return self is PaymentMethod.CARD""",
        """        return False""",
    ),
    (
        "a short payment is not treated as a break again",
        "src/audit/model.py",
        """        return self in (MatchStatus.SHORT, MatchStatus.OVERPAID)""",
        """        return self is MatchStatus.OVERPAID""",
    ),
    (
        "the recoverable total counts the lost duplicates as well again",
        "src/audit/model.py",
        """            if f.kind == "duplicate payment" and f.payments and f.payments[0].method.is_reversible""",
        """            if f.kind == "duplicate payment\"""",
    ),
    (
        "the report is wider than the page again",
        "src/audit/report.py",
        """WIDTH = 78""",
        """WIDTH = 200""",
    ),
    (
        "the recoverable and the lost money are added together again",
        "src/audit/report.py",
        """        ("CAN BE RECOVERED", result.recoverable),
        ("HAS GONE, TO BE WRITTEN OFF", result.unrecoverable),""",
        """        ("MONEY AT STAKE", result.recoverable + result.unrecoverable),""",
    ),
    (
        "the money owed to suppliers is called money at stake again",
        "src/audit/report.py",
        """        ("OWED TO SUPPLIERS", by_kind.get("short payment", 0.0) + by_kind.get("unpaid invoice", 0.0)),""",
        """        ("MONEY AT STAKE", by_kind.get("short payment", 0.0) + by_kind.get("unpaid invoice", 0.0)),""",
    ),
    (
        "a figure that came out at zero is shown again",
        "src/audit/report.py",
        """    return [(label, amount) for label, amount in lines if amount > 0]""",
        """    return lines""",
    ),
    (
        "the cost of cash is never read",
        "src/audit/engine.py",
        """            * policy.cost_of_cash
            * (window / DAYS_IN_YEAR)""",
        """            * 0.10
            * (window / DAYS_IN_YEAR)""",
    ),
    (
        "the cost of cash is hardcoded instead of read from the policy",
        "src/audit/engine.py",
        """            * policy.cost_of_cash
            * (window / DAYS_IN_YEAR)""",
        """            * 0.05
            * (window / DAYS_IN_YEAR)""",
    ),
    (
        "the early payment days are never read",
        "src/audit/engine.py",
        """            * (window / DAYS_IN_YEAR)""",
        """            * (30.0 / DAYS_IN_YEAR)""",
    ),
    (
        "the early payment discount is never read",
        "src/audit/engine.py",
        """        discount = invoice.amount * invoice.early_payment_discount""",
        # A rate no fixture uses, so the discount the test set is
        # replaced by a different one and the test has to notice.
        """        discount = invoice.amount * 0.07""",
    ),
    (
        "the cost of the cash is charged over a year instead of the window",
        "src/audit/engine.py",
        """            * (window / DAYS_IN_YEAR)""",
        """            * 1.0""",
    ),
    (
        "the days in a year are wrong",
        "src/audit/engine.py",
        """DAYS_IN_YEAR = 365.0""",
        """DAYS_IN_YEAR = 360.0""",
    ),
    (
        "the discount and the cost are not compared",
        "src/audit/engine.py",
        """                net=discount - cost_of_early,""",
        """                net=discount,""",
    ),
    (
        "the net is always positive so every discount looks worth taking",
        "src/audit/model.py",
        """        \"\"\"Whether paying this invoice early makes the merchant better off.\"\"\"
        return self.net > 0""",
        """        \"\"\"Whether paying this invoice early makes the merchant better off.\"\"\"
        return True""",
    ),
    (
        "an invoice with no discount offer is given a decision",
        "src/audit/engine.py",
        """        if invoice.early_payment_discount <= 0:
            continue""",
        """        pass""",
    ),
    (
        "an offer of no days is given a decision",
        "src/audit/engine.py",
        """        window = invoice.early_payment_window(as_of)
        if window <= 0:
            # The offer is gone, but the merchant was sent it and
            # will go looking for it. Saying that it closed, and
            # when, is more useful than leaving it out.
            closed.append(
                ClosedOffer(
                    invoice=invoice,
                    discount=invoice.amount * invoice.early_payment_discount,
                    closed_on=invoice.early_payment_date(),
                )
            )
            continue\n""",
        """        window = invoice.early_payment_window(as_of)
        if window < 0:
            # The offer is gone, but the merchant was sent it and
            # will go looking for it. Saying that it closed, and
            # when, is more useful than leaving it out.
            closed.append(
                ClosedOffer(
                    invoice=invoice,
                    discount=invoice.amount * invoice.early_payment_discount,
                    closed_on=invoice.early_payment_date(),
                )
            )
            continue\n""",
    ),
    (
        "a disputed invoice is offered for early payment",
        "src/audit/engine.py",
        """        if invoice.disputed:
            continue""",
        """        pass""",
    ),
    (
        "an invoice written off is offered for early payment",
        "src/audit/engine.py",
        """        if age > policy.write_off_days:
            continue""",
        """        pass""",
    ),
    (
        "the decisions are not ordered worth taking first",
        "src/audit/engine.py",
        """    decisions.sort(key=lambda d: (-d.net, d.invoice.due_on, d.invoice.number))""",
        """    decisions.sort(key=lambda d: (d.invoice.number,))""",
    ),
    (
        "the report does not say which discount is worth taking",
        "src/audit/report.py",
        """        verdict = "take it" if decision.is_worth_it else "leave it"\n""",
        """        verdict = ""\n""",
    ),
    (
        "the report does not show the ones that are not worth taking",
        "src/audit/report.py",
        """    for decision in decisions:
        verdict = "take it" if decision.is_worth_it else "leave it"\n""",
        """    for decision in [d for d in decisions if d.is_worth_it]:
        verdict = "take it"\n""",
    ),
    (
        "an offer that has closed is still offered for early payment",
        "src/audit/engine.py",
        """        window = invoice.early_payment_window(as_of)
        if window <= 0:
            # The offer is gone, but the merchant was sent it and
            # will go looking for it. Saying that it closed, and
            # when, is more useful than leaving it out.
            closed.append(
                ClosedOffer(
                    invoice=invoice,
                    discount=invoice.amount * invoice.early_payment_discount,
                    closed_on=invoice.early_payment_date(),
                )
            )
            continue\n""",
        """        window = invoice.early_payment_days\n""",
    ),
    (
        "the offer is never checked against the due date",
        "src/audit/engine.py",
        """        window = invoice.early_payment_window(as_of)\n""",
        """        window = invoice.early_payment_days\n""",
    ),
    (
        "the last day to pay early is not the due date less the window",
        "src/audit/model.py",
        """        return self.due_on - timedelta(days=self.early_payment_days)\n""",
        """        return self.due_on\n""",
    ),
    (
        "the offer is never closed",
        "src/audit/model.py",
        """        if self.early_payment_date() <= as_of:
            return 0\n""",
        """        pass\n""",
    ),
    (
        "the cost of the cash is charged over the days to the due date",
        "src/audit/engine.py",
        """            * (window / DAYS_IN_YEAR)""",
        """            * (30.0 / DAYS_IN_YEAR)""",
    ),
    (
        "a closed offer is not kept at all",
        "src/audit/engine.py",
        """            closed.append(
                ClosedOffer(
                    invoice=invoice,
                    discount=invoice.amount * invoice.early_payment_discount,
                    closed_on=invoice.early_payment_date(),
                )
            )\n""",
        """            pass\n""",
    ),
    (
        "a closed offer does not say what it was worth",
        "src/audit/engine.py",
        """                    discount=invoice.amount * invoice.early_payment_discount,""",
        """                    discount=0.0,""",
    ),
    (
        "a closed offer does not say when it closed",
        "src/audit/engine.py",
        """                    closed_on=invoice.early_payment_date(),""",
        """                    closed_on=invoice.due_on,""",
    ),
    (
        "the closed offers are not sorted",
        "src/audit/engine.py",
        """    closed.sort(key=lambda c: (c.closed_on, c.invoice.number))\n""",
        """    pass\n""",
    ),
    (
        "the report does not show the closed offers",
        "src/audit/report.py",
        """    if result.closed:\n""",
        """    if False:\n""",
    ),
    (
        "the report does not say how much the closed offers were worth",
        "src/audit/report.py",
        """            f\"  {'DISCOUNT MISSED':<56}\"
            f\"{_money(sum(o.discount for o in result.closed)):>20}\"""",
        """            f\"  {'DISCOUNT MISSED':<56}\"
            f\"{_money(0.0):>20}\"""",
    ),
    (
        "the worth taking list is not a view on the decisions",
        "src/audit/model.py",
        """        return [d for d in self.decisions if d.is_worth_it]""",
        """        return []""",
    ),
    (
        "the not worth taking list is not a view on the decisions",
        "src/audit/model.py",
        """        return [d for d in self.decisions if not d.is_worth_it]""",
        """        return []""",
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
            root = Path(tmp) / "audit"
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
