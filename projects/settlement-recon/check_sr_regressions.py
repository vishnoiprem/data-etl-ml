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
        "the match rate counts a date mismatch record twice",
        "src/settlement_recon/model.py",
        "        total = self.total_scheme_records\n        if total == 0:\n            return 1.0\n        return len(self.matches) / total",
        "        total = len(self.matches) + len(\n"
        "            [b for b in self.breaks if b.scheme_record is not None]\n"
        "        )\n"
        "        if total == 0:\n            return 1.0\n        return len(self.matches) / total",
    ),
    (
        "the scheme record count counts every break as a new record",
        "src/settlement_recon/model.py",
        "        seen: set[str] = set()\n"
        "        for match in self.matches:\n"
        "            seen.add(match.scheme_record.record_id)\n"
        "        for difference in self.breaks:\n"
        "            if difference.scheme_record is not None:\n"
        "                seen.add(difference.scheme_record.record_id)\n"
        "        return len(seen)",
        "        seen: set[str] = set()\n"
        "        for match in self.matches:\n"
        "            seen.add(match.scheme_record.record_id)\n"
        "        for difference in self.breaks:\n"
        "            if difference.scheme_record is not None:\n"
        "                seen.add(difference.scheme_record.record_id)\n"
        "        return len(self.matches) + len(self.breaks)",
    ),
    (
        "the headline prints the length of the scheme list rather than the records covered",
        "src/settlement_recon/report.py",
        "    lines.append(f\"    Scheme records        {scheme_count:>16}\")",
        "    lines.append(f\"    Scheme records        {len(scheme_records):>16}\")",
    ),
    (
        "the headline prints the length of the ledger list rather than the entries covered",
        "src/settlement_recon/report.py",
        "    lines.append(f\"    Ledger entries        {ledger_count:>16}\")",
        "    lines.append(f\"    Ledger entries        {len(ledger_entries):>16}\")",
    ),
    (
        "the break is dated by the run date rather than by the transaction",
        "src/settlement_recon/engine.py",
        "                detected_on=scheme.transaction_date,\n"
        "                note=\"The scheme settled this and the ledger has no record of it.\",",
        "                detected_on=date.today(),\n"
        "                note=\"The scheme settled this and the ledger has no record of it.\",",
    ),
    (
        "the ledger side of a break is dated by the run date",
        "src/settlement_recon/engine.py",
        "                detected_on=entry.posting_date,\n"
        "                note=\"The ledger has this and the scheme has settled nothing.\",",
        "                detected_on=date.today(),\n"
        "                note=\"The ledger has this and the scheme has settled nothing.\",",
    ),
    (
        "a sale the scheme has not paid is worth nothing at risk",
        "src/settlement_recon/model.py",
        "            if record.transaction_type.is_credit:\n"
        "                return record.amount\n"
        "            return 0.0",
        "            return 0.0",
    ),
    (
        "a sale the ledger has and the scheme has not settled is worth nothing at risk",
        "src/settlement_recon/model.py",
        "        if self.scheme_record is None:\n"
        "            # The ledger has it and the scheme does not. A credit is\n"
        "            # money the merchant is owed and has not been paid; a\n"
        "            # debit is money charged for something that may not have\n"
        "            # happened.\n"
        "            entry = self.ledger_entry\n"
        "            return entry.amount",
        "        if self.scheme_record is None:\n"
        "            return 0.0",
    ),
    (
        "a date mismatch is worth nothing",
        "src/settlement_recon/model.py",
        "        if self.reason is BreakReason.DATE_MISMATCH:\n"
        "            return self.scheme_record.amount\n"
        "        return abs(self.scheme_record.amount - self.ledger_entry.amount)",
        "        return abs(self.scheme_record.amount - self.ledger_entry.amount)",
    ),
    (
        "the timing tolerance is applied to the gap rather than to the age",
        "src/settlement_recon/model.py",
        "            if gap <= self.posting_lag_days and age <= self.timing_tolerance_days:\n"
        "                return Resolution.TIMING\n"
        "            return self._by_age(difference, age)",
        "            if gap <= self.timing_tolerance_days:\n"
        "                return Resolution.TIMING\n"
        "            return self._by_age(difference, age)",
    ),
    (
        "a date mismatch inside the posting lag is never timing",
        "src/settlement_recon/model.py",
        "            if gap <= self.posting_lag_days and age <= self.timing_tolerance_days:\n"
        "                return Resolution.TIMING",
        "            if False:\n"
        "                return Resolution.TIMING",
    ),
    (
        "the age of the break is measured from the run date",
        "src/settlement_recon/model.py",
        "        age = (today - difference.detected_on).days",
        "        age = 0",
    ),
    (
        "an old break is never escalated",
        "src/settlement_recon/model.py",
        "        if age >= self.escalation_days:\n            return Resolution.ESCALATE",
        "        if False:\n            return Resolution.ESCALATE",
    ),
    (
        "a small break is escalated before it is written off",
        "src/settlement_recon/model.py",
        "        if difference.amount < self.write_off_threshold:\n"
        "            return Resolution.WRITE_OFF\n"
        "\n"
        "        if difference.amount > self.maximum_break_to_chase:\n"
        "            return Resolution.WRITE_OFF\n"
        "\n"
        "        if age >= self.escalation_days:\n"
        "            return Resolution.ESCALATE\n"
        "\n"
        "        return Resolution.INVESTIGATE",
        "        if difference.amount > self.maximum_break_to_chase:\n"
        "            return Resolution.WRITE_OFF\n"
        "\n"
        "        if age >= self.escalation_days:\n"
        "            return Resolution.ESCALATE\n"
        "\n"
        "        if difference.amount < self.write_off_threshold:\n"
        "            return Resolution.WRITE_OFF\n"
        "\n"
        "        return Resolution.INVESTIGATE",
    ),
    (
        "the leftover pairing looks only at the front of each list",
        "src/settlement_recon/engine.py",
        "    while unmatched_scheme and unmatched_ledger:\n"
        "        pair = _best_mismatch_pair(unmatched_scheme, unmatched_ledger)",
        "    while unmatched_scheme and unmatched_ledger:\n"
        "        pair = _best_mismatch_pair(unmatched_scheme[:1], unmatched_ledger[:1])",
    ),
    (
        "two records a fifth apart in amount are not paired",
        "src/settlement_recon/engine.py",
        "    return (bigger - smaller) / bigger <= 0.2",
        "    return (bigger - smaller) / bigger <= 0.01",
    ),
    (
        "a mismatched amount is reported as two missing records",
        "src/settlement_recon/engine.py",
        "                reason=BreakReason.AMOUNT_MISMATCH,",
        "                reason=BreakReason.MISSING_FROM_LEDGER,",
    ),
    (
        "the matching falls back to the reference rather than the amount",
        "src/settlement_recon/engine.py",
        "            if abs(scheme.amount - entry.amount) > _amount_tolerance(scheme.amount):\n"
        "                continue",
        "            if False:\n                continue",
    ),
    (
        "a rounding difference is a break",
        "src/settlement_recon/engine.py",
        "AMOUNT_TOLERANCE_FLOOR = 0.05",
        "AMOUNT_TOLERANCE_FLOOR = 0.0",
    ),
    (
        "a pair far apart in date is still matched",
        "src/settlement_recon/engine.py",
        "            if gap > DATE_MISMATCH_DAYS:\n                continue",
        "            if False:\n                continue",
    ),
    (
        "a matched pair on different days is not a break",
        "src/settlement_recon/engine.py",
        "        if match.date_mismatch:",
        "        if False:",
    ),
    (
        "the date difference is not measured",
        "src/settlement_recon/engine.py",
        "        date_difference_days=abs(gap),",
        "        date_difference_days=0,",
    ),
    (
        "the work queue is in whatever order the breaks came in",
        "src/settlement_recon/report.py",
        "        action = sorted(action, key=lambda b: -b.value_at_risk)",
        "        action = list(action)",
    ),
    (
        "the breaks table is in whatever order the breaks came in",
        "src/settlement_recon/report.py",
        "    breaks = sorted(\n"
        "        result.breaks,\n"
        "        key=lambda b: (\n"
        "            order.get(result.resolution_for(b), 1),\n"
        "            -(b.value_at_risk),\n"
        "        ),\n"
        "    )",
        "    breaks = list(result.breaks)",
    ),
    (
        "the write offs are in the work queue",
        "src/settlement_recon/report.py",
        "    action = result.breaks_needing_action\n"
        "    if action:\n"
        "        lines.append(\"\")\n"
        "        lines.append(\"  TO DO\")",
        "    action = list(result.breaks)\n"
        "    if action:\n"
        "        lines.append(\"\")\n"
        "        lines.append(\"  TO DO\")",
    ),
    (
        "the escalation is not labelled",
        "src/settlement_recon/report.py",
        "        Resolution.ESCALATE: \"Escalate\",",
        "        Resolution.ESCALATE: \"Investigate\",",
    ),
    (
        "the escalation is not put first",
        "src/settlement_recon/report.py",
        "    order = {\n"
        "        Resolution.ESCALATE: 0,\n"
        "        Resolution.INVESTIGATE: 1,\n"
        "        Resolution.DISPUTE: 1,\n"
        "        Resolution.PENDING: 2,\n"
        "        Resolution.TIMING: 3,\n"
        "        Resolution.WRITE_OFF: 4,\n"
        "    }",
        "    order = {\n"
        "        Resolution.INVESTIGATE: 1,\n"
        "        Resolution.ESCALATE: 2,\n"
        "        Resolution.DISPUTE: 1,\n"
        "        Resolution.PENDING: 2,\n"
        "        Resolution.TIMING: 3,\n"
        "        Resolution.WRITE_OFF: 4,\n"
        "    }",
    ),
    (
        "a chargeback is treated as recoverable",
        "src/settlement_recon/engine.py",
        "    if difference.reason is BreakReason.MISSING_FROM_LEDGER:\n"
        "        record = difference.scheme_record\n"
        "        if record is not None and record.transaction_type.is_credit:\n"
        "            return difference.amount\n"
        "        return 0.0",
        "    if difference.reason is BreakReason.MISSING_FROM_LEDGER:\n"
        "        record = difference.scheme_record\n"
        "        if record is not None:\n"
        "            return difference.amount\n"
        "        return 0.0",
    ),
    (
        "the ageing buckets have no boundary at seven days",
        "src/settlement_recon/engine.py",
        "        if age <= 7:\n            buckets[0].append(difference)",
        "        if age <= 30:\n            buckets[0].append(difference)",
    ),
    (
        "the ageing buckets have no boundary at ninety days",
        "src/settlement_recon/engine.py",
        "        elif age <= 90:\n            buckets[2].append(difference)",
        "        elif age <= 3650:\n            buckets[2].append(difference)",
    ),
    (
        "the money at stake is not the money in the break",
        "src/settlement_recon/report.py",
        "        at_risk = sum(b.value_at_risk for b in items)",
        "        at_risk = sum(b.amount for b in items)",
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "settlement-recon"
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
