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
        "the grace period is not allowed for",
        "src/suppliers/engine.py",
        "        days_late = delivery.days_late - policy.late_grace_days",
        "        days_late = delivery.days_late",
    ),
    (
        "the delivery score is the best order rather than the average",
        "src/suppliers/engine.py",
        "    return round(total / len(deliveries), 1)",
        "    return round(max(100.0 - (d.days_late * 10.0), 0.0) for d in deliveries)[0], 1)",
    ),
    (
        "an early delivery is scored as a failure",
        "src/suppliers/engine.py",
        "        if days_late <= 0:\n"
        "            # On time, early, or inside the grace period. Full marks.\n"
        "            total += 100.0\n"
        "            continue",
        "        if days_late < 0:\n"
        "            # An order that arrived early is a failure.\n"
        "            total += max(0.0, 100.0 + (days_late * 10.0))\n"
        "            continue",
    ),
    (
        "a late order costs nothing",
        "src/suppliers/engine.py",
        "            delay_cost += delivery.value * policy.cost_of_delay * Decimal(days_late)",
        "            delay_cost += Decimal(\"0\")",
    ),
    (
        "the grace period costs money",
        "src/suppliers/engine.py",
        "        days_late = delivery.days_late - policy.late_grace_days\n"
        "        if days_late > 0:\n"
        "            delay_cost +=",
        "        days_late = delivery.days_late\n"
        "        if days_late > 0:\n"
        "            delay_cost +=",
    ),
    (
        "the wrong goods cost a fraction of the order",
        "src/suppliers/engine.py",
        "            defect_cost += delivery.value",
        "            defect_cost += delivery.value / 10",
    ),
    (
        "the price gap is a failure cost",
        "src/suppliers/model.py",
        "        return self.delay_cost + self.defect_cost",
        "        return self.delay_cost + self.defect_cost + self.price_gap",
    ),
    (
        "a supplier with no market price is punished for it",
        "src/suppliers/engine.py",
        "    if record.market_price is None or record.market_price <= 0:\n"
        "        return 100.0",
        "    if record.market_price is None or record.market_price <= 0:\n"
        "        return 0.0",
    ),
    (
        "a supplier below the market price is punished for it",
        "src/suppliers/engine.py",
        "    if ratio <= Decimal(\"1\"):\n        return 100.0",
        "    if ratio <= Decimal(\"1\"):\n        return 50.0",
    ),
    (
        "the price gap is not reported",
        "src/suppliers/engine.py",
        "    if scorecard.price_gap > 0 and record.market_price is not None:",
        "    if False:",
    ),
    (
        "a supplier with no history is judged",
        "src/suppliers/engine.py",
        "    if delivery_count < policy.minimum_deliveries:\n"
        "        return \"not enough history\"",
        "    if False:\n        return \"not enough history\"",
    ),
    (
        "a critical supplier can be replaced",
        "src/suppliers/engine.py",
        "        if scorecard.critical:\n"
        "            # The business depends on this supplier. Replacing it is\n"
        "            # not on the table, so the answer is to manage it — but\n"
        "            # it is still the worst answer in the book, and it is\n"
        "            # reported as the escalation it is rather than as a\n"
        "            # routine management job.\n"
        "            return \"manage urgently\"\n"
        "        return \"replace\"",
        "        if False:\n"
        "            return \"manage urgently\"\n"
        "        return \"replace\"",
    ),
    (
        "the verdict uses the average rather than the weakest part",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.replace_below:\n"
        "        # Bad enough to look for another one.\n"
        "        if scorecard.critical:\n"
        "            # The business depends on this supplier. Replacing it is\n"
        "            # not on the table, so the answer is to manage it — but\n"
        "            # it is still the worst answer in the book, and it is\n"
        "            # reported as the escalation it is rather than as a\n"
        "            # routine management job.\n"
        "            return \"manage urgently\"\n"
        "        return \"replace\"",
        "    if scorecard.overall < policy.replace_below:\n"
        "        if scorecard.critical:\n"
        "            return \"manage urgently\"\n"
        "        return \"replace\"",
    ),
    (
        "the verdict ignores the weakest part",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.target_score:\n"
        "        # A problem worth a conversation.\n"
        "        if scorecard.critical:\n"
        "            return \"manage\"\n"
        "        return \"review\"",
        "    if scorecard.overall < policy.target_score:\n"
        "        if scorecard.critical:\n"
        "            return \"manage\"\n"
        "        return \"review\"",
    ),
    (
        "one order is said as one orders",
        "src/suppliers/engine.py",
        "    orders = \"order\" if total == 1 else \"orders\"",
        "    orders = \"orders\"",
    ),
    (
        "one wrong order is said as were",
        "src/suppliers/engine.py",
        "            f\"{'was' if wrong == 1 else 'were'} wrong\"",
        "            f\"were wrong\"",
    ),
    (
        "the book is ranked by the average score rather than by the cost",
        "src/suppliers/model.py",
        "        return sorted(self.scores, key=lambda s: (-s.total_cost, s.supplier))",
        "        return sorted(self.scores, key=lambda s: (s.overall, s.supplier))",
    ),
    (
        "the underperforming list uses the average rather than the weakest part",
        "src/suppliers/model.py",
        "        return [s for s in self.scores if s.weakest[1] < self.policy.target_score]",
        "        return [s for s in self.scores if s.overall < self.policy.target_score]",
    ),
    (
        "the price gap total is left out of the book",
        "src/suppliers/model.py",
        "        return sum(s.price_gap for s in self.scores)",
        "        return Decimal(\"0\")",
    ),
    (
        "the problems list includes the suppliers not worth a meeting",
        "src/suppliers/report.py",
        "        s for s in b.ranked_by_cost if s.verdict != \"keep\" and s.is_actionable",
        "        s for s in b.ranked_by_cost if s.verdict != \"keep\"",
    ),
    (
        "the problems list does not say what it left out",
        "src/suppliers/report.py",
        "    if too_small:\n        names = \", \".join(s.supplier for s in too_small)",
        "    if False:\n        names = \", \".join(s.supplier for s in too_small)",
    ),
    (
        "the verdict does not mention the price",
        "src/suppliers/report.py",
        "    if b.total_price_gap > 0:",
        "    if False:",
    ),
    (
        "the scorecard table is wider than the page",
        "src/suppliers/report.py",
        "        \"  \" + f\"{_cell('SUPPLIER', 22)}{_cell('DELIVERY', 9)}\"\n"
        "        f\"{_cell('QUALITY', 8)}{_cell('PRICE', 7)}{_cell('RESP', 8)}\"\n"
        "        f\"{'FAILURES':>12}  VERDICT\"",
        "        \"  \" + f\"{_cell('SUPPLIER', 26)}{_cell('DELIVERY', 11)}\"\n"
        "        f\"{_cell('QUALITY', 10)}{_cell('PRICE', 9)}{_cell('RESP', 10)}\"\n"
        "        f\"{'FAILURES':>14}  VERDICT\"",
    ),
    # --- The critical score, and the band it opens -----------------
    (
        "the critical score is never read",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.critical_score:\n"
        "        # Serious, but not yet unfixable.\n"
        "        if scorecard.critical:\n"
        "            return \"manage urgently\"\n"
        "        return \"escalate\"\n"
        "\n",
        "",
    ),
    (
        "the critical score is hardcoded instead of read from the policy",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.critical_score:",
        "    if weakest_score < 60.0:",
    ),
    (
        "the escalation band is not there at all",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.critical_score:\n"
        "        # Serious, but not yet unfixable.\n"
        "        if scorecard.critical:\n"
        "            return \"manage urgently\"\n"
        "        return \"escalate\"",
        "    if False:\n"
        "        if scorecard.critical:\n"
        "            return \"manage urgently\"\n"
        "        return \"escalate\"",
    ),
    (
        "the serious band is measured the wrong way round",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.critical_score:",
        "    if weakest_score > policy.critical_score:",
    ),
    (
        "a critical supplier is managed the same whatever the score",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.replace_below:\n"
        "        # Bad enough to look for another one.\n"
        "        if scorecard.critical:\n"
        "            # The business depends on this supplier. Replacing it is\n"
        "            # not on the table, so the answer is to manage it — but\n"
        "            # it is still the worst answer in the book, and it is\n"
        "            # reported as the escalation it is rather than as a\n"
        "            # routine management job.\n"
        "            return \"manage urgently\"\n"
        "        return \"replace\"",
        "    if weakest_score < policy.replace_below:\n"
        "        # Bad enough to look for another one.\n"
        "        if scorecard.critical:\n"
        "            return \"manage\"\n"
        "        return \"replace\"",
    ),
    (
        "the reason does not say why it was escalated",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.critical_score:\n"
        "        reasons.append(\n"
        "            f\"the {weakest_name} score of {weakest_score:.1f} is below the \"\n"
        "            f\"{policy.critical_score:.0f} the policy treats as serious\"\n"
        "        )",
        "    if False:\n"
        "        reasons.append(\n"
        "            f\"the {weakest_name} score of {weakest_score:.1f} is below the \"\n"
        "            f\"{policy.critical_score:.0f} the policy treats as serious\"\n"
        "        )",
    ),
    (
        "the escalated suppliers are not listed",
        "src/suppliers/model.py",
        "        return [s for s in self.scores if s.verdict == \"escalate\"]",
        "        return []",
    ),
    (
        "the summary does not count the escalated suppliers",
        "src/suppliers/report.py",
        "    lines.append(f\"  {'Serious, needs escalating':<38}{len(b.to_escalate):>14}\")",
        "    lines.append(f\"  {'Serious, needs escalating':<38}{0:>14}\")",
    ),
    (
        "the scorecard table does not say what the verdict is",
        "src/suppliers/report.py",
        "            f\"  {SHORT_VERDICT.get(card.verdict, card.verdict)}\"",
        "            f\"  {card.supplier}\"",
    ),
    (
        "the problems list is not ordered by how serious it is",
        "src/suppliers/report.py",
        "        for card in sorted(problems, key=lambda s: (-_severity(s), -s.total_cost, s.supplier)):",
        "        for card in problems:",
    ),
    (
        "the policy does not check that its thresholds are ordered",
        "src/suppliers/model.py",
        "        if self.replace_below > self.critical_score:",
        "        if False:",
    ),
    (
        "the policy does not check that the critical score is below the target",
        "src/suppliers/model.py",
        "        if self.critical_score > self.target_score:",
        "        if False:",
    ),
    (
        "the underperforming list uses the average rather than the weakest part",
        "src/suppliers/model.py",
        "        return [s for s in self.scores if s.weakest[1] < self.policy.target_score]",
        "        return [s for s in self.scores if s.overall < self.policy.target_score]",
    ),
    (
        "the overall is the weakest part rather than the average",
        "src/suppliers/model.py",
        "        return (self.delivery + self.quality + self.price + self.responsiveness) / 4",
        "        return min(self.delivery, self.quality, self.price, self.responsiveness)",
    ),
    (
        "the overall ignores one of the four scores",
        "src/suppliers/model.py",
        "        return (self.delivery + self.quality + self.price + self.responsiveness) / 4",
        "        return (self.delivery + self.quality + self.price) / 3",
    ),
    (
        "the summary does not say where the critical suppliers went",
        "src/suppliers/report.py",
        "    urgent = [s for s in b.scores if s.verdict == \"manage urgently\"]",
        "    urgent = []",
    ),
]


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the tests in a copy of the project."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "suppliers"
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
