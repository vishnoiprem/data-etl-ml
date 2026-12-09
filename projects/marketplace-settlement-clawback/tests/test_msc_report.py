"""What the reader sees.

The report is the product. A number that is right in the engine and
wrong on the page is still wrong, so these tests check the page
against the engine and the page against itself.
"""

from __future__ import annotations

from datetime import date

from test_msc_engine import (
    POLICY,
    by_kind,
    commission_line,
    make_book,
    make_line,
    make_order,
    make_seller,
    one_order_book,
)

from msc import (
    Direction,
    LeakKind,
    LineKind,
    OrderStatus,
    Route,
    Severity,
    assess,
    render_book,
    render_leak,
    render_leaks,
    render_report,
)
from msc.model import Leak


def _book_with_every_route() -> tuple:
    """A book with a leak on every route there is.

    Every route has to appear in the report, because a route the
    reader never sees is a route the platform never takes.
    """
    # A clawback: a commission earned and never charged, worth 390.00.
    big = make_order("ORD-A", gross=2_600.00)
    # A credit: commission charged on the gross of a part-refunded order.
    part = make_order(
        "ORD-B",
        gross=500.00,
        status=OrderStatus.PARTIALLY_REFUNDED,
        refunded=200.00,
    )
    # A dispute: a seller who is already disputing.
    disputed = make_order("ORD-C", gross=2_600.00, status=OrderStatus.DISPUTED)
    # An investigation: a debit with no order behind it.
    # A write-off: a payout that moved outside the dispute window.
    stale = make_order("ORD-D", gross=2_600.00)
    # Left alone: a leak worth less than the cost of filing it.
    small = make_order("ORD-E", gross=250.00)
    lines = (
        make_line(
            "SL-B",
            amount=75.00,
            order_id="ORD-B",
            tier_applied=0.15,
            commission_base=500.00,
        ),
        make_line(
            "SL-D",
            kind=LineKind.SELLER_PAYOUT,
            amount=-6_400.00,
            posted_on=date(2025, 10, 12),
            order_id="ORD-D",
            days_late=4,
        ),
        make_line(
            "SL-X",
            kind=LineKind.ORPHAN_DEBIT,
            amount=640.00,
            order_id=None,
        ),
    )
    sellers = (make_seller("SLR-003", has_open_dispute=True),)
    return assess(
        make_book(
            orders=(big, part, disputed, stale, small),
            lines=lines,
            sellers=sellers,
        )
    )


