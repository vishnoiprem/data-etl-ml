"""The reports: what the buyer reads, and what it has to say."""

from datetime import date
from decimal import Decimal

from renewal import (
    Contract,
    RenewalPolicy,
    render_actions,
    render_detail,
    render_summary,
    render_watch,
    watch,
)

AS_OF = date(2026, 11, 30)

POLICY = RenewalPolicy(
    target_decision_days=60,
    acceptable_over_market=Decimal("0.05"),
    walk_away_increase=Decimal("0.15"),
    minimum_value=Decimal("5000.00"),
)

WIDTH = 78


def contract(supplier: str = "Marchmont Contracts", **kwargs) -> Contract:
    defaults = {
        "service": "delivery and haulage",
        "current_annual_cost": Decimal("48000.00"),
        "renews_on": date(2027, 1, 15),
        "notice_days": 60,
        "expected_increase": Decimal("0.08"),
        "market_price": Decimal("46000.00"),
        "can_exit": True,
        "exit_cost": Decimal("0"),
        "switching_days": 30,
        "service_score": 88.0,
    }
    defaults.update(kwargs)
    return Contract(supplier=supplier, **defaults)


def flat(text: str) -> str:
    """A report as one line, so a sentence can be looked for in it."""
    return " ".join(text.split())


class TestThePage:
    def test_no_line_is_wider_than_the_page(self):
        the_watch = watch(
            [
                contract("A very long supplier name indeed", renews_on=date(2027, 1, 15)),
                contract("B", renews_on=date(2026, 12, 1), notice_days=60),
                contract(
                    "C",
                    renews_on=date(2027, 6, 1),
                    market_price=None,
                    expected_increase=Decimal("0.02"),
                ),
            ],
            POLICY,
            AS_OF,
        )
        for text in (
            render_summary(the_watch),
            render_watch(the_watch),
            render_actions(the_watch),
            render_detail(the_watch, the_watch.contracts[0]),
        ):
            for line in text.splitlines():
                assert len(line) <= WIDTH, f"{len(line)} characters: {line!r}"

    def test_the_watchlist_table_fits_on_the_page(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        for line in render_watch(the_watch).splitlines():
            assert len(line) <= WIDTH

    def test_the_summary_fits_on_the_page(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        for line in render_summary(the_watch).splitlines():
            assert len(line) <= WIDTH

    def test_a_long_supplier_name_is_cut_to_fit(self):
        the_watch = watch(
            [contract("Marchmont Contracts and Haulage Limited")], POLICY, AS_OF
        )
        for line in render_watch(the_watch).splitlines():
            assert len(line) <= WIDTH


class TestTheSummary:
    def test_the_number_of_contracts_is_shown(self):
        the_watch = watch([contract("A"), contract("B")], POLICY, AS_OF)
        summary = render_summary(the_watch)
        assert "Contracts coming up" in summary
        assert "2" in summary

    def test_the_count_of_contracts_is_the_right_count(self):
        the_watch = watch([contract("A"), contract("B"), contract("C")], POLICY, AS_OF)
        summary = render_summary(the_watch)
        assert "Contracts coming up" in summary
        # Three contracts, and the number three is on the page.
        assert "3" in summary

    def test_the_money_at_stake_is_shown(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        assert "3,840.00" in render_summary(the_watch)

    def test_the_money_already_committed_is_kept_apart(self):
        # A contract past its deadline and one not. The money above the
        # market on the committed one cannot be saved, so it is not
        # counted with the money that can still be argued about.
        contracts = [
            contract(
                "Gone",
                renews_on=date(2026, 12, 1),
                notice_days=60,
                current_annual_cost=Decimal("10000.00"),
                market_price=Decimal("5000.00"),
            ),
            contract(
                "Winnable",
                renews_on=date(2027, 6, 1),
                notice_days=60,
                current_annual_cost=Decimal("10000.00"),
                market_price=Decimal("5000.00"),
            ),
        ]
        summary = render_summary(watch(contracts, POLICY, AS_OF))
        assert "5,800.00" in summary
        assert "still winnable" in summary
        assert "already committed" in summary

    def test_the_verdict_says_what_is_overdue(self):
        the_watch = watch(
            [contract("Marchmont Contracts", renews_on=date(2026, 12, 1))], POLICY, AS_OF
        )
        verdict = flat(render_summary(the_watch))
        assert "Marchmont Contracts" in verdict
        assert "committed" in verdict

    def test_the_verdict_uses_the_right_verb_for_one_contract(self):
        the_watch = watch(
            [contract("Marchmont Contracts", renews_on=date(2026, 12, 1))], POLICY, AS_OF
        )
        verdict = flat(render_summary(the_watch))
        assert "has committed" in verdict
        assert "have committed" not in verdict

    def test_the_verdict_uses_the_right_verb_for_several_contracts(self):
        the_watch = watch(
            [
                contract("Marchmont Contracts", renews_on=date(2026, 12, 1)),
                contract("Whitlock Fixings", renews_on=date(2026, 12, 1)),
            ],
            POLICY,
            AS_OF,
        )
        verdict = flat(render_summary(the_watch))
        assert "have committed" in verdict

    def test_an_empty_book_says_so(self):
        summary = render_summary(watch([], POLICY, AS_OF))
        assert "no contracts" in summary


class TestTheWatchlist:
    def test_the_supplier_is_listed(self):
        the_watch = watch([contract("Marchmont Contracts")], POLICY, AS_OF)
        assert "Marchmont Contracts" in render_watch(the_watch)

    def test_the_deadline_is_shown(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        assert "16 Nov 2026" in render_watch(the_watch)

    def test_a_passed_deadline_says_passed_not_a_negative_number(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        watchlist = render_watch(the_watch)
        assert "passed" in watchlist
        assert "-14" not in watchlist

    def test_the_money_now_and_at_renewal_are_both_shown(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        watchlist = render_watch(the_watch)
        assert "48,000.00" in watchlist
        assert "51,840.00" in watchlist

    def test_the_watchlist_has_its_own_title(self):
        # The summary is called THE RENEWAL WATCH. The list of
        # contracts must not carry the same title, or the two reports
        # look like one.
        the_watch = watch([contract()], POLICY, AS_OF)
        assert "THE WATCHLIST" in render_watch(the_watch)
        assert "THE RENEWAL WATCH" not in render_watch(the_watch)

    def test_an_empty_book_says_so(self):
        assert "no contracts" in render_watch(watch([], POLICY, AS_OF))


class TestTheActions:
    def test_each_action_is_a_heading(self):
        contracts = [
            contract("Gone", renews_on=date(2026, 12, 1), notice_days=60),
            contract(
                "Fine",
                renews_on=date(2027, 6, 1),
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
        ]
        actions = render_actions(watch(contracts, POLICY, AS_OF))
        assert "PRICE COMMITTED" in actions
        assert "MONITOR" in actions

    def test_the_supplier_is_under_its_action(self):
        contracts = [
            contract("Gone", renews_on=date(2026, 12, 1), notice_days=60),
        ]
        actions = render_actions(watch(contracts, POLICY, AS_OF))
        assert "Gone" in actions
        assert "delivery and haulage" in actions

    def test_the_reasons_are_given(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        actions = render_actions(the_watch)
        assert "committed" in flat(actions)

    def test_the_actions_come_in_the_right_order(self):
        # The thing that has already committed comes first, because it
        # cannot be acted on any more but still needs saying.
        contracts = [
            contract(
                "Fine",
                renews_on=date(2027, 6, 1),
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
            contract("Gone", renews_on=date(2026, 12, 1), notice_days=60),
        ]
        actions = render_actions(watch(contracts, POLICY, AS_OF))
        assert actions.index("PRICE COMMITTED") < actions.index("MONITOR")

    def test_an_empty_book_says_so(self):
        assert "no contracts" in render_actions(watch([], POLICY, AS_OF))


class TestTheDetail:
    def test_the_numbers_are_shown(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "48,000.00" in detail
        assert "51,840.00" in detail
        assert "3,840.00" in detail

    def test_the_increase_is_shown_as_a_percentage(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "8.0%" in detail

    def test_the_deadline_is_shown(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "16 Nov 2026" in detail

    def test_the_market_price_is_shown_when_there_is_one(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "46,000.00" in detail
        assert "Above the market" in detail

    def test_no_market_line_when_there_is_no_market_price(self):
        the_watch = watch([contract(market_price=None)], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "The market price" not in detail

    def test_the_action_is_shown(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "price committed" in detail

    def test_the_notes_are_shown(self):
        the_watch = watch(
            [contract(notes="Ask for a shorter notice next time.")], POLICY, AS_OF
        )
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "shorter notice" in flat(detail)

    def test_no_notes_section_when_there_are_no_notes(self):
        the_watch = watch([contract()], POLICY, AS_OF)
        detail = render_detail(the_watch, the_watch.contracts[0])
        assert "NOTES" not in detail
