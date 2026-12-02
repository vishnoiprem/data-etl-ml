"""Tests for the judgement: what changed between two schedules, and
what the change is worth.

The rules these pin down are the ones that are easy to get wrong:

- a change in the schedule is not a change in the money until you
  know what the business imports under that line;
- a measure is charged on top of the rate, so a rate that came down
  can still cost more;
- a removed line is not a saving -- it is a block;
- a preferential rate only applies to trade that qualifies; and
- the duty totals have to cover the same lines as the cost.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tsd import (  # noqa: E402
    ChangeKind,
    Impact,
    Policy,
    Schedule,
    ScheduleLine,
    TradeLine,
    classify,
    diff,
)

POLICY = Policy(material_amount=100.0)


def line(
    code: str = "1234",
    description: str = "widgets",
    rate: float = 0.10,
    preferential_rate: float | None = None,
    additional_measure: float = 0.0,
    restricted: bool = False,
) -> ScheduleLine:
    return ScheduleLine(
        code=code,
        description=description,
        rate=rate,
        preferential_rate=preferential_rate,
        additional_measure=additional_measure,
        restricted=restricted,
    )


def schedule(*lines: ScheduleLine) -> Schedule:
    return Schedule(lines=lines)


def trade(
    code: str = "1234",
    value: float = 100_000.0,
    shipments: int = 10,
    qualifies: bool = False,
) -> TradeLine:
    return TradeLine(code=code, value=value, shipments=shipments, qualifies=qualifies)


class TestWhatChanged:
    def test_a_line_that_is_the_same_has_not_changed(self):
        change = classify(line(rate=0.10), line(rate=0.10))
        assert change.kind is ChangeKind.UNCHANGED

    def test_a_rate_that_went_up_is_a_rate_up(self):
        change = classify(line(rate=0.10), line(rate=0.15))
        assert change.kind is ChangeKind.RATE_UP
        assert change.rate_change == pytest.approx(0.05)

    def test_a_rate_that_came_down_is_a_rate_down(self):
        change = classify(line(rate=0.10), line(rate=0.05))
        assert change.kind is ChangeKind.RATE_DOWN
        assert change.rate_change == pytest.approx(-0.05)

    def test_a_preferential_rate_that_moved_is_a_preference_change(self):
        change = classify(
            line(rate=0.20, preferential_rate=0.00),
            line(rate=0.20, preferential_rate=0.05),
        )
        assert change.kind is ChangeKind.PREFERENCE_CHANGED
        assert change.preference_change == pytest.approx(0.05)

    def test_a_measure_that_was_added_is_a_measure_added(self):
        change = classify(line(rate=0.10), line(rate=0.10, additional_measure=0.25))
        assert change.kind is ChangeKind.MEASURE_ADDED
        assert change.measure_change == pytest.approx(0.25)

    def test_a_measure_that_was_removed_is_a_measure_removed(self):
        change = classify(
            line(rate=0.10, additional_measure=0.25),
            line(rate=0.10),
        )
        assert change.kind is ChangeKind.MEASURE_REMOVED

    def test_a_measure_that_moved_is_a_measure_changed(self):
        change = classify(
            line(rate=0.10, additional_measure=0.25),
            line(rate=0.10, additional_measure=0.10),
        )
        assert change.kind is ChangeKind.MEASURE_CHANGED

    def test_a_line_that_is_new_is_added(self):
        change = classify(None, line())
        assert change.kind is ChangeKind.ADDED

    def test_a_line_that_is_gone_is_removed(self):
        change = classify(line(), None)
        assert change.kind is ChangeKind.REMOVED

    def test_a_line_that_became_restricted_is_restricted(self):
        change = classify(line(), line(restricted=True))
        assert change.kind is ChangeKind.RESTRICTED

    def test_a_line_that_came_off_the_list_is_unrestricted(self):
        change = classify(line(restricted=True), line())
        assert change.kind is ChangeKind.UNRESTRICTED

    def test_a_description_that_changed_is_a_description_change(self):
        change = classify(line(description="old"), line(description="new"))
        assert change.kind is ChangeKind.DESCRIPTION_CHANGED

    def test_a_restriction_comes_before_the_rate(self):
        # A restricted line is a block whatever the rate does, so the
        # restriction is the finding that comes first.
        change = classify(line(rate=0.10), line(rate=0.20, restricted=True))
        assert change.kind is ChangeKind.RESTRICTED

    def test_a_measure_comes_before_the_rate(self):
        change = classify(
            line(rate=0.10),
            line(rate=0.05, additional_measure=0.25),
        )
        assert change.kind is ChangeKind.MEASURE_ADDED

    def test_the_reason_says_the_rate_moved_too(self):
        # The defect: the reason mentioned only the measure, so the
        # reader did not know the rate had come down as well.
        change = classify(
            line(rate=0.12),
            line(rate=0.10, additional_measure=0.08),
        )
        assert "additional measure" in change.reason_text
        assert "12%" in change.reason_text
        assert "10%" in change.reason_text

    def test_the_reason_for_a_removed_measure_says_the_rate_moved_too(self):
        change = classify(
            line(rate=0.20, additional_measure=0.08),
            line(rate=0.15),
        )
        assert "no longer carries" in change.reason_text
        assert "20%" in change.reason_text
        assert "15%" in change.reason_text

    def test_the_reason_for_a_changed_measure_says_the_rate_moved_too(self):
        change = classify(
            line(rate=0.20, additional_measure=0.10),
            line(rate=0.15, additional_measure=0.04),
        )
        assert "additional measure" in change.reason_text
        assert "20%" in change.reason_text
        assert "15%" in change.reason_text


class TestTheMoney:
    def test_a_rate_that_went_up_costs_money(self):
        the_book = diff(
            schedule(line(rate=0.10)),
            schedule(line(rate=0.15)),
            (trade(),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(5_000.0)
        assert the_book.changes[0].impact is Impact.COSTS_MONEY

    def test_a_rate_that_came_down_saves_money(self):
        the_book = diff(
            schedule(line(rate=0.10)),
            schedule(line(rate=0.05)),
            (trade(),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(-5_000.0)
        assert the_book.changes[0].impact is Impact.SAVES_MONEY
        assert the_book.total_saving == pytest.approx(5_000.0)

    def test_a_measure_is_charged_on_top_of_the_rate(self):
        the_book = diff(
            schedule(line(rate=0.10)),
            schedule(line(rate=0.10, additional_measure=0.25)),
            (trade(),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(25_000.0)

    def test_a_rate_that_came_down_with_a_measure_on_top_costs_more(self):
        # The rate came down by two points and the measure went on by
        # eight, so the effective rate rose from 12% to 18%.
        the_book = diff(
            schedule(line(rate=0.12)),
            schedule(line(rate=0.10, additional_measure=0.08)),
            (trade(value=500_000.0),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(30_000.0)
        assert the_book.changes[0].impact is Impact.COSTS_MONEY

    def test_the_preferential_rate_applies_to_qualifying_trade(self):
        the_book = diff(
            schedule(line(rate=0.20, preferential_rate=0.00)),
            schedule(line(rate=0.20, preferential_rate=0.05)),
            (trade(qualifies=True),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(5_000.0)

    def test_the_preferential_rate_does_not_apply_to_trade_that_does_not_qualify(self):
        the_book = diff(
            schedule(line(rate=0.20, preferential_rate=0.00)),
            schedule(line(rate=0.20, preferential_rate=0.05)),
            (trade(qualifies=False),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(0.0)
        assert the_book.changes[0].impact is Impact.NEUTRAL

    def test_a_change_to_a_line_the_business_does_not_use_is_worth_nothing(self):
        the_book = diff(
            schedule(line(code="1234")),
            schedule(line(code="1234", rate=0.15)),
            (),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(0.0)
        assert the_book.changes[0].impact is Impact.NOTHING_DOES

    def test_a_line_that_is_new_costs_nothing(self):
        the_book = diff(
            schedule(),
            schedule(line(code="9999", rate=0.20)),
            (trade(code="9999"),),
            POLICY,
        )
        assert the_book.total_cost == pytest.approx(0.0)

    def test_a_line_that_is_new_is_not_filed_as_a_cost(self):
        # Nothing was imported under the line before, so there is no
        # old duty to compare against. The change only opens a door.
        the_book = diff(
            schedule(),
            schedule(line(code="9999", rate=0.20)),
            (trade(code="9999"),),
            POLICY,
        )
        assert the_book.changes[0].impact is Impact.NEUTRAL
        assert the_book.changes[0].money == pytest.approx(0.0)
        assert the_book.costing == ()

    def test_a_removed_line_blocks_the_trade(self):
        the_book = diff(
            schedule(line()),
            schedule(),
            (trade(),),
            POLICY,
        )
        assert the_book.changes[0].impact is Impact.BLOCKS
        assert the_book.total_cost == pytest.approx(0.0)

    def test_a_restricted_line_blocks_the_trade(self):
        the_book = diff(
            schedule(line()),
            schedule(line(restricted=True)),
            (trade(),),
            POLICY,
        )
        assert the_book.changes[0].impact is Impact.BLOCKS

    def test_a_blocked_line_is_not_a_cost(self):
        # The defect: a blocked line appeared in the list of things
        # that cost money, with a 0.00 next to it.
        the_book = diff(
            schedule(line()),
            schedule(line(restricted=True)),
            (trade(),),
            POLICY,
        )
        assert the_book.costing == ()
        assert len(the_book.blocking) == 1


class TestTheTotals:
    def test_the_duty_totals_cover_the_same_lines_as_the_cost(self):
        # The defect: the duty before and the duty after did not
        # differ by the cost, because a blocked line's duty was in
        # one of the totals and not the other.
        the_book = diff(
            schedule(line(rate=0.10), line(code="5678", rate=0.05)),
            schedule(line(rate=0.15)),
            (trade(code="1234"), trade(code="5678")),
            POLICY,
        )
        assert the_book.net_duty == pytest.approx(the_book.total_cost)
        assert (
            the_book.total_new_duty - the_book.total_old_duty
        ) == pytest.approx(the_book.total_cost)

    def test_a_blocked_line_is_in_neither_duty_total(self):
        # The line is restricted but keeps its rate, so it carries a
        # duty under both schedules. It is a block, not a cost, so it
        # is in neither total -- otherwise the two totals and the cost
        # stop agreeing with each other.
        the_book = diff(
            schedule(line(code="5678", rate=0.05)),
            schedule(line(code="5678", rate=0.05, restricted=True)),
            (trade(code="5678"),),
            POLICY,
        )
        assert the_book.total_old_duty == pytest.approx(0.0)
        assert the_book.total_new_duty == pytest.approx(0.0)
        assert the_book.net_duty == pytest.approx(the_book.total_cost)

    def test_the_cost_is_the_difference_between_the_two_duty_totals(self):
        the_book = diff(
            schedule(line(rate=0.10)),
            schedule(line(rate=0.15)),
            (trade(),),
            POLICY,
        )
        assert the_book.net_duty == pytest.approx(5_000.0)
        assert the_book.total_cost == pytest.approx(5_000.0)

    def test_the_cost_and_the_saving_split_the_gross(self):
        the_book = diff(
            schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.05)),
            (trade(code="1111"), trade(code="2222")),
            POLICY,
        )
        assert the_book.total_cost_of_costing == pytest.approx(5_000.0)
        assert the_book.total_saving == pytest.approx(5_000.0)
        assert the_book.total_cost == pytest.approx(0.0)

    def test_the_costing_and_the_saving_lists_cover_the_money(self):
        the_book = diff(
            schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.05)),
            (trade(code="1111"), trade(code="2222")),
            POLICY,
        )
        assert len(the_book.costing) == 1
        assert len(the_book.saving) == 1

    def test_the_trade_under_the_changed_lines_is_what_the_change_reaches(self):
        the_book = diff(
            schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.10)),
            (trade(code="1111", value=100_000.0), trade(code="2222", value=300_000.0)),
            POLICY,
        )
        assert the_book.trade_under_changed_lines == pytest.approx(100_000.0)
        assert the_book.total_trade == pytest.approx(400_000.0)
        assert the_book.trade_under_changed_lines_share == pytest.approx(0.25)

    def test_the_material_changes_are_the_ones_worth_telling_someone_about(self):
        # The first line's rate moved by five points, the second by a
        # tenth of one -- and on this trade the second is worth less
        # than the material amount, so it is not worth telling anyone
        # about.
        the_book = diff(
            schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.1005)),
            (trade(code="1111"), trade(code="2222")),
            POLICY,
        )
        assert [i.change.code for i in the_book.material_changes] == ["1111"]


class TestTheReason:
    def test_the_reason_for_a_costing_change_names_the_money(self):
        the_book = diff(
            schedule(line(rate=0.10)),
            schedule(line(rate=0.15)),
            (trade(),),
            POLICY,
        )
        reason = the_book.changes[0].reason_text
        assert "5,000.00" in reason
        assert "100,000.00" in reason

    def test_the_reason_for_a_blocking_change_names_the_trade(self):
        the_book = diff(
            schedule(line()),
            schedule(),
            (trade(),),
            POLICY,
        )
        reason = the_book.changes[0].reason_text
        assert "100,000.00" in reason
        assert "cannot be imported" in reason

    def test_the_reason_for_a_line_with_no_trade_says_so(self):
        the_book = diff(
            schedule(line()),
            schedule(line(rate=0.15)),
            (),
            POLICY,
        )
        reason = the_book.changes[0].reason_text
        assert "does not touch this business" in reason