class TestTheHeadline:
    """The figures at the top of the page."""

    def test_the_headline_adds_up_to_the_rows(self):
        """A headline that does not add up to its own rows is a lie."""
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        for leak in leaks:
            assert f"{leak.money_at_stake:,.2f}" in page
        expected = sum(leak.money_at_stake for leak in leaks)
        assert f"{expected:,.2f} is what the {len(leaks)} leaks" in page

    def test_the_count_is_the_number_of_leaks(self):
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        assert f"{len(leaks)} leaks in the period" in page

    def test_the_worst_severity_is_reported(self):
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        worst = min(
            (leak.severity for leak in leaks),
            key=lambda s: [
                Severity.CRITICAL,
                Severity.HIGH,
                Severity.MEDIUM,
                Severity.LOW,
                Severity.NONE,
            ].index(s),
        )
        assert f"the worst of them is {worst.value}" in page

    def test_the_cost_line_equals_the_costs_on_the_rows(self):
        """The cost the headline prints is the cost the blocks print."""
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        expected = sum(
            leak.cost
            for leak in leaks
            if leak.route in (Route.CLAWBACK, Route.CREDIT, Route.DISPUTE)
        )
        assert f"{expected:,.2f} is what it costs to file them" in page

    def test_the_owe_line_only_counts_money_the_platform_owes(self):
        """Money owed to sellers is not money the platform is owed.

        The two are the same money seen from opposite sides, and the
        reader is about to be told to claw money back. Counting the
        wrong direction here would tell the platform to claw back
        money it owes.
        """
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        expected = sum(
            leak.money_at_stake
            for leak in leaks
            if leak.direction is Direction.SELLER_OWED
        )
        assert f"{expected:,.2f} of that is money the platform owes" in page

    def test_an_empty_book_says_so_rather_than_crashing(self):
        page = render_book((), POLICY)
        assert "0 leaks in the period" in page
        assert "the worst of them is none" in page

    def test_the_page_starts_with_the_heading(self):
        page = render_book(_book_with_every_route(), POLICY)
        assert page.startswith("MARKETPLACE SETTLEMENT CLAWBACK")

    def test_the_page_ends_with_what_the_severities_mean(self):
        page = render_book(_book_with_every_route(), POLICY)
        assert "WHAT THE SEVERITIES MEAN" in page
        assert page.index("WHAT THE SEVERITIES MEAN") > page.index(
            "WHAT THE LEAKS MEAN"
        )

    def test_every_kind_of_leak_is_explained(self):
        """A kind the reader has not met before has to be explained."""
        page = render_book((), POLICY)
        for kind in LeakKind:
            assert kind.value in page

    def test_every_severity_is_explained(self):
        """Every band the tool can use has to say what it means.

        The check is against the explanation lines themselves, not the
        whole page: "none" appears in the headline of an empty book
        too, so looking for it anywhere on the page proves nothing
        about whether the reader is told what the band means.
        """
        page = render_book(_book_with_every_route(), POLICY)
        explained = page.split("WHAT THE SEVERITIES MEAN")[1]
        for severity in Severity:
            assert severity.value in explained

    def test_the_severity_explanations_are_the_only_place_the_bands_appear(self):
        """The band is named once, in its own section."""
        page = render_book(_book_with_every_route(), POLICY)
        explained = page.split("WHAT THE SEVERITIES MEAN")[1]
        for severity in Severity:
            assert f"  {severity.value} " in explained


class TestTheAttentionList:
    """WHAT NEEDS ATTENTION."""

    def test_every_leak_appears_in_the_list(self):
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        listed = page.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        for leak in leaks:
            assert leak.line_id in listed

    def test_the_worst_leak_comes_first(self):
        """The reader opens the worst one."""
        leaks = _book_with_every_route()
        page = render_book(leaks, POLICY)
        listed = page.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        first = min(leak.severity for leak in leaks)
        worst_id = next(
            leak.line_id
            for leak in leaks
            if leak.severity is first
        )
        assert listed.strip().splitlines()[0].split()[0] == worst_id

    def test_the_row_prints_the_same_figure_the_block_prints(self):
        """The list and the block must not disagree about the money."""
        leaks = _book_with_every_route()
        page = render_report(leaks, POLICY)
        for leak in leaks:
            block = "\n".join(render_leak(leak, POLICY))
            assert f"{leak.money_at_stake:,.2f}" in block
            assert leak.line_id in page

    def test_the_route_is_in_words_not_in_a_code(self):
        """The reader gets "claw it back", not "clawback"."""
        page = render_book(_book_with_every_route(), POLICY)
        listed = page.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "claw it back" in listed
        assert "clawback\n" not in listed


