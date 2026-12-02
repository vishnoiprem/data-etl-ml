"""Tests for the trading bot's broker logic.

Position sizing and position tracking are the two places a mistake
turns into money. Both are testable without an exchange: the sizer is
a pure function and the state is an in-memory SQLite database.
"""

from __future__ import annotations

import sqlite3

import pytest

from broker.sizer import size_position
from broker.state import (
    Alert,
    Decision,
    Signal,
    State,
    Trade,
    build_test_state,
)


@pytest.fixture
def state() -> State:
    """An in-memory state."""
    s = build_test_state()
    yield s
    s.close()


class TestPositionSizing:
    """The sizing rule is fixed notional, capped by cash, rounded down
    to whole shares."""

    def test_the_notional_is_the_number_of_shares_times_the_price(self):
        decision = size_position(signal_price=50.0, available_cash=10_000.0)
        assert decision.shares == 4
        assert decision.notional == 200.0

    def test_a_fractional_share_is_rounded_down(self):
        """You cannot buy half a share. Rounding up would commit more
        cash than the rule allows."""
        decision = size_position(signal_price=60.0, available_cash=10_000.0)
        assert decision.shares == 3
        assert decision.notional == 180.0

    def test_the_position_cap_limits_the_notional(self):
        """Twenty percent of the cash is the hard cap on one name."""
        decision = size_position(
            signal_price=10.0, available_cash=1_000.0, notional_per_trade=200.0
        )
        # 20% of 1000 is 200, which is the notional, so the cap bites
        # only when the cash is smaller than the notional allows.
        assert decision.notional == 200.0

    def test_a_small_account_is_capped_by_its_cash(self):
        decision = size_position(
            signal_price=10.0, available_cash=100.0, notional_per_trade=200.0
        )
        # 20% of 100 is 20, which buys 2 shares at $10.
        assert decision.shares == 2
        assert decision.notional == 20.0
        assert decision.capped

    def test_a_signal_that_costs_more_than_the_cash_is_refused(self):
        """A buy you cannot fund is not a small buy. It is no buy."""
        decision = size_position(signal_price=500.0, available_cash=100.0)
        assert decision.shares == 0
        assert "insufficient cash" in decision.reason

    def test_a_zero_price_is_refused(self):
        decision = size_position(signal_price=0.0, available_cash=10_000.0)
        assert decision.shares == 0
        assert "non-positive price" in decision.reason

    def test_a_negative_price_is_refused(self):
        decision = size_position(signal_price=-10.0, available_cash=10_000.0)
        assert decision.shares == 0
        assert "non-positive price" in decision.reason

    def test_a_price_that_is_not_a_number_is_refused(self):
        """An infinite price from a bad data feed would otherwise
        size a position of zero shares and look like a real
        decision."""
        decision = size_position(signal_price=float("inf"), available_cash=10_000.0)
        assert decision.shares == 0
        assert "non-positive price" in decision.reason

    def test_a_price_too_large_for_one_share_is_refused(self):
        decision = size_position(signal_price=1_000.0, available_cash=100.0)
        assert decision.shares == 0


class TestSignals:
    """A signal is recorded once. Seeing it twice is not two
    signals."""

    def test_a_new_signal_is_recorded(self, state):
        sig = Signal(ticker="AAPL", ts="2026-01-01T10:00:00", action="BUY", price=150.0)
        assert state.record_signal(sig) is True

    def test_the_same_signal_twice_is_only_recorded_once(self, state):
        sig = Signal(ticker="AAPL", ts="2026-01-01T10:00:00", action="BUY", price=150.0)
        state.record_signal(sig)
        assert state.record_signal(sig) is False

    def test_a_signal_without_a_decision_is_unseen(self, state):
        state.record_signal(Signal("AAPL", "2026-01-01T10:00:00", "BUY", 150.0))
        unseen = state.unseen_buy_signals()
        assert len(unseen) == 1
        assert unseen[0].ticker == "AAPL"

    def test_a_signal_with_a_decision_is_no_longer_unseen(self, state):
        state.record_signal(Signal("AAPL", "2026-01-01T10:00:00", "BUY", 150.0))
        state.record_decision(
            Decision(
                id=0, ticker="AAPL", signal_ts="2026-01-01T10:00:00",
                verdict="BUY", notional=200.0, shares=1, reason="ok",
                decided_at="2026-01-01T10:00:01",
            )
        )
        assert state.unseen_buy_signals() == []

    def test_a_sell_signal_is_not_a_buy_signal(self, state):
        state.record_signal(Signal("AAPL", "2026-01-01T10:00:00", "SELL", 150.0))
        assert state.unseen_buy_signals() == []


