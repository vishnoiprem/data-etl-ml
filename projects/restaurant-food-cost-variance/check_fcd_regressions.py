#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs the suite, and checks that a
test actually **failed**.

Two rules make the result mean something.

**A suite that BREAKS is not a suite that NOTICED.** A revert that
leaves the source unimportable produces a collection ERROR. That is
not a test noticing the defect -- it is the checker breaking, and it
would count as guarded for every defect it touched. Only a `FAILED `
line counts.

**Every revert needs a test that fails on it ALONE.** Running the
whole suite proves the revert is caught *somewhere*, which is not the
same thing: two reverts that both touch one number mask each other.
Each revert below names the single test that must catch it, and the
checker runs that test on its own.

Run it with no arguments to check every revert.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parent


@dataclass
class Revert:
    """One defect, and the change that puts it back."""

    #: What this defect was.
    name: str

    #: The file to change, relative to the project.
    file: str

    #: The text to find.
    old: str

    #: The text to put in its place.
    new: str

    #: The single test that must catch it.
    caught_by: str

    #: More changes to the same file, applied together.
    also: list[tuple[str, str]] = field(default_factory=list)

    #: Changes to other files, applied together.
    also_in: list[tuple[str, str, str]] = field(default_factory=list)

    def apply(self, root: Path) -> None:
        """Put this defect back in the copy of the project."""
        target = root / self.file
        text = target.read_text()
        if text.count(self.old) != 1:
            raise AssertionError(
                f"the anchor appears {text.count(self.old)} times in {self.file}, "
                f"so the revert is not safe to apply"
            )
        target.write_text(text.replace(self.old, self.new))
        for extra_old, extra_new in self.also:
            text = target.read_text()
            if text.count(extra_old) != 1:
                raise AssertionError(
                    f"the extra anchor appears {text.count(extra_old)} times in "
                    f"{self.file}, so the revert is not safe to apply"
                )
            target.write_text(text.replace(extra_old, extra_new))
        for other_file, other_old, other_new in self.also_in:
            other = root / other_file
            text = other.read_text()
            if text.count(other_old) != 1:
                raise AssertionError(
                    f"the anchor appears {text.count(other_old)} times in "
                    f"{other_file}, so the revert is not safe to apply"
                )
            other.write_text(text.replace(other_old, other_new))


