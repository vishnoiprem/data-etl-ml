#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs **that one test**, and
requires a `FAILED ` line.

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


def src_line(*parts: str) -> str:
    """A line of source, quoted the way the reverts need it.

    Some of the lines a revert puts back are longer than this file is
    allowed to be, so they are assembled from pieces here rather than
    written out in one piece.
    """
    return "".join(parts) + "\n"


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
    # ------------------------------------------------------------------
    # Class A -- a rule that fires more broadly than its subject
    # ------------------------------------------------------------------
    Revert(
        name="X1 -- a refunded order was counted as settled revenue",
        file="src/msc/engine.py",
        old=(
            "    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        return 0.0\n"
            "    return order.gross_amount - order.refunded_amount\n"
        ),
        new=(
            "    if order.status is OrderStatus.CANCELLED:\n"
            "        return 0.0\n"
            "    return order.gross_amount - order.refunded_amount\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheBandIsMeasuredOnSettledRevenue::"
            "test_a_refunded_order_counts_nothing_even_if_the_amount_was_not_recorded"
        ),
    ),
    Revert(
        name="X2 -- a cancelled order was counted as settled revenue",
        file="src/msc/engine.py",
        old=(
            "    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        return 0.0\n"
        ),
        new=(
            "    if order.status is OrderStatus.REFUNDED:\n"
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheBandIsMeasuredOnSettledRevenue::"
            "test_a_cancelled_order_is_not_settled_revenue"
        ),
    ),
    Revert(
        name="X3 -- a part-refunded order counted its gross towards the band",
        file="src/msc/engine.py",
        old=(
            "    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        return 0.0\n"
            "    return order.gross_amount - order.refunded_amount\n"
        ),
        new=(
            "    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        return 0.0\n"
            "    return order.gross_amount\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheBandIsMeasuredOnSettledRevenue::"
            "test_a_part_refunded_order_counts_only_the_net"
        ),
    ),
    Revert(
        name="X4 -- the band floor was exclusive, so a seller on the threshold paid more",
        file="src/msc/engine.py",
        old=(
            "        if revenue >= floor and (best_floor is None or floor > best_floor):\n"
        ),
        new=(
            "        if revenue > floor and (best_floor is None or floor > best_floor):\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheBand::test_the_band_floor_is_inclusive"
        ),
    ),
    Revert(
        name="X5 -- the schedule was read in the order it was given",
        file="src/msc/engine.py",
        old=(
            "        if revenue >= floor and (best_floor is None or floor > best_floor):\n"
            "            best_floor = floor\n"
            "            best_rate = rate\n"
        ),
        new=(
            "        if revenue >= floor and best_floor is None:\n"
            "            best_floor = floor\n"
            "            best_rate = rate\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheBand::"
            "test_the_schedule_does_not_have_to_be_in_order"
        ),
    ),
    Revert(
        name="X6 -- a clawback was raised on a refunded order with no fee behind it",
        file="src/msc/engine.py",
        old=(
            "    if fee <= _EPSILON and clawed <= _EPSILON:\n"
            "        # No fee was ever collected on this order, so there is nothing\n"
            "        # to claw back and nothing to claw it back *from*. A rule that\n"
            "        # fired here would be raising a clawback against a seller for\n"
            "        # money the platform never took.\n"
            "        return leaks\n"
        ),
        new=(
            "    if False:\n"
            "        return leaks\n"
        ),
        also=[
            (
                "    if clawed >= fee - _EPSILON:\n"
                "        # The fee has been clawed back in full. Nothing is missing.\n"
                "        return leaks\n",
                "    if clawed >= fee - _EPSILON and fee > _EPSILON:\n"
                "        # The fee has been clawed back in full. Nothing is missing.\n"
                "        return leaks\n",
            ),
            (
                "    if shortfall <= _EPSILON:\n"
                "        # There is nothing short. A row for a shortfall of nothing\n"
                "        # would be a row that reports a recovery of zero and still\n"
                "        # counts in the totals.\n"
                "        return leaks\n",
                "    if False:\n"
                "        return leaks\n",
            ),
        ],
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_a_refunded_order_with_no_fee_has_nothing_to_claw_back"
        ),
    ),
    Revert(
        name="X7 -- a seller who had already been credited was clawed back again",
        file="src/msc/engine.py",
        old=(
            "    if seller is not None and seller.refund_already_credited:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_a_seller_who_has_already_been_credited_is_not_clawed_back_again"
        ),
    ),
    Revert(
        name="X8 -- a clawback with no fee behind it was not a leak",
        file="src/msc/engine.py",
        old=(
            "    if clawed > fee + _EPSILON:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_a_clawback_with_no_fee_behind_it_is_a_leak"
        ),
    ),
    Revert(
        name="X9 -- the platform was allowed to charge for its own risk hold",
        file="src/msc/engine.py",
        old=(
            "        if order.platform_hold:\n"
            "            # The payout is late because the platform held it. That is\n"
            "            # the platform's own fault and the platform may not charge\n"
            "            # the seller for it.\n"
            "            expected = 0.0\n"
        ),
        new=(
            "        if False:\n"
            "            expected = 0.0\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheLatePayout::"
            "test_a_fee_charged_on_a_held_payout_is_a_leak"
        ),
    ),
    Revert(
        name="X10 -- a payout the platform held was still said to earn a fee",
        file="src/msc/engine.py",
        old=(
            "        if order.platform_hold:\n"
            "            # The payout is late because the platform held it. That is\n"
            "            # the platform's own fault and the platform may not charge\n"
            "            # the seller for it.\n"
            "            expected = 0.0\n"
        ),
        new=(
            "        if False:\n"
            "            expected = 0.0\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheLatePayout::"
            "test_a_payout_the_platform_held_does_not_earn_a_fee"
        ),
    ),
    Revert(
        name="X11 -- an orphan debit was clawed back off the seller",
        file="src/msc/engine.py",
        old=(
            "                route=Route.INVESTIGATE,\n"
            "                direction=Direction.UNKNOWN,\n"
        ),
        new=(
            "                route=Route.CLAWBACK,\n"
            "                direction=Direction.PLATFORM_OWED,\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheOrphanDebit::"
            "test_an_orphan_debit_is_investigated_not_clawed_back"
        ),
    ),
    Revert(
        name="X12 -- an orphan debit with no money in it was still a leak",
        file="src/msc/engine.py",
        old=(
            "        amount = abs(line.amount)\n"
            "        if amount <= _EPSILON:\n"
            "            continue\n"
        ),
        new=(
            "        amount = abs(line.amount)\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheOrphanDebit::"
            "test_an_orphan_debit_with_no_money_is_not_a_leak"
        ),
    ),
    Revert(
        name="X13 -- a line from another period was reviewed",
        file="src/msc/engine.py",
        old=(
            "    lines = tuple(line for line in book.lines if line.period == book.period)\n"
        ),
        new=(
            "    lines = tuple(book.lines)\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheScope::"
            "test_a_line_from_another_period_does_not_appear"
        ),
    ),
    Revert(
        name="X14 -- an order from another period was reviewed",
        file="src/msc/engine.py",
        old=(
            "        if order.period in (\"\", book.period)\n"
        ),
        new=(
            "        if True\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheScope::"
            "test_an_order_from_another_period_does_not_appear"
        ),
    ),
    # ------------------------------------------------------------------
    # Class B -- a money figure worked out from a different quantity
    # ------------------------------------------------------------------
    Revert(
        name="X15 -- the commission was charged on the gross, not the net",
        file="src/msc/engine.py",
        old=(
            "    return net_amount(order) * rate\n"
        ),
        new=(
            "    return order.gross_amount * rate\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheCommission::"
            "test_a_part_refunded_order_owes_commission_on_the_net"
        ),
    ),
    Revert(
        name="X16 -- the processing fee was charged on the gross, not the net",
        file="src/msc/engine.py",
        old=(
            src_line(
                "    return net_amount(order) * policy.processing_fee_pct",
                " + policy.processing_fee_flat",
            )
        ),
        new=(
            src_line(
                "    return order.gross_amount * policy.processing_fee_pct",
                " + policy.processing_fee_flat",
            )
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheProcessingFee::"
            "test_a_part_refunded_order_owes_the_fee_on_the_net"
        ),
    ),
    Revert(
        name="X17 -- the late-payout fee was charged on every day late",
        file="src/msc/engine.py",
        old=(
            "    return max(0, days_late - grace_days)\n"
        ),
        new=(
            "    return max(0, days_late)\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheLatePayout::"
            "test_the_fee_is_charged_on_the_billable_days_not_the_total"
        ),
    ),
    Revert(
        name="X18 -- the fee was charged on the payout as it was posted, not on its size",
        file="src/msc/engine.py",
        old=(
            "        payout_amount = abs(payout.amount)\n"
        ),
        new=(
            "        payout_amount = abs(payout.amount) + 1.0\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheLatePayout::"
            "test_a_late_payout_with_no_fee_charged_is_a_leak"
        ),
    ),
    Revert(
        name="X19 -- the duplicate fee was the first one posted, not the second",
        file="src/msc/engine.py",
        old=(
            src_line(
                "        ordered = sorted(fee_lines, ",
                "key=lambda line: (line.posted_on, line.line_id))",
            )
            + "        for line in ordered[1:]:\n"
        ),
        new=(
            src_line(
                "        ordered = sorted(fee_lines, ",
                "key=lambda line: (line.posted_on, line.line_id))",
            )
            + "        for line in ordered[:1]:\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestOrderIndependence::"
            "test_the_duplicate_fee_is_the_same_whichever_way_round"
        ),
    ),
    Revert(
        name="X20 -- the severity was cut on the net, not on the money at stake",
        file="src/msc/engine.py",
        old=(
            "        severity=_severity_for(leak.gross_leak, policy),\n"
        ),
        new=(
            "        severity=_severity_for(leak.gross_leak - leak.cost, policy),\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_gross_leak_not_the_net"
        ),
    ),
    Revert(
        name="X21 -- the headline total was the net, not the sum of the printed rows",
        file="src/msc/engine.py",
        old=(
            "    return sum(leak.gross_leak for leak in leaks)\n"
        ),
        new=(
            "    return sum(leak.net_recoverable for leak in leaks)\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheTotals::"
            "test_the_gross_total_is_the_sum_of_the_printed_figures"
        ),
    ),
    Revert(
        name="X22 -- the money owed to sellers counted the money the platform is owed",
        file="src/msc/engine.py",
        old=(
            src_line(
                "        leak.gross_leak for leak in leaks ",
                "if leak.direction is Direction.SELLER_OWED",
            )
        ),
        new=(
            "        leak.gross_leak\n"
            "        for leak in leaks\n"
            "        if leak.direction is not Direction.SELLER_OWED\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheTotals::"
            "test_the_owed_total_is_only_the_money_the_sellers_are_owed"
        ),
    ),
    # ------------------------------------------------------------------
    # Class C -- a cost charged where it cannot occur
    # ------------------------------------------------------------------
    Revert(
        name="X23 -- a credit cost the platform a clawback fee",
        file="src/msc/engine.py",
        old=(
            "        if leak.route is Route.DISPUTE:\n"
            "            return _with_cost(leak, policy.evidence_pack_cost)\n"
            "        return leak\n"
        ),
        new=(
            "        if leak.route is Route.DISPUTE:\n"
            "            return _with_cost(leak, policy.evidence_pack_cost)\n"
            "        return _with_cost(leak, policy.clawback_cost)\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRoute::test_a_credit_costs_nothing"
        ),
    ),
    Revert(
        name="X24 -- a disputed clawback was charged for both the dispute and the clawback",
        file="src/msc/engine.py",
        old=(
            "            policy.evidence_pack_cost,\n"
            "        )\n"
        ),
        new=(
            "            policy.evidence_pack_cost + policy.clawback_cost,\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRoute::"
            "test_a_dispute_is_settled_with_evidence_and_not_with_a_clawback"
        ),
    ),
    Revert(
        name="X25 -- a clawback below the floor was raised anyway",
        file="src/msc/engine.py",
        old=(
            "    if leak.gross_leak < policy.smallest_clawback_worth_raising:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRoute::test_a_leak_below_the_floor_is_left_alone"
        ),
    ),
    Revert(
        name="X26 -- a clawback that cost more than the leak was raised anyway",
        file="src/msc/engine.py",
        old=(
            "    if policy.clawback_cost >= leak.gross_leak:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRoute::"
            "test_a_leak_that_costs_more_to_file_than_it_is_worth_is_left_alone"
        ),
    ),
    Revert(
        name="X27 -- a leak outside the dispute window was still clawed back",
        file="src/msc/engine.py",
        old=(
            "    if line is not None and not _in_dispute_window(line, policy):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRoute::"
            "test_a_leak_outside_the_dispute_window_cannot_be_clawed_back"
        ),
    ),
    Revert(
        name="X28 -- the dispute window was measured from the order date",
        file="src/msc/engine.py",
        old=(
            "    cutoff = policy.as_at - timedelta(days=policy.dispute_window_days)\n"
            "    return line.posted_on >= cutoff\n"
        ),
        new=(
            "    cutoff = policy.as_at - timedelta(days=policy.dispute_window_days)\n"
            "    return True\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRoute::"
            "test_a_leak_outside_the_dispute_window_cannot_be_clawed_back"
        ),
    ),
    # ------------------------------------------------------------------
    # The defects found while building this that the spec did not list
    # ------------------------------------------------------------------
    Revert(
        name="X29 -- a tier change was applied to orders that had already settled",
        file="src/msc/engine.py",
        old=(
            "    revenue = 0.0\n"
            "    for other in _seller_orders_in_period(book, order.seller_id):\n"
            "        if _orders_by_date(other, order) <= 0:\n"
            "            revenue += net_amount(other)\n"
        ),
        new=(
            "    revenue = 0.0\n"
            "    for other in _seller_orders_in_period(book, order.seller_id):\n"
            "        revenue += net_amount(other)\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheTierReassessment::"
            "test_a_tier_change_is_not_retroactive"
        ),
    ),
    Revert(
        name="X30 -- the fee on a refunded order was reported twice, by two rules",
        file="src/msc/engine.py",
        old=(
            "    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        # The sale did not happen. The fee has to come back to the\n"
            "        # seller, and that is the refund clawback rule's job -- it\n"
            "        # knows whether the platform has already credited it back.\n"
            "        # Reporting it here as well would count the same money twice.\n"
            "        return leaks\n"
        ),
        new=(
            "    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        for line in fee_lines:\n"
            "            if line.amount <= _EPSILON:\n"
            "                continue\n"
            "            leaks.append(\n"
            "                Leak(\n"
            "                    line_id=line.line_id,\n"
            "                    kind=LeakKind.PROCESSING_FEE_REFUNDED,\n"
            "                    order_id=order.order_id,\n"
            "                    seller_id=order.seller_id,\n"
            "                    period=book.period,\n"
            "                    gross_leak=line.amount,\n"
            "                    cost=0.0,\n"
            "                    route=Route.CREDIT,\n"
            "                    direction=Direction.SELLER_OWED,\n"
            "                    severity=_severity_for(line.amount, policy),\n"
            "                    status=order.status,\n"
            "                    detail=((\"charged\", line.amount), (\"due\", 0.0)),\n"
            "                    reason_text=\"duplicate\",\n"
            "                    action_text=\"duplicate\",\n"
            "                )\n"
            "            )\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_a_fee_on_a_refunded_order_that_was_never_clawed_back_is_a_leak"
        ),
    ),
    Revert(
        name="X31 -- the report did not say which way the money was going",
        file="src/msc/report.py",
        old=(
            "    if leak.direction is Direction.PLATFORM_OWED:\n"
            "        return \"platform is owed it\"\n"
            "    if leak.direction is Direction.SELLER_OWED:\n"
            "        return \"seller is owed it\"\n"
            "    return \"nobody knows yet\"\n"
        ),
        new=(
            "    return \"platform is owed it\"\n"
        ),
        caught_by=(
            "tests/test_msc_report.py::TestTheLeakBlock::"
            "test_the_block_says_which_way_the_money_goes"
        ),
    ),
    Revert(
        name="X32 -- the report did not say what it costs to file each leak",
        file="src/msc/report.py",
        old=(
            "    lines.append(f\"    filing costs  {_money(leak.cost)}\")\n"
        ),
        new=(
            "    lines.append(\"    filing costs  0.00\")\n"
        ),
        caught_by=(
            "tests/test_msc_report.py::TestTheLeakBlock::"
            "test_the_money_in_the_block_is_the_money_in_the_leak"
        ),
    ),
    Revert(
        name="X33 -- the report said the wrong figure was owed to sellers",
        file="src/msc/report.py",
        old=(
            "        f\"  {_money(total_owed_to_sellers(leaks))} of that is money the \"\n"
            "        f\"platform owes its sellers\"\n"
        ),
        new=(
            "        f\"  {_money(total_gross_leak(leaks))} of that is money the \"\n"
            "        f\"platform owes its sellers\"\n"
        ),
        caught_by=(
            "tests/test_msc_report.py::TestTheHeadline::"
            "test_the_owe_line_only_counts_money_the_platform_owes"
        ),
    ),
    Revert(
        name="X36 -- a fee kept on a cancelled order was not reported",
        file="src/msc/engine.py",
        old=(
            "    if order.status not in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):\n"
            "        return leaks\n"
        ),
        new=(
            "    if order.status is not OrderStatus.REFUNDED:\n"
            "        return leaks\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_a_fee_kept_on_a_cancelled_order_is_a_leak"
        ),
    ),
    Revert(
        name="X37 -- a cancelled order was described as refunded",
        file="src/msc/engine.py",
        old=(
            "    what_happened = (\n"
            "        \"was refunded\"\n"
            "        if order.status is OrderStatus.REFUNDED\n"
            "        else \"was cancelled\"\n"
            "    )\n"
        ),
        new=(
            "    what_happened = \"was refunded in full\"\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_the_reason_says_cancelled_and_not_refunded"
        ),
    ),
    Revert(
        name="X38 -- a cancelled order was described as refunded in the commission rule",
        file="src/msc/engine.py",
        old=(
            "        what_happened = (\n"
            "            \"was refunded in full\"\n"
            "            if order.status is OrderStatus.REFUNDED\n"
            "            else \"was cancelled\"\n"
            "        )\n"
        ),
        new=(
            "        what_happened = \"was refunded in full\"\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheCommission::"
            "test_the_reason_on_a_cancelled_order_says_cancelled"
        ),
    ),
    Revert(
        name="X39 -- the action on a cancelled order said it was a refund",
        file="src/msc/engine.py",
        old=(
            "    what_it_is_for = (\n"
            "        \"the refund\"\n"
            "        if order.status is OrderStatus.REFUNDED\n"
            "        else \"the cancelled order\"\n"
            "    )\n"
        ),
        new=(
            "    what_it_is_for = \"the refund\"\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_the_action_on_a_cancelled_order_does_not_say_the_refund"
        ),
    ),
    Revert(
        name="X40 -- the label on a cancelled order said it was a refund",
        file="src/msc/model.py",
        old=(
            "        if self.status is OrderStatus.CANCELLED:\n"
            "            if self.kind is LeakKind.COMMISSION_ON_REFUND:\n"
            "                return \"commission charged on a cancelled order\"\n"
            "            if self.kind is LeakKind.PROCESSING_FEE_REFUNDED:\n"
            "                return \"processing fee charged on a cancelled order\"\n"
            "        return self.kind.name\n"
        ),
        new=(
            "        return self.kind.name\n"
        ),
        caught_by=(
            "tests/test_msc_engine.py::TestTheRefundClawback::"
            "test_the_label_on_a_cancelled_order_says_cancelled"
        ),
    ),
    Revert(
        name="X34 -- the report left the worst leak off the attention list",
        file="src/msc/report.py",
        old=(
            "    for leak in _by_severity(leaks):\n"
            "        lines.append(\n"
            "            f\"  {leak.line_id}  \"\n"
        ),
        new=(
            "    for leak in _by_severity(leaks)[1:]:\n"
            "        lines.append(\n"
            "            f\"  {leak.line_id}  \"\n"
        ),
        caught_by=(
            "tests/test_msc_report.py::TestTheAttentionList::"
            "test_every_leak_appears_in_the_list"
        ),
    ),
    Revert(
        name="X35 -- the report did not explain what the severities mean",
        file="src/msc/report.py",
        old=(
            "    lines.append(\"  none         nothing is wrong here\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_msc_report.py::TestTheHeadline::test_every_severity_is_explained"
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
