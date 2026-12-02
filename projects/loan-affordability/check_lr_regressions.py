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
    (
        "the mortgage ignores the lender's own dti limit",
        "src/loan_affordability/calculate.py",
        "    if product is ProductType.MORTGAGE and policy.max_mortgage_dti is not None:\n"
        "        lender_limit = policy.max_mortgage_dti\n"
        "    else:\n"
        "        lender_limit = policy.max_dti\n"
        "\n"
        "    return min(lender_limit, PRODUCT_DTI_CEILINGS[product])",
        "    if product is ProductType.MORTGAGE:\n"
        "        return PRODUCT_DTI_CEILINGS[ProductType.MORTGAGE]\n"
        "\n"
        "    return min(policy.max_dti, PRODUCT_DTI_CEILINGS[product])",
    ),
    (
        "the mortgage ceiling ignores the lender's raised mortgage limit",
        "src/loan_affordability/calculate.py",
        "    if product is ProductType.MORTGAGE and policy.max_mortgage_dti is not None:\n"
        "        lender_limit = policy.max_mortgage_dti\n"
        "    else:\n"
        "        lender_limit = policy.max_dti",
        "    if product is ProductType.MORTGAGE and policy.max_mortgage_dti is not None:\n"
        "        lender_limit = policy.max_dti\n"
        "    else:\n"
        "        lender_limit = policy.max_dti",
    ),
    (
        "the product ceiling no longer caps the lender's limit",
        "src/loan_affordability/calculate.py",
        "    return min(lender_limit, PRODUCT_DTI_CEILINGS[product])",
        "    return lender_limit",
    ),
    (
        "the repayment rule uses a hardcoded ceiling instead of the product's",
        "src/loan_affordability/pipeline.py",
        "    ratio = repayment_to_income(application, policy)\n"
        "    ceiling = dti_ceiling_for(application, policy)",
        "    ratio = repayment_to_income(application, policy)\n"
        "    ceiling = 0.35",
    ),
    (
        "the term and debt rule uses the policy limit instead of the product's",
        "src/loan_affordability/pipeline.py",
        "    passed = total_debt_to_income(application, policy) <= dti_ceiling_for(\n"
        "        application, policy\n"
        "    )",
        "    passed = total_debt_to_income(application, policy) <= policy.max_dti",
    ),
    (
        "the security rule measures against the lender's limit like the dti rule",
        "src/loan_affordability/pipeline.py",
        "    security = unsecured_or_secured(application)\n"
        "    band = security_band_for(application, policy)",
        "    security = unsecured_or_secured(application)\n"
        "    band = dti_ceiling_for(application, policy)",
    ),
    (
        "an unsecured loan is not held to a tighter band",
        "src/loan_affordability/calculate.py",
        "    if unsecured_or_secured(application) == \"unsecured\":\n"
        "        band *= policy.unsecured_share",
        "    if False:\n"
        "        band *= policy.unsecured_share",
    ),
    (
        "the unsecured band is not a policy decision",
        "src/loan_affordability/calculate.py",
        "        band *= policy.unsecured_share",
        "        band *= 0.90",
    ),
    (
        "the six-month track record is compared in years",
        "src/loan_affordability/calculate.py",
        "        income.years_in_role * 12 < MINIMUM_VARIABLE_MONTHS_IN_ROLE",
        "        income.years_in_role < MINIMUM_VARIABLE_MONTHS_IN_ROLE",
    ),
    (
        "the zero-income sentinel is 1.0, which is inside every ceiling",
        "src/loan_affordability/calculate.py",
        "NO_CREDITED_INCOME_RATIO: float = 99.0",
        "NO_CREDITED_INCOME_RATIO: float = 1.0",
    ),
    (
        "the income multiple is applied as a floor instead of a ceiling",
        "src/loan_affordability/pipeline.py",
        "    passed = income_multiple <= multiple",
        "    passed = income_multiple >= multiple",
    ),
    (
        "the loan to income ceiling is applied to a mortgage",
        "src/loan_affordability/calculate.py",
        "    if is_mortgage:\n"
        "        # A mortgage is capped against the property, not the income.\n"
        "        # The loan-to-income ceiling does not apply to a house.\n"
        "        if application.property_value > 0:\n"
        "            candidates.append(application.property_value * 0.95)\n"
        "    elif credited > 0:\n"
        "        # The LTI ceiling caps the principal directly too.\n"
        "        lti_cap = credited * 12 * policy.max_lti\n"
        "        candidates.append(lti_cap)",
        "    if credited > 0:\n"
        "        lti_cap = credited * 12 * policy.max_lti\n"
        "        candidates.append(lti_cap)\n"
        "    if is_mortgage:\n"
        "        if application.property_value > 0:\n"
        "            candidates.append(application.property_value * 0.95)",
    ),
    (
        "a negative dti headroom is skipped instead of stopping the loan",
        "src/loan_affordability/calculate.py",
        "        if headroom <= 0:\n"
        "            # The existing commitments already use up the whole DTI\n"
        "            # allowance, so no new loan is affordable at all. The old\n"
        "            # code skipped a negative headroom, which let the\n"
        "            # disposable-income candidate stand and reported a loan\n"
        "            # the borrower could not service.\n"
        "            return 0.0\n"
        "        candidates.append(_principal_from_payment(headroom))",
        "        if headroom > 0:\n"
        "            candidates.append(_principal_from_payment(headroom))",
    ),
    (
        "the savings rule divides by the monthly essentials",
        "src/loan_affordability/pipeline.py",
        "    required = essentials * policy.min_savings_months",
        "    required = policy.min_savings_months",
    ),
    (
        "a settled debt is read as a defaulted one",
        "src/loan_affordability/model.py",
        "    months_remaining: int = -1",
        "    months_remaining: int = 0",
    ),
    (
        "the bonus is credited at full rate once the role is long enough",
        "src/loan_affordability/calculate.py",
        "        if income.years_in_role < MINIMUM_BONUS_YEARS_IN_ROLE:\n"
        "            factor = min(factor, 0.25)",
        "        if False:\n"
        "            factor = min(factor, 0.25)",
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
        base = Path(tmp) / "loan-affordability"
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
