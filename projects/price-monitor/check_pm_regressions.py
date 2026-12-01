#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that
the suite fails. A defect that the suite still passes is not guarded by
anything, and the guard has to be written before the project is
finished.

The rule that keeps this honest: a revert that changes no behaviour
passes the suite, and a test that asserts a figure appears *somewhere*
passes whatever the total says. Both are failures here, not passes.

A revert is a list of (file, old text, new text). Most touch one
file. A revert that touches two is for a rule that is guarded in two
places, where breaking either one on its own changes nothing -- the
rule survives on the other guard, the revert passes silently, and the
checker cannot tell "guarded" from "not guarded". The two-file form
puts both guards back at once, so the defect is really back.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# (label, [(file relative to the project root, old text, new text), ...])
REVERTS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "the price gap is treated as a share of the revenue",
        [(
            "src/price_monitor/position.py",
            "    return entry.price_gap / entry.our_price",
            "    return entry.pct_above_cheapest",
        )],
    ),
    (
        "the gap is measured against their price instead of ours",
        [(
            "src/price_monitor/position.py",
            "    return entry.price_gap / entry.our_price",
            "    return entry.price_gap / entry.cheapest_price",
        )],
    ),
    (
        "the flip probability is not measured against our own price",
        [(
            "src/price_monitor/position.py",
            "    return entry.price_gap / entry.our_price",
            "    return entry.pct_above_cheapest",
        )],
    ),
    (
        "the segment risk ignores the win rate",
        [(
            "src/price_monitor/position.py",
            "    lost_share = win_rate * share_lost_to_cheaper * _flip_probability(entry)",
            "    lost_share = share_lost_to_cheaper * _flip_probability(entry)",
        )],
    ),
    (
        "the segment risk ignores the share lost to a cheaper competitor",
        [(
            "src/price_monitor/position.py",
            "    lost_share = win_rate * share_lost_to_cheaper * _flip_probability(entry)",
            "    lost_share = win_rate * _flip_probability(entry)",
        )],
    ),
    (
        "a win rate outside zero to one is clamped instead of refused",
        [(
            "src/price_monitor/position.py",
            "    if value < 0.0 or value > 1.0:\n"
            "        raise ValueError(f\"{name} must be between 0 and 1, got {value}\")\n"
            "    return value",
            "    return min(max(value, 0.0), 1.0)",
        )],
    ),
    (
        "the share of the market is not checked",
        [(
            "src/price_monitor/respond.py",
            "    _check_share(\"our_share_of_market\", our_share_of_market)\n"
            "    _check_share(\"win_rate\", win_rate)\n",
            "",
        )],
    ),
    (
        "the whole book is weighted by unit price again",
        [(
            "src/price_monitor/position.py",
            "    return sum(\n"
            "        segment_revenue_at_risk(\n"
            "            entry,\n"
            "            revenue_by_segment.get(entry.segment, 0.0),\n"
            "            win_rate,\n"
            "            share_lost_to_cheaper=share_lost_to_cheaper,\n"
            "        )\n"
            "        for entry in position.positions\n"
            "    )",
            "    at_risk = [p for p in position.positions if p.price_gap > 0]\n"
            "    if not at_risk:\n"
            "        return 0.0\n"
            "    total = sum(p.our_price for p in at_risk)\n"
            "    weighted = sum(\n"
            "        (p.our_price / total) * _flip_probability(p) for p in at_risk\n"
            "    )\n"
            "    lost_share = win_rate * share_lost_to_cheaper * weighted\n"
            "    return sum(revenue_by_segment.values()) * lost_share",
        )],
    ),
    (
        "the whole book is the mean gap applied to the whole book again",
        [(
            "src/price_monitor/position.py",
            "    return sum(\n"
            "        segment_revenue_at_risk(\n"
            "            entry,\n"
            "            revenue_by_segment.get(entry.segment, 0.0),\n"
            "            win_rate,\n"
            "            share_lost_to_cheaper=share_lost_to_cheaper,\n"
            "        )\n"
            "        for entry in position.positions\n"
            "    )",
            "    at_risk = [p for p in position.positions if p.price_gap > 0]\n"
            "    if not at_risk:\n"
            "        return 0.0\n"
            "    weighted = sum(_flip_probability(p) for p in at_risk) / len(at_risk)\n"
            "    lost_share = win_rate * share_lost_to_cheaper * weighted\n"
            "    return sum(revenue_by_segment.values()) * lost_share",
        )],
    ),
    (
        "a segment with no revenue is counted anyway",
        [(
            "src/price_monitor/position.py",
            "            revenue_by_segment.get(entry.segment, 0.0),",
            "            revenue_by_segment.get(entry.segment, 100_000.0),",
        )],
    ),
    (
        "the recommendations divide the revenue evenly again",
        [(
            "src/price_monitor/respond.py",
            "        segment_revenue = revenue_by_segment.get(change.segment, 0.0)",
            "        segment_revenue = (\n"
            "            sum(revenue_by_segment.values())\n"
            "            / max(1, len(position.segments_we_lose))\n"
            "        )",
        )],
    ),
    (
        "the recommendations do not use the segment's own revenue",
        [(
            "src/price_monitor/respond.py",
            "        segment_revenue = revenue_by_segment.get(change.segment, 0.0)",
            "        segment_revenue = 0.0",
        )],
    ),
    (
        "the segments where we are cheapest are not ignored",
        [
            (
                "src/price_monitor/position.py",
                "    if entry.price_gap <= 0 or segment_revenue <= 0:\n        return 0.0",
                "    if segment_revenue <= 0:\n        return 0.0",
            ),
            (
                "src/price_monitor/position.py",
                "    if entry.our_price <= 0 or entry.price_gap <= 0:\n        return 0.0",
                "    if entry.our_price <= 0:\n        return 0.0",
            ),
        ],
    ),
    (
        "a competitor raising their price is reported as a threat",
        [(
            "src/price_monitor/respond.py",
            "        if change.change_type == ChangeType.INCREASE:",
            "        if False:",
        )],
    ),
    (
        "a new plan is not reported as a threat",
        [(
            "src/price_monitor/respond.py",
            "        if change.change_type == ChangeType.NEW:",
            "        if False:",
        )],
    ),
    (
        "a downgrade is reported as a real price cut",
        [(
            "src/price_monitor/respond.py",
            "        if change.features_removed:",
            "        if False:",
        )],
    ),
    (
        "the size of the cut is applied on top of the gap",
        [(
            "src/price_monitor/respond.py",
            "            risk = segment_revenue_at_risk(\n"
            "                entry,\n"
            "                segment_revenue,\n"
            "                win_rate,\n"
            "                share_lost_to_cheaper=our_share_of_market,\n"
            "            )",
            "            risk = segment_revenue_at_risk(\n"
            "                entry,\n"
            "                segment_revenue,\n"
            "                win_rate,\n"
            "                share_lost_to_cheaper=our_share_of_market,\n"
            "            ) * (1 + abs(change.pct_change))",
        )],
    ),
    (
        "a big cut from a tiny competitor is still critical",
        [(
            "src/price_monitor/respond.py",
            "        if severity == Severity.CRITICAL and our_share_of_market < 0.1:",
            "        if False:",
        )],
    ),
    (
        "the recommendations are not sorted by severity",
        [(
            "src/price_monitor/respond.py",
            "    plan.recommendations.sort(key=lambda r: (order[r.severity], -r.revenue_at_risk))",
            "    pass",
        )],
    ),
    (
        "the total revenue at risk does not add up the threats",
        [(
            "src/price_monitor/respond.py",
            "    plan.total_revenue_at_risk = sum(r.revenue_at_risk for r in plan.threats)",
            "    plan.total_revenue_at_risk = 0.0",
        )],
    ),
    (
        "a price move inside the noise threshold is still a change",
        [(
            "src/price_monitor/detect.py",
            "        if abs(delta) < noise_threshold:",
            "        if False:",
        )],
    ),
    (
        "a renamed plan is reported as a new plan as well",
        [(
            "src/price_monitor/detect.py",
            "        if (new.competitor, new.plan_name) in matched_new:",
            "        if False:",
        )],
    ),
    (
        "a feature list that was not recorded is read as a removal",
        [(
            "src/price_monitor/detect.py",
            "                new_features=new.features if new.features else old.features,",
            "                new_features=new.features,",
        )],
    ),
    (
        "a downgrade is not notable",
        [(
            "src/price_monitor/detect.py",
            "    if change.features_removed:\n        return True",
            "    if False:\n        return True",
        )],
    ),
    (
        "a price move smaller than the noise threshold is notable",
        [(
            "src/price_monitor/detect.py",
            "    if change.change_type == ChangeType.UNCHANGED:\n        return False",
            "    if change.change_type == ChangeType.UNCHANGED:\n        return True",
        )],
    ),
    (
        "the price index is pooled rather than averaged",
        [(
            "src/price_monitor/position.py",
            "        position.our_price_index = sum(ratios) / len(ratios)",
            "        position.our_price_index = sum(ratios) / len(ratios) * 1.5",
        )],
    ),
    (
        "a plan with no features is not excluded from the feature comparison",
        [(
            "src/price_monitor/position.py",
            "    if not point.features:\n"
            "        return 0.0\n"
            "    return price / len(point.features)",
            "    if not point.features:\n"
            "        return price\n"
            "    return price / len(point.features)",
        )],
    ),
    (
        "the unchanged changes are printed in the report",
        [(
            "src/price_monitor/report.py",
            "        if change.change_type == ChangeType.UNCHANGED:\n            continue",
            "        if False:\n            continue",
        )],
    ),
    (
        "the revenue at risk is not in the report",
        [(
            "src/price_monitor/report.py",
            "    lines.append(\n"
            "        f\"Revenue at risk: ${plan.total_revenue_at_risk:,.0f} per month\"\n"
            "        f\"{_covered_segments(plan)}\"\n"
            "    )",
            "    lines.append(\"\")",
        )],
    ),
    (
        "the report does not say which segments the figure covers",
        [(
            "src/price_monitor/report.py",
            "    lines.append(\n"
            "        f\"Revenue at risk: ${plan.total_revenue_at_risk:,.0f} per month\"\n"
            "        f\"{_covered_segments(plan)}\"\n"
            "    )",
            "    lines.append(\n"
            "        f\"Revenue at risk: ${plan.total_revenue_at_risk:,.0f} per month\"\n"
            "    )",
        )],
    ),
    (
        "the report claims to cover segments that carry no money",
        [(
            "src/price_monitor/report.py",
            "        if not rec.revenue_at_risk:\n            continue",
            "        if False:\n            continue",
        )],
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
        base = Path(tmp) / "price_monitor"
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

        for label, edits in REVERTS:
            originals: dict[Path, str] = {}
            working: dict[Path, str] = {}
            missing = False

            for relpath, old, new in edits:
                target = base / relpath
                if target not in originals:
                    originals[target] = target.read_text()
                    working[target] = originals[target]
                if old not in working[target]:
                    missing = True
                    break
                # The edits accumulate: two edits to the same file
                # both have to be there, or the second one throws the
                # first away and the revert changes nothing.
                working[target] = working[target].replace(old, new, 1)

            if missing:
                for target, text in originals.items():
                    target.write_text(text)
                uncaught.append(f"{label} (the code to break is not there)")
                print(f"  NOT GUARDED {label} (the code to break is not there)")
                continue

            for target, text in working.items():
                target.write_text(text)

            ok, output = run_suite(base)
            for target, text in originals.items():
                target.write_text(text)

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
