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
        "the security threshold in the policy is never read",
        "src/credit_scoring_model/scoring.py",
        "    if grade.requires_security_above(policy.security_required_above):\n"
        "        return RiskBand.ACCEPT_WITH_CONDITIONS",
        "    if grade.requires_security:\n"
        "        return RiskBand.ACCEPT_WITH_CONDITIONS",
    ),
    (
        "the security threshold is hardcoded instead of read from the policy",
        "src/credit_scoring_model/scoring.py",
        "    if grade.requires_security_above(policy.security_required_above):\n"
        "        return RiskBand.ACCEPT_WITH_CONDITIONS",
        "    if grade.requires_security_above(RiskGrade.D):\n"
        "        return RiskBand.ACCEPT_WITH_CONDITIONS",
    ),
    (
        "the security condition ignores the policy threshold",
        "src/credit_scoring_model/scoring.py",
        "    if grade.requires_security_above(policy.security_required_above):\n"
        "        if borrower.is_sole_trader:",
        "    if grade.requires_security:\n"
        "        if borrower.is_sole_trader:",
    ),
    (
        "the secured advance rate ignores the policy threshold",
        "src/credit_scoring_model/scoring.py",
        "    if grade.requires_security_above(policy.security_required_above):\n"
        "        secured_rate = policy.max_advance_rate * 0.6",
        "    if grade.requires_security:\n"
        "        secured_rate = policy.max_advance_rate * 0.6",
    ),
    (
        "the security threshold is measured the wrong way round",
        "src/credit_scoring_model/model.py",
        "        return self.rank >= threshold.rank",
        "        return self.rank <= threshold.rank",
    ),
    (
        "the repayment ceiling is never applied",
        "src/credit_scoring_model/scoring.py",
        "            exposure_headroom,\n"
        "            asset_ceiling,\n"
        "            repayment_ceiling,\n"
        "        ),",
        "            exposure_headroom,\n"
        "            asset_ceiling,\n"
        "        ),",
    ),
    (
        "the repayment ceiling ignores the term",
        "src/credit_scoring_model/scoring.py",
        "    years = borrower.requested_term_months / 12.0",
        "    years = 5.0",
    ),
    (
        "the repayment ratio is hardcoded instead of read from the policy",
        "src/credit_scoring_model/scoring.py",
        "    annual_repayments_allowed = financials.revenue * policy.max_repayment_ratio",
        "    annual_repayments_allowed = financials.revenue * 0.35",
    ),
    (
        "the repayment ceiling is not scaled by the years",
        "src/credit_scoring_model/scoring.py",
        "    return annual_repayments_allowed * years",
        "    return annual_repayments_allowed",
    ),
    (
        "the minimum bin share is never applied",
        "src/credit_scoring_model/psi.py",
        "    baseline_bins, current_bins = _merge_unreliable(\n"
        "        baseline_bins, current_bins, policy.min_bin_share\n"
        "    )",
        "    baseline_bins, current_bins = _merge_unreliable(\n"
        "        baseline_bins, current_bins, 0.0\n"
        "    )",
    ),
    (
        "the minimum bin share is hardcoded instead of read from the policy",
        "src/credit_scoring_model/psi.py",
        "        baseline_bins, current_bins, policy.min_bin_share\n",
        "        baseline_bins, current_bins, 0.01\n",
    ),
    (
        "a bin below the minimum share is measured rather than merged",
        "src/credit_scoring_model/psi.py",
        "    unreliable = [\n"
        "        baseline_share <= floor or current_share <= floor\n"
        "        for baseline_share, current_share in zip(\n"
        "            (share for _, _, share in baseline),\n"
        "            (share for _, _, share in current),\n"
        "        )\n"
        "    ]",
        "    unreliable = [\n"
        "        baseline_share <= 0.0 or current_share <= 0.0\n"
        "        for baseline_share, current_share in zip(\n"
        "            (share for _, _, share in baseline),\n"
        "            (share for _, _, share in current),\n"
        "        )\n"
        "    ]",
    ),
    (
        "the merge is not symmetric between the two populations",
        "src/credit_scoring_model/psi.py",
        "    unreliable = [\n"
        "        baseline_share <= floor or current_share <= floor\n"
        "        for baseline_share, current_share in zip(\n"
        "            (share for _, _, share in baseline),\n"
        "            (share for _, _, share in current),\n"
        "        )\n"
        "    ]",
        "    unreliable = [\n"
        "        baseline_share <= floor\n"
        "        for baseline_share, _, _ in baseline\n"
        "    ]",
    ),
    (
        "a trailing unreliable bin is left without a partner",
        "src/credit_scoring_model/psi.py",
        "        if index - 1 >= 0 and partner[index - 1] is None:",
        "        if False and index - 1 >= 0:",
    ),
    (
        "the stable threshold is hardcoded instead of read from the policy",
        "src/credit_scoring_model/psi.py",
        "        if psi < self.stable_below:\n"
        "            return StabilityBand.STABLE",
        "        if psi < 0.10:\n"
        "            return StabilityBand.STABLE",
    ),
    (
        "the significant threshold is hardcoded instead of read from the policy",
        "src/credit_scoring_model/psi.py",
        "        if psi < self.significant_above:\n"
        "            return StabilityBand.MODERATE",
        "        if psi < 0.25:\n"
        "            return StabilityBand.MODERATE",
    ),
    (
        "the bands are not read from the policy at all",
        "src/credit_scoring_model/psi.py",
        "    def band_for(self, psi: float) -> str:\n"
        "        \"\"\"The band a PSI falls into.\"\"\"",
        "    def band_for(self, psi: float) -> str:\n"
        "        \"\"\"The band a PSI falls into.\"\"\"\n"
        "        if psi < 0.10:\n"
        "            return StabilityBand.STABLE\n"
        "        if psi < 0.25:\n"
        "            return StabilityBand.MODERATE\n"
        "        return StabilityBand.SIGNIFICANT\n"
        "        if psi < self.stable_below:",
    ),
    (
        "the policy does not check that its thresholds are ordered",
        "src/credit_scoring_model/psi.py",
        "        if self.significant_above <= self.stable_below:\n"
        "            raise ValueError(\n"
        "                \"the significant threshold must be above the stable threshold\"\n"
        "            )",
        "        pass",
    ),
    (
        "the policy does not check the minimum bin share",
        "src/credit_scoring_model/psi.py",
        "        if not 0.0 < self.min_bin_share < 1.0:\n"
        "            raise ValueError(\n"
        "                \"the minimum bin share must be greater than 0 and less than 1\"\n"
        "            )",
        "        pass",
    ),
    (
        "the policy does not check that there are enough bins",
        "src/credit_scoring_model/psi.py",
        "        if self.bins < 2:\n"
        "            raise ValueError(\"there must be at least two bins\")",
        "        pass",
    ),
    (
        "the score is not the sum of the factor points",
        "src/credit_scoring_model/scoring.py",
        "    return sum(f.points for f in factors)",
        "    return sum(f.points for f in factors) - 10",
    ),
    (
        "the decline threshold is hardcoded instead of read from the policy",
        "src/credit_scoring_model/scoring.py",
        "    elif score < policy.decline_score:\n"
        "        conditions = [\n"
        "            f\"The score of {score} is below the {policy.decline_score} the \"",
        "    elif score < 180:\n"
        "        conditions = [\n"
        "            f\"The score of {score} is below the 180 the \"",
    ),
    (
        "the decline threshold does not change the reason given",
        "src/credit_scoring_model/scoring.py",
        "    elif score < policy.decline_score:\n"
        "        conditions = [\n"
        "            f\"The score of {score} is below the {policy.decline_score} the \"",
        "    elif False:\n"
        "        conditions = [\n"
        "            f\"The score of {score} is below the {policy.decline_score} the \"",
    ),
    (
        "the referral threshold is not applied",
        "src/credit_scoring_model/scoring.py",
        "    if score < policy.refer_score:\n"
        "        return RiskBand.REFER",
        "    if False:\n"
        "        return RiskBand.REFER",
    ),
    (
        "the exposure cap ignores what the bank is already owed",
        "src/credit_scoring_model/scoring.py",
        "    exposure_headroom = max(\n"
        "        0.0,\n"
        "        financials.revenue * policy.max_exposure_multiple\n"
        "        - borrower.existing_bank_exposure,\n"
        "    )",
        "    exposure_headroom = max(\n"
        "        0.0,\n"
        "        financials.revenue * policy.max_exposure_multiple,\n"
        "    )",
    ),
    (
        "the advance rate is hardcoded instead of read from the policy",
        "src/credit_scoring_model/scoring.py",
        "    turnover_ceiling = financials.revenue * policy.max_advance_rate",
        "    turnover_ceiling = financials.revenue * 0.25",
    ),
    (
        "the sector is listed as a reason for the score",
        "src/credit_scoring_model/scoring.py",
        "    weak = [f for f in factors if f.points <= 45 and f.factor != \"sector\"]",
        "    weak = [f for f in factors if f.points <= 45]",
    ),
    (
        "the book is not ordered by what needs attention first",
        "src/credit_scoring_model/report.py",
        "    ordered = sorted(results, key=lambda r: (order[r.band], r.score))",
        "    ordered = sorted(results, key=lambda r: (r.score, r.company_id))",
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
        base = Path(tmp) / "credit-scoring-model"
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
