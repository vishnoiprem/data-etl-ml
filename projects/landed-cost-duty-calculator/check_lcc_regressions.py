#!/usr/bin/env python3
"""Prove the tests guard the rules they claim to guard.

Each entry below puts one broken behaviour back and checks the test
suite goes **red**. A revert that passes silently is not a pass: it
means the test does not actually guard the rule, and the fix is to find
out why -- almost always because the fixture did not isolate the rule --
and fix the fixture. Weakening the assertion is never the answer.

Run it from the project root:

    python3 check_lcc_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

#: (what the revert does, file to patch, the FIXED text, the BROKEN text)
REVERTS: list[tuple[str, str, str, str]] = [
    # ---------------------------------------------------------------- D1
    (
        "duty is charged on the landed cost rather than the goods value",
        "src/lcc/engine.py",
        "    return goods_value * tariff.rate\n",
        "    return (goods_value + shipment.freight + shipment.insurance) * tariff.rate\n",
    ),
    # ---------------------------------------------------------------- D2
    (
        "the de minimis is ignored",
        "src/lcc/engine.py",
        "    if goods_value <= tariff.de_minimis:\n",
        "    if False:\n",
    ),
    # ---------------------------------------------------------------- D3
    (
        "the de minimis threshold is exclusive",
        "src/lcc/engine.py",
        "    if goods_value <= tariff.de_minimis:\n",
        "    if goods_value < tariff.de_minimis:\n",
    ),
    # ---------------------------------------------------------------- D4
    (
        "a quote below the parts is the business's favour",
        "src/lcc/model.py",
        "        if self.gap is not None and self.gap < 0:\n"
        "            if abs(self.gap) >= self.policy.material_amount:\n"
        "                return Verdict.UNDERQUOTED\n"
        "            return Verdict.UNDERQUOTED_SMALL\n",
        "",
    ),
    # ---------------------------------------------------------------- D5
    (
        "the reason for a review contradicts the verdict",
        "src/lcc/engine.py",
        "    if out_of_step:\n"
        "        return (\n"
        "            f\"the quote is exactly what the parts of the shipment come to,\"\n"
        "            f\" {computed:,.2f}, but the freight rate is out of step with the\"\n"
        "            f\" rest of the book\"\n"
        "        )\n\n",
        "",
    ),
    # ---------------------------------------------------------------- D6
    (
        "the freight rate is compared against the mean rather than the median",
        "src/lcc/engine.py",
        "        book_rate = statistics.median(others)\n",
        "        book_rate = statistics.mean(others)\n",
    ),
    # ---------------------------------------------------------------- D7
    (
        "the freight rate is only shown when the verdict is a review",
        "src/lcc/report.py",
        "    if verdict.freight_rate is None or verdict.book_freight_rate is None:\n"
        "        return [\"  nothing: this shipment has no freight rate to compare\"]\n",
        "    if verdict.freight_rate is None or verdict.book_freight_rate is None:\n"
        "        return [\"  nothing: this shipment has no freight rate to compare\"]\n"
        "    if verdict.verdict is not Verdict.REVIEW:\n"
        "        return [\"  nothing: this shipment has no freight rate to compare\"]\n",
    ),
    # ---------------------------------------------------------------- D8
    (
        "the duty rate is rendered to six significant figures",
        "src/lcc/report.py",
        '    return f"{rate * 100:.1f}%"\n',
        '    return f"{rate * 100:g}%"\n',
    ),
    # ---------------------------------------------------------------- D9
    (
        "the expected-back figure covers every shipment's money",
        "src/lcc/engine.py",
        "        This is the money from the shipments worth challenging, and\n"
        "        only those. It is the figure the \"worth challenging\" list\n"
        "        adds up to, and a reader who adds the list and compares it\n"
        "        with this number will find they agree.\n"
        "        \"\"\"\n"
        "        return sum(v.recoverable for v in self.worth_challenging)\n",
        "        return sum(v.recoverable for v in self.verdicts)\n",
    ),
    # ---------------------------------------------------------------- D10
    (
        "the summary adds a gross overquote to an expected-back figure",
        "src/lcc/report.py",
        "    lines.append(\n"
        "        f\"  {money(book.total_recoverable)} of the\"\n"
        "        f\" {money(book.total_challenged_worthwhile)} is expected back,\"\n"
        "        f\" at a {_rate(book.policy.recovery_rate)} recovery rate\"\n"
        "    )\n",
        "    lines.append(\n"
        "        f\"  {money(book.total_recoverable)} is expected back in all\"\n"
        "    )\n",
    ),
    # ---------------------------------------------------------------- D11
    (
        "the under-quote figures are not split the way the over-quote ones are",
        "src/lcc/report.py",
        "    lines.append(\n"
        "        f\"  {money(book.total_underquoted_worthwhile)} of that is far enough\"\n"
        "        f\" below to ask about\"\n"
        "    )\n",
        "",
    ),
    # ---------------------------------------------------------------- D12
    (
        "the de minimis is rendered as a share rather than an amount",
        "src/lcc/report.py",
        "            f\" the goods are under the {money(tariff.de_minimis)} de minimis\"\n",
        "            f\" the goods are under the\"\n"
        "            f\" {_rate(tariff.de_minimis / max(verdict.goods_value, 1))}\"\n"
        "            f\" de minimis threshold\"\n",
    ),
    # ---------------------------------------------------------------- D13
    (
        "one unit is rendered as a plural",
        "src/lcc/report.py",
        '    return f"{quantity:,} unit" if quantity == 1 else f"{quantity:,} units"\n',
        '    return f"{quantity:,} units"\n',
    ),
    # ---------------------------------------------------------------- D14
    (
        "the no-quote verdict is printed in a different case",
        "src/lcc/report.py",
        '        lines.append(f"VERDICT      {Verdict.NONE.value}")\n',
        '        lines.append("VERDICT      NONE")\n',
    ),
    # ---------------------------------------------------------------- D15
    (
        "a shipment with no quote gets no instruction",
        "src/lcc/report.py",
        "        lines.append(f\"WHY  {verdict.reason_text}\")\n"
        "        lines.append(\"\")\n"
        "        lines.append(\"WHAT TO LOOK AT\")\n"
        "        lines.extend(_look_at_lines(verdict))\n"
        "        lines.append(\"\")\n"
        "        lines.append(\"WHAT TO DO\")\n"
        "        lines.extend(_action_lines(verdict))\n"
        "        return lines\n",
        "        lines.append(f\"WHY  {verdict.reason_text}\")\n"
        "        return lines\n",
    ),
    # ---------------------------------------------------------------- D16
    (
        "the goods value is not converted into the shipment's currency",
        "src/lcc/engine.py",
        "    goods_value = shipment.goods_value * shipment.exchange_rate\n",
        "    goods_value = shipment.goods_value\n",
    ),
    # ---------------------------------------------------------------- D17
    (
        "a shipment with no freight is given a freight rate of nothing",
        "src/lcc/engine.py",
        "    if shipment.freight <= 0 or goods_value <= 0:\n"
        "        return None\n",
        "    if goods_value <= 0:\n"
        "        return None\n",
    ),
    # ---------------------------------------------------------------- D18
    (
        "the underquoted list quotes a figure it does not cover",
        "src/lcc/report.py",
        "            f\"  the quotes worth asking about:\"\n"
        "            f\" {money(book.total_underquoted_worthwhile)} in total:\"\n",
        "            f\"  {money(book.total_underquoted)} of quotes below the\"\n"
        "            f\" parts are in:\"\n",
    ),
]


def run_tests(root: Path) -> int:
    """Run the suite in `root` and return the pytest exit code."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": str(root / "src")},
    )
    return result.returncode


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        baseline_root = Path(tmp) / "baseline"
        shutil.copytree(ROOT, baseline_root, ignore=shutil.ignore_patterns("__pycache__"))

        print(f"baseline: {len(REVERTS)} reverts to check")
        if run_tests(baseline_root) != 0:
            print("FAIL: the suite does not pass before any revert is applied.")
            return 1
        print("baseline: the suite passes.\n")

        failures: list[str] = []

        for name, relative, fixed, broken in REVERTS:
            work = Path(tmp) / name.replace(" ", "_")[:40]
            shutil.copytree(baseline_root, work)
            target = work / relative

            text = target.read_text()
            if text.count(fixed) != 1:
                failures.append(
                    f"{name}\n    the fixed text was not found exactly once in "
                    f"{relative} (found {text.count(fixed)}) -- the revert is a "
                    f"no-op, so it cannot guard anything"
                )
                continue

            target.write_text(text.replace(fixed, broken))

            code = run_tests(work)
            if code == 0:
                failures.append(
                    f"{name}\n    the suite still passed -- the tests do not "
                    f"guard this rule"
                )
                print(f"  NOT GUARDED  {name}")
            else:
                print(f"  guarded      {name}")

        print()
        if failures:
            print(f"{len(failures)} of {len(REVERTS)} reverts are not guarded:\n")
            for failure in failures:
                print(f"  {failure}\n")
            print(
                "A revert that passes silently is a gap in the tests, not a "
                "victory.\nFix the fixture so it isolates the rule. Do not "
                "weaken the assertion."
            )
            return 1

        print(f"All {len(REVERTS)} of them are guarded.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