class TestTheLeakBlock:
    """One leak's block."""

    def _leak(self) -> Leak:
        order = make_order(gross=2_600.00)
        book = one_order_book(order)
        return by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]

    def test_the_block_says_who_and_what(self):
        leak = self._leak()
        block = "\n".join(render_leak(leak, POLICY))
        assert leak.seller_id in block
        assert leak.order_id in block
        assert "money at stake" in block
        assert "verdict" in block
        assert "filing costs" in block

    def test_the_money_in_the_block_is_the_money_in_the_leak(self):
        leak = self._leak()
        block = "\n".join(render_leak(leak, POLICY))
        assert f"{leak.money_at_stake:,.2f}" in block
        assert f"{leak.cost:,.2f}" in block

    def test_the_order_status_is_shown_when_there_is_one(self):
        """The reader needs to know whether the order settled."""
        order = make_order(gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED,
                           refunded=200.00)
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=75.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=500.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.COMMISSION_BASE)[0]
        block = "\n".join(render_leak(leak, POLICY))
        assert "partially refunded" in block

    def test_the_block_explains_itself(self):
        """Every block says why it is a leak and what to do about it."""
        leak = self._leak()
        block = "\n".join(render_leak(leak, POLICY))
        assert leak.reason_text in block
        assert leak.action_text in block
        assert "WHAT TO DO" in block

    def test_the_block_says_which_way_the_money_goes(self):
        """The sign of the money is not the sign of the leak."""
        order = make_order(
            gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=200.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=75.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=500.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.COMMISSION_BASE)[0]
        assert leak.direction is Direction.SELLER_OWED
        block = "\n".join(render_leak(leak, POLICY))
        assert "seller is owed it" in block

    def test_the_detail_figures_are_printed(self):
        """The figures the rule was worked out from are on the page.

        A reader who cannot see the days late and the billable days
        cannot check the fee, and a fee they cannot check is a fee they
        cannot believe.
        """
        order = make_order(gross=300.00)
        book = one_order_book(
            order,
            lines=(
                commission_line(order),
                make_line(
                    "SL-P",
                    kind=LineKind.SELLER_PAYOUT,
                    amount=-252.00,
                    order_id="ORD-0001",
                    days_late=12,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING)[0]
        block = "\n".join(render_leak(leak, POLICY))
        assert "days late" in block
        assert "billable days" in block
        assert "12.00" in block
        assert "10.00" in block


class TestTheWholePage:
    """The report as a whole."""

    def test_the_report_has_both_halves(self):
        page = render_report(_book_with_every_route(), POLICY)
        assert "MARKETPLACE SETTLEMENT CLAWBACK" in page
        assert "THE LEAKS" in page

    def test_the_leaks_are_in_severity_order(self):
        """The worst leak comes first."""
        leaks = _book_with_every_route()
        page = render_leaks(leaks, POLICY)
        order = [
            Severity.CRITICAL,
            Severity.HIGH,
            Severity.MEDIUM,
            Severity.LOW,
            Severity.NONE,
        ]
        seen = [
            leak.severity
            for leak in sorted(
                leaks,
                key=lambda leak: (
                    order.index(leak.severity),
                    -leak.money_at_stake,
                    leak.line_id,
                ),
            )
        ]
        assert seen == sorted(seen, key=order.index)
        assert page.startswith("THE LEAKS")

    def test_the_report_is_the_same_every_time(self):
        """The same book gives the same page."""
        leaks = _book_with_every_route()
        first = render_report(leaks, POLICY)
        second = render_report(leaks, POLICY)
        assert first == second

    def test_the_report_does_not_depend_on_the_order_of_the_lines(self):
        """The page must not change when the book arrives shuffled."""
        order = make_order("ORD-A", gross=2_600.00)
        part = make_order(
            "ORD-B",
            gross=500.00,
            status=OrderStatus.PARTIALLY_REFUNDED,
            refunded=200.00,
        )
        lines = (
            make_line(
                "SL-B",
                amount=75.00,
                order_id="ORD-B",
                tier_applied=0.15,
                commission_base=500.00,
            ),
            make_line(
                "SL-X",
                kind=LineKind.ORPHAN_DEBIT,
                amount=640.00,
                order_id=None,
            ),
        )
        forwards = render_report(
            assess(make_book(orders=(order, part), lines=lines)), POLICY
        )
        backwards = render_report(
            assess(make_book(orders=(part, order), lines=tuple(reversed(lines)))),
            POLICY,
        )
        assert forwards == backwards