class TestDecisions:
    """One decision per signal. Two decisions for one signal is two
    trades."""

    def test_a_decision_is_recorded(self, state):
        dec = Decision(
            id=0, ticker="AAPL", signal_ts="2026-01-01T10:00:00",
            verdict="BUY", notional=200.0, shares=1, reason="ok",
            decided_at="2026-01-01T10:00:01",
        )
        recorded = state.record_decision(dec)
        assert recorded.id > 0

    def test_a_second_decision_for_the_same_signal_is_refused(self, state):
        dec = Decision(
            id=0, ticker="AAPL", signal_ts="2026-01-01T10:00:00",
            verdict="BUY", notional=200.0, shares=1, reason="ok",
            decided_at="2026-01-01T10:00:01",
        )
        state.record_decision(dec)
        with pytest.raises(sqlite3.IntegrityError):
            state.record_decision(dec)

    def test_a_decision_is_found_by_ticker_and_timestamp(self, state):
        state.record_decision(
            Decision(
                id=0, ticker="AAPL", signal_ts="2026-01-01T10:00:00",
                verdict="BUY", notional=200.0, shares=1, reason="ok",
                decided_at="2026-01-01T10:00:01",
            )
        )
        found = state.decision_for("AAPL", "2026-01-01T10:00:00")
        assert found is not None
        assert found.verdict == "BUY"

    def test_an_unknown_decision_is_none(self, state):
        assert state.decision_for("NOPE", "2026-01-01T10:00:00") is None

    def test_has_decision_reports_correctly(self, state):
        assert state.has_decision("AAPL", "2026-01-01T10:00:00") is False
        state.record_decision(
            Decision(
                id=0, ticker="AAPL", signal_ts="2026-01-01T10:00:00",
                verdict="BUY", notional=200.0, shares=1, reason="ok",
                decided_at="2026-01-01T10:00:01",
            )
        )
        assert state.has_decision("AAPL", "2026-01-01T10:00:00") is True


