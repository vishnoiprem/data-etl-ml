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
