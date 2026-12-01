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
        "the policy's address floor is never consulted",
        "src/kyc_risk_scorer/checks.py",
        "    threshold = policy.min_standard_address_quality\n"
        "    if not address.quality.is_at_least(threshold):",
        "    threshold = AddressQuality.SELF_DECLARED\n"
        "    if not address.quality.is_at_least(threshold):",
    ),
    (
        "the address floor is hardcoded instead of read from the policy",
        "src/kyc_risk_scorer/checks.py",
        "    threshold = policy.min_standard_address_quality\n",
        "    threshold = AddressQuality.STANDARD\n",
    ),
    (
        "the address floor is measured the wrong way round",
        "src/kyc_risk_scorer/model.py",
        "        return self.rank >= threshold.rank",
        "        return self.rank <= threshold.rank",
    ),
    (
        "the quality ranking is alphabetical rather than by strength",
        "src/kyc_risk_scorer/model.py",
        '            "self_declared": 0,\n'
        '            "thin": 1,\n'
        '            "standard": 2,\n'
        '            "corroborated": 3,',
        '            "corroborated": 0,\n'
        '            "standard": 1,\n'
        '            "thin": 2,\n'
        '            "self_declared": 3,',
    ),
    (
        "the quality ranking has a hole in it",
        "src/kyc_risk_scorer/model.py",
        '            "corroborated": 3,',
        '            "corroborated": 4,',
    ),
    (
        "the shortfall is not scaled by how far below the bar it is",
        "src/kyc_risk_scorer/checks.py",
        "    return ADDRESS_GAP_POINTS * gap",
        "    return ADDRESS_GAP_POINTS",
    ),
    (
        "the shortfall is charged the same whatever the gap is",
        "src/kyc_risk_scorer/checks.py",
        "        gap = threshold.rank - address.quality.rank\n",
        "        gap = 1\n",
    ),
    (
        "the address finding does not say what the policy wanted",
        "src/kyc_risk_scorer/checks.py",
        '                f"and the policy needs {threshold.value.replace(\'_\', \' \')} or better. "\n',
        '                f"and a better one is needed. "\n',
    ),
    (
        "the evidence score credits an address below the bar",
        "src/kyc_risk_scorer/pipeline.py",
        "        if quality.is_at_least(policy.min_standard_address_quality):\n"
        "            score += quality_points[quality.value]",
        "        score += quality_points[quality.value]",
    ),
    (
        "the evidence score ignores the policy's address floor",
        "src/kyc_risk_scorer/pipeline.py",
        "        if quality.is_at_least(policy.min_standard_address_quality):\n"
        "            score += quality_points[quality.value]",
        "        if quality.is_at_least(AddressQuality.SELF_DECLARED):\n"
        "            score += quality_points[quality.value]",
    ),
    (
        "the decision accepts a customer whose address is below the bar",
        "src/kyc_risk_scorer/pipeline.py",
        "    if customer.address is not None and not customer.address.quality.is_at_least(\n"
        "        policy.min_standard_address_quality\n"
        "    ):\n"
        "        return Decision.REFER",
        "    if False:\n"
        "        return Decision.REFER",
    ),
    (
        "the decision ignores the policy's address floor",
        "src/kyc_risk_scorer/pipeline.py",
        "    if customer.address is not None and not customer.address.quality.is_at_least(\n"
        "        policy.min_standard_address_quality\n"
        "    ):",
        "    if customer.address is not None and not customer.address.quality.is_at_least(\n"
        "        AddressQuality.SELF_DECLARED\n"
        "    ):",
    ),
    (
        "the action list does not ask for a proof of address",
        "src/kyc_risk_scorer/pipeline.py",
        '    if "ADDRESS_BELOW_STANDARD" in codes:\n'
        '        actions.append("Obtain a proof of address.")',
        '    if "ADDRESS_NEVER_HAPPENS" in codes:\n'
        '        actions.append("Obtain a proof of address.")',
    ),
    (
        "the outstanding list asks for a proof of address by hand",
        "src/kyc_risk_scorer/pipeline.py",
        "    if (\n"
        "        customer.address is not None\n"
        "        and not customer.address.quality.is_at_least(\n"
        "            policy.min_standard_address_quality\n"
        "        )\n"
        "    ):",
        "    if (\n"
        "        customer.address is not None\n"
        "        and customer.address.quality.value in (\n"
        '            "self_declared",\n'
        '            "thin",\n'
        "        )\n"
        "    ):",
    ),
    (
        "the policy does not accept a string for the address floor",
        "src/kyc_risk_scorer/model.py",
        "        object.__setattr__(\n"
        "            self,\n"
        '            "min_standard_address_quality",\n'
        "            AddressQuality(self.min_standard_address_quality),\n"
        "        )",
        "        pass",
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
        base = Path(tmp) / "kyc-risk-scorer"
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