class TestOpenPositions:
    """The cost basis of the remaining shares.

    This is the rule that is easy to get wrong: selling reduces the
    share count but never reduces the cost basis. Selling 50 of 100
    shares bought at $50 leaves an average cost of $50, not $30.
    """

    def test_a_single_buy_is_an_open_position(self, state):
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=100,
                fill_price=50.0, notional=5_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        positions = state.open_positions()
        assert positions["AAPL"]["shares"] == 100
        assert positions["AAPL"]["avg_cost"] == 50.0

    def test_a_fully_sold_position_is_not_open(self, state):
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=100,
                fill_price=50.0, notional=5_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        state.record_trade(
            Trade(
                id=0, decision_id=2, ticker="AAPL", side="SELL", shares=100,
                fill_price=60.0, notional=6_000.0, filled_at="2026-01-02T10:00:00",
            )
        )
        assert state.open_positions() == {}

    def test_a_partial_sell_keeps_the_original_cost_basis(self, state):
        """Bought 100 at $50, sold 50 at $60.

        The remaining 50 shares still cost $50 each. Subtracting the
        sell proceeds would give $30, which is a realised gain, not a
        cost basis.
        """
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=100,
                fill_price=50.0, notional=5_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        state.record_trade(
            Trade(
                id=0, decision_id=2, ticker="AAPL", side="SELL", shares=50,
                fill_price=60.0, notional=3_000.0, filled_at="2026-01-02T10:00:00",
            )
        )
        positions = state.open_positions()
        assert positions["AAPL"]["shares"] == 50
        assert positions["AAPL"]["avg_cost"] == 50.0
        # The cost basis of the shares still held is $2,500, not the
        # $5,000 that was originally spent. The sold shares took
        # their own cost basis with them.
        assert positions["AAPL"]["total_cost"] == 2_500.0

    def test_a_partial_sell_does_not_raise_the_average_cost(self, state):
        """The bug: the average cost was the full purchase cost over
        the reduced share count, so it went *up* when you sold part
        of a position."""
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=100,
                fill_price=50.0, notional=5_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        before = state.open_positions()["AAPL"]["avg_cost"]
        state.record_trade(
            Trade(
                id=0, decision_id=2, ticker="AAPL", side="SELL", shares=50,
                fill_price=60.0, notional=3_000.0, filled_at="2026-01-02T10:00:00",
            )
        )
        after = state.open_positions()["AAPL"]["avg_cost"]
        assert before == 50.0
        assert after == 50.0

    def test_the_sell_price_does_not_change_the_cost_basis(self, state):
        """Selling at a profit does not raise the cost of what is
        left. The profit is realised; the cost basis is not."""
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=10,
                fill_price=100.0, notional=1_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        state.record_trade(
            Trade(
                id=0, decision_id=2, ticker="AAPL", side="SELL", shares=5,
                fill_price=500.0, notional=2_500.0, filled_at="2026-01-02T10:00:00",
            )
        )
        positions = state.open_positions()
        assert positions["AAPL"]["avg_cost"] == 100.0
        assert positions["AAPL"]["total_cost"] == 500.0

    def test_two_buys_average_the_cost(self, state):
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=10,
                fill_price=100.0, notional=1_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        state.record_trade(
            Trade(
                id=0, decision_id=2, ticker="AAPL", side="BUY", shares=10,
                fill_price=200.0, notional=2_000.0, filled_at="2026-01-02T10:00:00",
            )
        )
        positions = state.open_positions()
        assert positions["AAPL"]["shares"] == 20
        assert positions["AAPL"]["avg_cost"] == 150.0

    def test_tickers_are_separate(self, state):
        state.record_trade(
            Trade(
                id=0, decision_id=1, ticker="AAPL", side="BUY", shares=10,
                fill_price=100.0, notional=1_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        state.record_trade(
            Trade(
                id=0, decision_id=2, ticker="MSFT", side="BUY", shares=5,
                fill_price=200.0, notional=1_000.0, filled_at="2026-01-01T10:00:00",
            )
        )
        positions = state.open_positions()
        assert set(positions) == {"AAPL", "MSFT"}
        assert positions["AAPL"]["shares"] == 10
        assert positions["MSFT"]["shares"] == 5


class TestAlerts:
    """Alerts are set, listed and retired."""

    def test_an_alert_is_added(self, state):
        alert = state.add_alert("AAPL", "price_above", 200.0, "when it breaks 200")
        assert alert.id > 0
        assert alert.active
        assert alert.threshold == 200.0

    def test_an_active_alert_is_listed(self, state):
        state.add_alert("AAPL", "price_above", 200.0, None)
        assert len(state.list_alerts(only_active=True)) == 1

    def test_a_deactivated_alert_is_not_listed_as_active(self, state):
        alert = state.add_alert("AAPL", "price_above", 200.0, None)
        state.deactivate_alert(alert.id)
        assert state.list_alerts(only_active=True) == []

    def test_a_deactivated_alert_is_still_in_the_full_list(self, state):
        """The history is worth keeping. The alert did fire."""
        alert = state.add_alert("AAPL", "price_above", 200.0, None)
        state.deactivate_alert(alert.id)
        assert len(state.list_alerts(only_active=False)) == 1

    def test_an_alert_is_found_by_id(self, state):
        created = state.add_alert("AAPL", "price_above", 200.0, "note")
        alert = state.get_alert(created.id)
        assert alert is not None
        assert alert.ticker == "AAPL"
        assert alert.threshold == 200.0
        assert alert.note == "note"

    def test_an_unknown_alert_is_none(self, state):
        assert state.get_alert(9999) is None

    def test_the_last_price_is_recorded(self, state):
        created = state.add_alert("AAPL", "price_above", 200.0, None)
        state.update_alert_price(created.id, 210.0)
        alert = state.get_alert(created.id)
        assert alert.last_price == 210.0