REVERTS = [
    Revert(
        name="X1 -- the theory was driven by what was bought instead of what was sold",
        file="src/fcd/engine.py",
        old=(
            "    per_portion = _recipe_cost(menu_item.recipe, ingredients)\n"
            "    theoretical_cost = per_portion * portions_sold\n"
        ),
        new=(
            "    per_portion = _recipe_cost(menu_item.recipe, ingredients)\n"
            "    bought = consumed.get(menu_item.recipe.lines[0].ingredient_id, 0.0)\n"
            "    theoretical_cost = per_portion * bought\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheTheory::"
            "test_the_theoretical_cost_is_the_recipe_times_the_portions_sold"
        ),
    ),
    Revert(
        name="X2 -- a kitchen that bought twice what it sold was reported as clean",
        file="src/fcd/engine.py",
        old=(
            "    theoretical_cost = per_portion * portions_sold\n"
        ),
        new=(
            "    theoretical_cost = per_portion * portions_sold\n"
            "    portions_sold = portions_sold\n"
        ),
        also=[
            (
                "    for line in menu_item.recipe.lines:\n"
                "        ingredient = ingredients.get(line.ingredient_id)\n"
                "        if ingredient is None:\n"
                "            continue\n"
                "        extra = used_per_portion.get(line.ingredient_id, 0.0) - line.quantity\n"
                "        if extra > 0.0:\n"
                "            portion_variance += extra * ingredient.standard_cost * portions_sold\n",
                "    for line in menu_item.recipe.lines:\n"
                "        ingredient = ingredients.get(line.ingredient_id)\n"
                "        if ingredient is None:\n"
                "            continue\n"
                "        extra = used_per_portion.get(line.ingredient_id, 0.0) - line.quantity\n"
                "        if extra > 0.0:\n"
                "            portion_variance += 0.0\n",
            ),
        ],
        caught_by=(
            "tests/test_fcd_engine.py::TestTheTheory::"
            "test_a_kitchen_that_buys_twice_what_it_sells_is_not_reported_as_clean"
        ),
    ),
    Revert(
        name="X3 -- the waste allowance was a percentage of the actual cost",
        file="src/fcd/engine.py",
        old=(
            "        allowance = theoretical * policy.waste_allowance\n"
        ),
        new=(
            "        actual = sum(p.quantity * p.unit_cost for p in purchases)\n"
            "        allowance = actual * policy.waste_allowance\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheWasteAllowance::"
            "test_the_allowance_is_a_percentage_of_the_theoretical_cost"
        ),
    ),
    Revert(
        name="X4 -- a bad month was allowed to set its own waste allowance",
        file="src/fcd/engine.py",
        old=(
            "        allowance = theoretical * policy.waste_allowance\n"
        ),
        new=(
            "        allowance = max(theoretical, actual) * policy.waste_allowance\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheWasteAllowance::"
            "test_the_allowance_does_not_follow_the_actual_cost_up"
        ),
    ),
    Revert(
        name="X5 -- an uncounted delivery was also booked as a price variance",
        file="src/fcd/engine.py",
        old=(
            "    counted = [p for p in purchases if p.counted_in]\n"
        ),
        new=(
            "    counted = list(purchases)\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestThePriceVariance::"
            "test_an_uncounted_delivery_is_not_also_a_price_variance"
        ),
    ),
    Revert(
        name="X6 -- an uncounted delivery was not an exception of its own",
        file="src/fcd/engine.py",
        old=(
            "    uncounted = [p for p in purchases if not p.counted_in]\n"
            "    if not uncounted:\n"
            "        return []\n"
        ),
        new=(
            "    uncounted = [p for p in purchases if not p.counted_in]\n"
            "    if uncounted:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestThePriceVariance::"
            "test_an_uncounted_delivery_is_its_own_exception"
        ),
    ),
    Revert(
        name="X7 -- the worse supplier was measured against the better one",
        file="src/fcd/engine.py",
        old=(
            "    worst_purchases = [p for p in purchases if p.supplier == worst]\n"
            "    paid = sum(p.quantity * p.unit_cost for p in worst_purchases)\n"
            "    expected = sum(p.quantity * ingredient.standard_cost for p in worst_purchases)\n"
            "    over = paid - expected\n"
        ),
        new=(
            "    worst_purchases = [p for p in purchases if p.supplier == worst]\n"
            "    paid = sum(p.quantity * p.unit_cost for p in worst_purchases)\n"
            "    best_purchases = [p for p in purchases if p.supplier == best]\n"
            "    best_paid = sum(p.quantity * p.unit_cost for p in best_purchases)\n"
            "    best_quantity = sum(p.quantity for p in best_purchases)\n"
            "    expected = best_paid / best_quantity * sum(\n"
            "        p.quantity for p in worst_purchases\n"
            "    )\n"
            "    over = paid - expected\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheTwoSuppliers::"
            "test_the_worse_supplier_is_still_worse_when_the_better_one_is_cheap"
        ),
    ),
    Revert(
        name="X8 -- two suppliers both at the standard cost was called a split",
        file="src/fcd/engine.py",
        old=(
            "    if over <= 0.0:\n"
            "        # The more expensive supplier is still at or under the standard\n"
            "        # cost, so the split is a tidiness problem and not a money\n"
            "        # problem. There is no money to report.\n"
            "        return []\n"
        ),
        new=(
            "    if over < 0.0:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheTwoSuppliers::"
            "test_two_suppliers_both_at_the_standard_cost_is_not_a_split"
        ),
    ),
    Revert(
        name="X9 -- the losing threshold left the waste allowance out",
        file="src/fcd/engine.py",
        old=(
            "    cost_with_allowance = per_portion_cost * (1.0 + policy.waste_allowance)\n"
            "    losing = menu_item.menu_price < cost_with_allowance\n"
        ),
        new=(
            "    cost_with_allowance = per_portion_cost * (1.0 + policy.waste_allowance)\n"
            "    losing = menu_item.menu_price < per_portion_cost\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheLosingDish::"
            "test_the_waste_allowance_is_in_the_threshold"
        ),
    ),
    Revert(
        name="X10 -- the money on a losing dish was the shortfall on one portion",
        file="src/fcd/engine.py",
        old=(
            "                amount=short * portions_sold,\n"
        ),
        new=(
            "                amount=short,\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheLosingDish::"
            "test_the_money_on_a_losing_dish_is_over_the_portions_sold"
        ),
    ),
    Revert(
        name="X11 -- a dish nobody bought was reported as the biggest money-loser",
        file="src/fcd/engine.py",
        old=(
            "    if portions_sold <= 0.0:\n"
            "        # Nobody bought this dish. Its variance is zero by definition\n"
            "        # -- there is no cost and no revenue -- so there is no money to\n"
            "        # report. It is still worth flagging, because a dish that has\n"
            "        # been on the menu for a period and sold nothing is either\n"
            "        # mispriced or not wanted, and that is worth knowing. But it is\n"
            "        # flagged as dormant, without a money figure, and it is never\n"
            "        # the biggest money-loser on the book.\n"
            "        return [\n"
        ),
        new=(
            "    if portions_sold <= 0.0:\n"
            "        # Nobody bought this dish. Its variance is zero by definition\n"
            "        # -- there is no cost and no revenue -- so there is no money to\n"
            "        # report. It is still worth flagging, because a dish that has\n"
            "        # been on the menu for a period and sold nothing is either\n"
            "        # mispriced or not wanted, and that is worth knowing. But it is\n"
            "        # flagged as dormant, without a money figure, and it is never\n"
            "        # the biggest money-loser on the book.\n"
            "        cost_with_allowance = per_portion_cost * (1.0 + policy.waste_allowance)\n"
            "        short = cost_with_allowance - menu_item.menu_price\n"
            "        return [\n"
            "            Finding(\n"
            "                kind=VarianceKind.LOSING_MENU_ITEM,\n"
            "                subject_id=menu_item.item_id,\n"
            "                subject_name=menu_item.name,\n"
            "                amount=max(0.0, short) * 100.0,\n"
            "                reason_text=f\"{menu_item.name} was on the menu and nobody ordered it.\",\n"
            "                action_text=f\"Take {menu_item.name} off the menu.\",\n"
            "                action=Action.CHANGE_THE_PRICE,\n"
            "            ),\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheDormantDish::"
            "test_a_dormant_dish_is_not_the_biggest_money_loser"
        ),
    ),
    Revert(
        name="X12 -- a dish that was already losing money was also counted over the target",
        file="src/fcd/engine.py",
        old=(
            "    if (\n"
            "        not losing\n"
            "        and food_cost_percent is not None\n"
            "        and food_cost_percent > policy.target_food_cost\n"
            "    ):\n"
        ),
        new=(
            "    if (\n"
            "        food_cost_percent is not None\n"
            "        and food_cost_percent > policy.target_food_cost\n"
            "    ):\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheFoodCostTarget::"
            "test_a_dish_that_is_already_losing_money_is_not_also_over_the_target"
        ),
    ),
    Revert(
        name="X13 -- the severity was cut on the food cost rate instead of the money",
        file="src/fcd/engine.py",
        old=(
            "    if amount >= policy.critical_value:\n"
            "        return Severity.CRITICAL\n"
        ),
        new=(
            "    if amount >= policy.critical_value:\n"
            "        return Severity.CRITICAL\n"
            "    if amount > 0.0:\n"
            "        return Severity.HIGH\n"
        ),
        also=[
            (
                "    if amount >= policy.medium_value:\n"
                "        return Severity.MEDIUM\n",
                "    if amount >= policy.medium_value:\n"
                "        return Severity.MEDIUM\n"
                "    if amount > 0.0:\n"
                "        return Severity.MEDIUM\n",
            ),
        ],
        caught_by=(
            "tests/test_fcd_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_money_not_on_a_rate"
        ),
    ),
    Revert(
        name="X14 -- the totals did not say how many rows they covered",
        file="src/fcd/report.py",
        old=(
            "    item_count = len(assessments)\n"
        ),
        new=(
            "    item_count = 0\n"
        ),
        caught_by=(
            "tests/test_fcd_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_rows_they_cover"
        ),
    ),
    Revert(
        name="X15 -- the page did not say when deliveries were missing from the sheet",
        file="src/fcd/report.py",
        old=(
            "    missing = missing_deliveries(book)\n"
            "    if missing:\n"
        ),
        new=(
            "    missing = 0\n"
            "    if missing:\n"
        ),
        caught_by=(
            "tests/test_fcd_report.py::TestTheHeadline::"
            "test_it_says_when_deliveries_are_missing_from_the_sheet"
        ),
    ),
    Revert(
        name="X16 -- a dormant dish was given a money figure of zero",
        file="src/fcd/report.py",
        old=(
            "    if amount > 0.0:\n"
            "        figure = _money(amount)\n"
            "    else:\n"
            "        figure = \"no money in it\"\n"
        ),
        new=(
            "    figure = _money(amount)\n"
        ),
        caught_by=(
            "tests/test_fcd_report.py::TestTheAttentionList::"
            "test_a_dish_with_no_money_in_it_says_so"
        ),
    ),
    Revert(
        name="X17 -- a dish with nothing wrong with it was left out of the list of dishes",
        file="src/fcd/report.py",
        old=(
            "    lines: list[str] = [\"THE DISHES\"]\n"
            "    for assessment in _by_severity(assessments):\n"
            "        lines.append(\"\")\n"
            "        lines.extend(render_item(assessment, policy))\n"
        ),
        new=(
            "    lines: list[str] = [\"THE DISHES\"]\n"
            "    for assessment in _by_severity(assessments):\n"
            "        if assessment.action is Action.NONE:\n"
            "            continue\n"
            "        lines.append(\"\")\n"
            "        lines.extend(render_item(assessment, policy))\n"
        ),
        caught_by=(
            "tests/test_fcd_report.py::TestTheDishesSection::"
            "test_the_clean_dishes_are_still_shown"
        ),
    ),
    Revert(
        name="X18 -- the worst severity on the book was cut from the dishes alone",
        file="src/fcd/engine.py",
        old=(
            "    severities = [assessment.severity for assessment in assessments]\n"
            "    severities.extend(assessment.severity for assessment in ingredients)\n"
        ),
        new=(
            "    severities = [assessment.severity for assessment in assessments]\n"
        ),
        caught_by=(
            "tests/test_fcd_engine.py::TestTheBook::"
            "test_the_worst_severity_covers_the_ingredients_too"
        ),
    ),
    Revert(
        name="X19 -- the page did not say which period it was about",
        file="src/fcd/report.py",
        old=(
            "    if book.policy.as_at is not None:\n"
            "        # The date the review is done as at. A page about a period\n"
            "        # that does not say which period it is about cannot be filed,\n"
            "        # and two periods side by side cannot be told apart.\n"
            "        lines.append(f\"  the review is done as at {book.policy.as_at.isoformat()}\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(\"\")\n"
        ),
        caught_by=(
            "tests/test_fcd_report.py::TestTheHeadline::"
            "test_it_says_the_period_it_is_about"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse --
    is the checker breaking, and it would count as guarded for every
    defect it touched. Only a FAILED test counts.
    """
    for line in output.splitlines():
        if line.startswith("FAILED "):
            return True
    return False


def _summary(output: str) -> str:
    """The last few lines of the output, for the reader."""
    lines = [line for line in output.splitlines() if line.strip()]
    return "\n              ".join(lines[-6:])


def _run(root: Path, test_id: str | None = None) -> tuple[int, str]:
    """Run pytest in the copy, and return the output."""
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"]
    if test_id is not None:
        command.append(test_id)
    result = subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def check_one(revert: Revert) -> tuple[bool, str]:
    """Whether one revert is guarded by a test that fails on it alone.

    The single test named on the revert is run on its own, not the
    whole suite. Running the whole suite proves the revert is caught
    *somewhere*, which is not the same thing: two reverts that both
    touch one number mask each other, and a revert that only trips an
    unrelated test is not guarded at all.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(PROJECT, root, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            revert.apply(root)
        except AssertionError as exc:
            return False, str(exc)

        code, output = _run(root, revert.caught_by)
        if code == 0:
            return False, (
                f"the test that should catch it passed on the reverted code "
                f"({revert.caught_by})"
            )
        if not _noticed(output):
            return False, f"the suite broke rather than a test failing\n{_summary(output)}"
        return True, ""


def main() -> int:
    """Check every revert, and report."""
    print(f"checking {len(REVERTS)} reverts in {PROJECT.name}")
    print()

    unguarded: list[str] = []
    for revert in REVERTS:
        guarded, why = check_one(revert)
        if guarded:
            print(f"  guarded    {revert.name}")
        else:
            unguarded.append(f"{revert.name} -- {why}")
            print(f"  UNGUARDED  {revert.name}")
            print(f"              {why}")

    print()
    if unguarded:
        print(f"{len(unguarded)} of {len(REVERTS)} defects are NOT guarded by a test:")
        for item in unguarded:
            print(f"  - {item}")
        return 1

    print(
        f"every defect found while building this is guarded by a test "
        f"({len(REVERTS)} of {len(REVERTS)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
