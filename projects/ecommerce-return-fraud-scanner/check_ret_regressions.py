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
        name="X1 -- the return window was measured from the wrong end",
        file="src/ret/engine.py",
        old=(
            "    days = _days_between(order.order_date, ret.return_date)\n"
        ),
        new=(
            "    days = _days_between(ret.return_date, order.order_date)\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheReturnWindow::"
            "test_the_window_is_measured_from_the_order_not_the_return"
        ),
    ),
    Revert(
        name="X2 -- the resale value was counted twice",
        file="src/ret/engine.py",
        old=(
            "    return ret.restocking_fee_charged\n"
        ),
        new=(
            "    recovered = ret.restocking_fee_charged\n"
            "    if ret.goods_recovered:\n"
            "        for item in ret.items:\n"
            "            recovered += item.resale_value * item.quantity\n"
            "    return recovered\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheMoney::"
            "test_recovered_goods_are_not_counted_twice"
        ),
    ),
    Revert(
        name="X3 -- the worst severity was cut on the default bands, not the book's",
        file="src/ret/engine.py",
        old=(
            "    return min(\n"
            "        (severity_for(a, policy) for a in assessments),\n"
            "        key=order.get,\n"
            "    )\n"
        ),
        new=(
            "    return min(\n"
            "        (severity_for(a, Policy()) for a in assessments),\n"
            "        key=order.get,\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheBook::"
            "test_the_worst_severity_uses_the_books_own_bands"
        ),
    ),
    Revert(
        name="X4 -- one set of missing goods was reported as two findings",
        file="src/ret/engine.py",
        old=(
            "    if not ret.goods_recovered:\n"
            "        return None\n"
            "    for item in ret.items:\n"
            "        if item.condition is ItemCondition.MISSING:\n"
        ),
        new=(
            "    for item in ret.items:\n"
            "        if item.condition is ItemCondition.MISSING:\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_a_return_where_the_goods_never_came_back_is_not_also_an_empty_box"
        ),
    ),
    Revert(
        name="X5 -- both returns of a pair accused each other of being the duplicate",
        file="src/ret/engine.py",
        old=(
            "                if not _came_first(other, ret):\n"
            "                    continue\n"
        ),
        new=(
            "                if False:\n"
            "                    continue\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_the_second_return_of_the_same_goods_is_the_duplicate"
        ),
    ),
    Revert(
        name="X6 -- the wrong-item rule fired on every worn-out return",
        file="src/ret/engine.py",
        old=(
            "    if ret.reason is not ReturnReason.DAMAGED:\n"
            "        return None\n"
        ),
        new=(
            "    if ret.reason not in (ReturnReason.DAMAGED, ReturnReason.FAULTY):\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_a_fault_claim_on_a_used_item_is_not"
        ),
    ),
    Revert(
        name="X7 -- the restocking fee rule fired on every return on the book",
        file="src/ret/engine.py",
        old=(
            "    for item in ret.items:\n"
            "        if item.condition is ItemCondition.OPENED:\n"
            "            return item\n"
            "    return None\n"
        ),
        new=(
            "    return ret.items[0] if ret.items else None\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_an_unopened_return_is_not_in_scope_for_the_restocking_fee"
        ),
    ),
    Revert(
        name="X8 -- the verdict was decided by whichever finding was found last",
        file="src/ret/engine.py",
        old=(
            "    return min(\n"
            "        (finding.action for finding in findings),\n"
            "        key=lambda action: _ACTION_PRIORITY[action],\n"
            "    )\n"
        ),
        new=(
            "    return findings[-1].action\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_the_most_serious_finding_decides_the_verdict"
        ),
    ),
    Revert(
        name="X9 -- the minimum order count was hardcoded, not the business's own",
        file="src/ret/engine.py",
        old=(
            "    if customer.total_orders < policy.minimum_orders_for_rate:\n"
        ),
        new=(
            "    if customer.total_orders < 5:\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheRepeatOffender::"
            "test_the_floor_is_the_businesss_own"
        ),
    ),
    Revert(
        name="X10 -- a recovered item was costed as a lost one",
        file="src/ret/engine.py",
        old=(
            "        if ret.goods_recovered:\n"
            "            # The goods came back. They are worth what they are worth\n"
            "            # on the shelf, and the rest is a loss.\n"
            "            loss += total_cost - item.resale_value * counted\n"
            "        else:\n"
            "            # The goods never came back. The business gets back a\n"
            "            # share of what they were worth through the card scheme\n"
            "            # and keeps the rest.\n"
            "            recoverable = total_cost * policy.recovery_rate_on_lost_items\n"
            "            loss += total_cost - recoverable\n"
        ),
        new=(
            "        if ret.goods_recovered:\n"
            "            # The goods came back, but they are priced as though\n"
            "            # they had not, and the recovery rate applies to\n"
            "            # everything.\n"
            "            recoverable = total_cost * policy.recovery_rate_on_lost_items\n"
            "            loss += total_cost - recoverable\n"
            "        else:\n"
            "            # The goods never came back. The business gets back a\n"
            "            # share of what they were worth through the card scheme\n"
            "            # and keeps the rest.\n"
            "            recoverable = total_cost * policy.recovery_rate_on_lost_items\n"
            "            loss += total_cost - recoverable\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheMoney::"
            "test_a_recovered_item_is_not_costed_as_a_lost_one"
        ),
    ),
    Revert(
        name="X11 -- the shipping the business got back was still charged as a loss",
        file="src/ret/engine.py",
        old=(
            "    return max(0.0, order.shipping_cost - policy.outbound_shipping_recovery)\n"
        ),
        new=(
            "    return order.shipping_cost\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheMoney::"
            "test_the_outbound_shipping_recovered_comes_off_the_loss"
        ),
    ),
    Revert(
        name="X12 -- the headline total did not say how many returns it covered",
        file="src/ret/report.py",
        old=(
            "        f\"  {_money(total_net_cost(assessments))} is what the {suspicious} \"\n"
            "        f\"flagged returns have cost the business\"\n"
        ),
        new=(
            "        f\"  {_money(total_net_cost(assessments))} is what the flagged \"\n"
            "        f\"returns have cost the business\"\n"
        ),
        caught_by=(
            "tests/test_ret_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_returns_they_cover"
        ),
    ),
    Revert(
        name="X13 -- the customer total was read as if it were about the same returns",
        file="src/ret/report.py",
        old=(
            "        f\"  {_money(total_customer_cost(customer_assessments))} is what the \"\n"
            "        f\"{len(customer_assessments)} customers on the book cost in total\"\n"
        ),
        new=(
            "        f\"  {_money(total_customer_cost(customer_assessments))} is what the \"\n"
            "        f\"customers on the book cost in total\"\n"
        ),
        caught_by=(
            "tests/test_ret_report.py::TestTheHeadline::"
            "test_the_two_totals_cover_different_books_and_say_so"
        ),
    ),
    Revert(
        name="X14 -- a customer under the floor was given a rate anyway",
        file="src/ret/report.py",
        old=(
            "        if customer.return_rate is None:\n"
        ),
        new=(
            "        if False:\n"
        ),
        also=[
            (
                "            lines.append(\n"
                "                f\"    return rate      not enough orders for the rate to mean \"\n"
                "                f\"anything\"\n"
                "            )\n"
                "        else:\n"
                "            lines.append(f\"    return rate      {customer.return_rate:.0%}\")\n",
                "            lines.append(f\"    return rate      0%\")\n",
            ),
        ],
        caught_by=(
            "tests/test_ret_report.py::TestTheCustomerBlock::"
            "test_a_customer_under_the_floor_is_told_the_rate_means_nothing"
        ),
    ),
    Revert(
        name="X15 -- the parts of a return did not add up to its net cost",
        file="src/ret/report.py",
        old=(
            "    lines.append(f\"    net cost         {_money(assessment.net_cost)}\")\n"
        ),
        new=(
            "    lines.append(f\"    net cost         {_money(assessment.net_cost + 25.0)}\")\n"
        ),
        caught_by=(
            "tests/test_ret_report.py::TestTheReturnBlock::"
            "test_the_parts_add_up_to_the_net_cost"
        ),
    ),
    Revert(
        name="X16 -- the goods that never came back were not reported at all",
        file="src/ret/engine.py",
        old=(
            "    if ret.goods_recovered:\n"
            "        return None\n"
            "    if customer is not None and customer.has_been_charged_no_show_fee:\n"
        ),
        new=(
            "    if True:\n"
            "        return None\n"
            "    if customer is not None and customer.has_been_charged_no_show_fee:\n"
        ),
        caught_by=(
            "tests/test_ret_report.py::TestWhatToDo::"
            "test_it_explains_the_goods_that_never_came_back"
        ),
    ),
    Revert(
        name="X17 -- a return dated after the review was judged as though it had happened",
        file="src/ret/engine.py",
        old=(
            "    if ret.return_date <= policy.as_at:\n"
            "        return None\n"
        ),
        new=(
            "    return None\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_a_return_dated_after_the_review_is_a_finding"
        ),
    ),
    Revert(
        name="X18 -- the order discount was left on the margin",
        file="src/ret/engine.py",
        old=(
            "        share = min(1.0, returned_total / order_total)\n"
            "        margin -= order.discount * share\n"
        ),
        new=(
            "        share = min(1.0, returned_total / order_total)\n"
            "        margin -= 0.0 * share\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheMoney::"
            "test_an_order_discount_comes_off_the_margin"
        ),
    ),
    Revert(
        name="X19 -- a customer who had already paid a no-show fee was told to pay again",
        file="src/ret/engine.py",
        old=(
            "    if customer is not None and customer.has_been_charged_no_show_fee:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_a_customer_already_charged_a_no_show_fee_is_not_charged_again"
        ),
    ),
    Revert(
        name="X20 -- the replacement finding did not say which order it replaces",
        file="src/ret/engine.py",
        old=(
            "    if order.replaces_order_id is not None:\n"
            "        came_after = (\n"
            "            f\" It replaces {order.replaces_order_id}, which the customer had \"\n"
            "            f\"already sent back.\"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        came_after = \"\"\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_the_replacement_finding_names_the_order_it_replaces"
        ),
    ),
    Revert(
        name=(
            "X21 -- the net cost booked the revenue instead of the cash out "
            "of pocket"
        ),
        file="src/ret/engine.py",
        old=(
            "    net_cost = (\n"
            "        goods_loss\n"
            "        + handling_cost\n"
            "        + shipping_loss\n"
            "        + restocking_fee_owed\n"
            "        - recovered\n"
            "    )\n"
        ),
        new=(
            "    net_cost = (\n"
            "        goods_loss\n"
            "        + handling_cost\n"
            "        + shipping_loss\n"
            "        + restocking_fee_owed\n"
            "        + margin_never_earned\n"
            "        - recovered\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheMoney::"
            "test_the_net_cost_is_the_cash_and_not_the_revenue"
        ),
    ),
    Revert(
        name=(
            "X22 -- the restocking fee rate changed no money at all, so the "
            "policy knob was a lie"
        ),
        file="src/ret/engine.py",
        old=(
            "    owed = _returned_value(ret, order) * policy.restocking_fee_percentage\n"
        ),
        new=(
            "    owed = 0.0\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_the_restocking_fee_rate_changes_the_money"
        ),
    ),
    Revert(
        name=(
            "X23 -- the refund card was compared against every card on the "
            "order, so a multi-card order was reported wrongly"
        ),
        file="src/ret/engine.py",
        old=(
            "    for item in ret.items:\n"
            "        ordered = order.item(item.sku)\n"
            "        if ordered is None:\n"
            "            continue\n"
            "        if ordered.payment_card_last4 == ret.refund_card_last4:\n"
            "            continue\n"
        ),
        new=(
            "    for item in order.items:\n"
            "        ordered = item\n"
            "        if ordered.payment_card_last4 == ret.refund_card_last4:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheFindings::"
            "test_a_refund_to_the_card_that_paid_for_the_returned_item_is_not"
        ),
    ),
    Revert(
        name=(
            "X24 -- the return quantity was not capped by the quantity "
            "ordered, so one item could be costed five times over"
        ),
        file="src/ret/engine.py",
        old=(
            "        counted = _counted_quantity(ret, order, item.sku)\n"
            "        total_cost = unit_cost * counted\n"
        ),
        new=(
            "        counted = item.quantity\n"
            "        total_cost = unit_cost * counted\n"
        ),
        caught_by=(
            "tests/test_ret_engine.py::TestTheMoney::"
            "test_more_cannot_come_back_than_was_bought"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse
    -- is the checker breaking, and it would count as guarded for
    every defect it touched. Only a FAILED test counts.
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
