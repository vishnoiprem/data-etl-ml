"""Prove that every defect found while building this is guarded by a test.

The way it works: take a copy of the source, break it in the way it
was broken when the defect was found, and run the test suite against
the broken copy. If the suite still passes, the defect is not guarded.

A revert that changes no behaviour passes the suite without guarding
anything, so every revert below has to change what the tool does.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run_suite(root: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-x"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, proc.stdout + proc.stderr


REVERTS: list[tuple[str, str, str, str]] = [
    (
        "the tax is not added to a quote that left it out again",
        "src/bid/engine.py",
        """    if not quote.tax_included:
        unit_price = unit_price * (Decimal("1") + quote.tax_rate)
        issues.append("quoted without tax")""",
        """    if False:
        unit_price = unit_price * (Decimal("1") + quote.tax_rate)
        issues.append("quoted without tax")""",
    ),
    (
        "the delivery is left out of the landed cost again",
        "src/bid/engine.py",
        """    landed_unit = _as_money(unit_price + delivery_per_unit)""",
        """    landed_unit = _as_money(unit_price)""",
    ),
    (
        "the cost of the payment terms is measured from day zero again",
        "src/bid/engine.py",
        """        * Decimal(quote.payment_days - policy.target_payment_days)
        / Decimal(365)""",
        """        * Decimal(quote.payment_days)
        / Decimal(365)""",
    ),
    (
        "a quote that arrives too late is not flagged again",
        "src/bid/engine.py",
        """        if arrives > requirement.needed_by:""",
        """        if False:""",
    ),
    (
        "the price is scored without reference to the cheapest quote again",
        "src/bid/engine.py",
        """    ratio = cost / cheapest
    return max(0.0, float((Decimal("1") - (ratio - Decimal("1"))) * Decimal("100")))""",
        """    return 100.0""",
    ),
    (
        "the lead time is not scored against the target again",
        "src/bid/engine.py",
        """    if quote.lead_time_days <= target:
        return 100.0""",
        """    if quote.lead_time_days <= target:
        return 100.0
    if False:""",
    ),
    (
        "the ranking is by price again",
        "src/bid/model.py",
        """            key=lambda q: (-q.total_score, q.total_landed_cost, q.supplier),""",
        """            key=lambda q: (q.total_landed_cost, q.supplier),""",
    ),
    (
        "the weights are not applied again",
        "src/bid/engine.py",
        """        total += scores[key] * weight""",
        """        total += scores[key]""",
    ),
    (
        "the incumbent is penalised for being the incumbent again",
        "src/bid/model.py",
        """        for quote in self.quotes:
            if quote.is_incumbent:
                return quote
        return None""",
        """        for quote in self.quotes:
            if quote.is_incumbent:
                quote.total_score -= 10.0
                return quote
        return None""",
    ),
    (
        "the saving is measured against the cheapest quote again",
        "src/bid/model.py",
        """        return current.total_landed_cost - best.total_landed_cost""",
        """        cheapest = self.cheapest
        if cheapest is None:
            return Decimal("0")
        return cheapest.total_landed_cost - best.total_landed_cost""",
    ),
    (
        "the scorecard is laid out with the suppliers across the top again",
        "src/bid/report.py",
        """        "  " + f"{_cell('SUPPLIER', 22)}" + "".join(f"{short:>7}" for _, short, _ in weights)
        + f"{'TOTAL':>8}\"""",
        """        "  " + f"{_cell('CRITERION', 22)}{'WEIGHT':>10}"
        + "".join(f"{_cell(q.supplier, 13):>13}" for q in comparison.ranked)
        + f"{'TOTAL':>8}\"""",
    ),
    (
        "the report is wider than the page again",
        "src/bid/report.py",
        """WIDTH = 78""",
        """WIDTH = 200""",
    ),
    (
        "the reasons the cheapest was not taken are left out again",
        "src/bid/report.py",
        """                f"The lowest price on its own is {cheapest.supplier} at "
                f"{_money(cheapest.total_landed_cost)}. It is not the "
                f"recommendation, because {_why_not_cheapest(comparison, cheapest)}",""",
        """                f"The lowest price on its own is {cheapest.supplier} at "
                f"{_money(cheapest.total_landed_cost)}. It is not the "
                f"recommendation.",""",
    ),
    (
        "the reason names the wrong thing again",
        "src/bid/report.py",
        """        gaps.append("is more reliable")""",
        """        gaps.append("is cheaper")""",
    ),
    (
        "the margin against the runner up is left out again",
        "src/bid/report.py",
        """    lines.extend(_margin(comparison, best))""",
        """    pass""",
    ),
    (
        "the margin does not say what the extra money costs again",
        "src/bid/report.py",
        """        money_text = f"{_money(money)} more\"""",
        """        money_text = "a different amount\"""",
    ),
    (
        "a narrow margin is not called narrow again",
        "src/bid/report.py",
        """    if points < 5.0:""",
        """    if False:""",
    ),
    (
        "the margin line runs off the edge of the page again",
        "src/bid/report.py",
        """    lines = _wrapped(
        f"That is {points:.1f} points ahead of {second.supplier}, \"""",
        """    lines = [
        f"    That is {points:.1f} points ahead of {second.supplier}, \"""",
    ),
    # --- The payment terms were counted twice, and the sign was wrong ---
    (
        "the buyer is paid to take cash early again",
        "src/bid/engine.py",
        """    financing_cost = _as_money(-min(credit, landed_unit * quantity))""",
        """    financing_cost = _as_money(min(credit, landed_unit * quantity))""",
    ),
    (
        "the payment terms are the wrong way round again",
        "src/bid/engine.py",
        """        * Decimal(quote.payment_days - policy.target_payment_days)""",
        """        * Decimal(policy.target_payment_days - quote.payment_days)""",
    ),
    (
        "the credit is not capped at the purchase again",
        "src/bid/engine.py",
        """    financing_cost = _as_money(-min(credit, landed_unit * quantity))""",
        """    financing_cost = _as_money(-credit)""",
    ),
    (
        "the payment terms are scored as well as priced again",
        "src/bid/engine.py",
        """    scores["lead time"] = _lead_time_score(quote, policy)""",
        """    scores["lead time"] = _lead_time_score(quote, policy)
    scores["payment terms"] = _terms_score(quote, policy)


def _terms_score(quote: Quote, policy: PurchasePolicy) -> float:
    target = policy.target_payment_days
    if target <= 0:
        return 100.0
    if quote.payment_days <= 0:
        return 0.0
    if quote.payment_days >= target:
        return 100.0
    return (quote.payment_days / target) * 100.0""",
    ),
    (
        "the payment terms score is weighted as well as priced again",
        "src/bid/engine.py",
        """        "price": policy.effective_price_weight,""",
        """        "price": policy.price_weight,
        "payment terms": policy.payment_terms_weight,""",
    ),
    (
        "the payment terms weight is not folded into the price again",
        "src/bid/model.py",
        """        return self.price_weight + self.payment_terms_weight""",
        """        return self.price_weight""",
    ),
    (
        "the delivery is spread over the supplier's quantity again",
        "src/bid/engine.py",
        """        _as_money(quote.delivery_cost / quantity)""",
        """        _as_money(quote.delivery_cost / quote.quantity)""",
    ),
    (
        "the price is scored against the goods cost rather than the landed cost again",
        "src/bid/engine.py",
        """        cheapest = min(q.total_landed_cost for q in normalised)""",
        """        cheapest = min(q.total_cost for q in normalised)""",
    ),
    # --- The report said things that were false ---------------------
    (
        "the report claims the payment day is the same again",
        "src/bid/report.py",
        """    lines.append("  and tax included.")""",
        """    lines.append("  tax included, and paid for on the same day.")""",
    ),
    (
        "the reason names the cheapest quote instead of the recommendation again",
        "src/bid/report.py",
        """    if len(gaps) == 1:
        return f"{best.supplier} {gaps[0]}."
    if len(gaps) == 2:
        return f"{best.supplier} {gaps[0]} and {gaps[1]}."
    return f"{best.supplier} {gaps[0]}, {gaps[1]} and {gaps[2]}." """.rstrip(),
        """    if len(gaps) == 1:
        return f"{gaps[0]}."
    if len(gaps) == 2:
        return f"{gaps[0]} and {gaps[1]}."
    return f"{gaps[0]}, {gaps[1]} and {gaps[2]}." """.rstrip(),
    ),
    (
        "the payment days are left off the comparison again",
        "src/bid/report.py",
        """            f"{quote.quote.payment_days:>6}\"""",
        """            f"{'':>6}\"""",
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
            root = Path(tmp) / "bid"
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
