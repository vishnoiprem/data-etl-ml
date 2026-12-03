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

Run it with: python3 check_qd_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "qdef"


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
        "the cost of a defect does not depend on what happened to it",
        "engine.py",
        block(
            "    if defect.disposition is Disposition.SCRAP:",
            "        return defect.defective_value",
        ),
        "    return defect.defective_value\n",
    ),
    (
        "the report does not say the figure is understated when the margin is unknown",
        "report.py",
        block(
            "    if not quality.policy.knows_margin:",
            '        lines.append("")',
            '        lines.append("    THE MARGIN IS NOT KNOWN, so this figure is understated:")',
            '        lines.append("    a reworked unit also loses the margin it will never see.")',
        ),
        "    pass\n",
    ),
    (
        "a policy without a margin is treated as having a margin of zero",
        "model.py",
        "        return self.margin is not None",
        "        return True\n",
    ),
    (
        "a returned unit loses the value of the goods as well as the freight",
        "engine.py",
        block(
            "    if defect.disposition is Disposition.RETURN:",
            "        cost = defect.quantity * policy.return_freight",
        ),
        block(
            "    if defect.disposition is Disposition.RETURN:",
            "        cost = defect.quantity * policy.return_freight",
            "        cost += defect.defective_value",
        ),
    ),
    (
        "a claim does not cost the replacement goods",
        "engine.py",
        "        return defect.defective_value + defect.quantity * policy.callout_cost",
        "        return defect.quantity * policy.callout_cost",
    ),
    (
        "an escape is counted as a record rather than as units",
        "engine.py",
        "    escapes = sum(d.quantity for d in defects if d.is_customer_fault)",
        "    escapes = sum(1 for d in defects if d.is_customer_fault)",
    ),
    (
        "a supplier is judged on the defects the business caused itself",
        "engine.py",
        block(
            "    outcome = outcome_for(",
            "        supplier_fault_value_rate, supplier_fault_cost, escapes, total_cost",
            "    )",
        ),
        block(
            "    outcome = outcome_for(",
            "        defect_value_rate, total_cost, escapes, total_cost",
            "    )",
        ),
    ),
    (
        "a supplier who is not at fault is put on the list of worth fixing",
        "model.py",
        block(
            "                if q.outcome in (Outcome.FIX, Outcome.REPLACE)",
            "                and q.supplier_fault_cost > 0",
        ),
        "                if q.outcome in (Outcome.FIX, Outcome.REPLACE)\n",
    ),
    (
        "the inspection is put on the supplier's bill",
        "engine.py",
        block(
            "    supplier_fault_cost = (",
            "        defect_costs_of(supplier_defects, policy)",
            "        + supplier_fault_holding_of(defects, policy)",
            "    )",
        ),
        block(
            "    supplier_fault_cost = (",
            "        defect_costs_of(supplier_defects, policy)",
            "        + supplier_fault_holding_of(defects, policy)",
            "        + inspection_cost",
            "    )",
        ),
    ),
    (
        "the money tied up in the business's own scrap is nobody's fault",
        "engine.py",
        block(
            "    own_fault_cost = (",
            "        defect_costs_of([d for d in defects if not d.is_supplier_fault], policy)",
            "        + own_fault_holding_of(defects, policy)",
            "    )",
        ),
        block(
            "    own_fault_cost = defect_costs_of(",
            "        [d for d in defects if not d.is_supplier_fault], policy",
            "    )",
        ),
    ),
    (
        "the share of the cost is diluted by the inspection",
        "model.py",
        block(
            "        if self.attributable_bill <= 0:",
            "            return 0.0",
            "        return self.supplier_fault_cost / self.attributable_bill",
        ),
        block(
            "        if self.total_cost <= 0:",
            "            return 0.0",
            "        return self.supplier_fault_cost / self.total_cost",
        ),
    ),
    (
        "the share of the cost is diluted by the inspection at the book level",
        "model.py",
        block(
            "        if self.total_attributable_bill <= 0:",
            "            return 0.0",
            "        return self.own_fault_cost / self.total_attributable_bill",
        ),
        block(
            "        if self.total_cost <= 0:",
            "            return 0.0",
            "        return self.own_fault_cost / self.total_cost",
        ),
    ),
    (
        "the holding on the scrap is not in the denominator of the share",
        "model.py",
        "        return self.defect_bill + self.holding_cost",
        "        return self.defect_bill",
    ),
    (
        "the supplier with an escape is not ranked first",
        "model.py",
        "            key=lambda q: (q.escapes > 0, q.total_cost),",
        "            key=lambda q: (q.total_cost,),",
    ),
    (
        "the cost of money is charged on goods that will be sold again",
        "engine.py",
        block(
            "    return sum(",
            "        d.defective_value",
            "        for d in defects",
            "        if d.disposition in (Disposition.SCRAP, Disposition.CLAIM)",
            "    )",
        ),
        "    return sum(d.defective_value for d in defects)\n",
    ),
    (
        "the report does not say which rate decided the verdict",
        "report.py",
        block(
            "    lines.append(",
            '        f"    {_percent(quality.supplier_fault_value_rate)} of the money was "',
            '        f"defective AND the supplier\'s fault, and that is what decided it"',
            "    )",
        ),
        "    pass\n",
    ),
    (
        "the report does not say whose fault the cost is",
        "report.py",
        '    lines.append("  WHOSE FAULT")',
        '    lines.append("  SOMETHING ELSE")',
    ),
    (
        "the report does not show the inspection as nobody's fault",
        "report.py",
        '    lines.append(f"    nobody\'s: the cost of looking    '
        '{_money(quality.unattributed_cost)}")',
        '    lines.append(f"    nobody\'s: the cost of looking    0.00")',
    ),
    (
        "the report does not have a section for the business's own doing",
        "report.py",
        '        lines.append("  THE BUSINESS\'S OWN DOING")',
        '        lines.append("  NOTHING TO SEE HERE")',
    ),
    (
        "the report does not have a section for the cost that belongs to nobody",
        "report.py",
        '        lines.append("  NOBODY\'S FAULT")',
        '        lines.append("  NOT A SECTION")',
    ),
    (
        "the report does not rank the table",
        "report.py",
        "    for quality in _ranked(plan):",
        "    for quality in plan.qualities:",
    ),
    (
        "the report does not say how many units reached customers",
        "report.py",
        '    lines.append(f"  {plan.total_escapes} units reached customers")',
        '    lines.append("  some defects reached customers")',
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
            target = work / "src" / "qdef" / filename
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
