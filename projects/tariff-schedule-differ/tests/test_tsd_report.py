"""Tests for what the reader sees.

The report is where a set of numbers becomes advice, and the rules
it has to obey are about the reader rather than about the
arithmetic:

- the figures have to **reconcile**, because a reader who adds them
  up has to land on the number above them;
- a finding has to be filed under the heading it belongs to -- a line
  that is blocked is not a line that costs money;
- every finding has to be **shown**, and every finding the tool works
  out has to end in something the reader can do;
- a word has to **mean what it says**. "The duty rate" is a
  percentage. "It costs money" has to be money.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tsd import (  # noqa: E402
    Policy,
    Schedule,
    ScheduleLine,
    TradeLine,
    diff,
)
from tsd.report import (  # noqa: E402
    render_book,
    render_impacts,
    render_report,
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


def book(*, old=None, new=None, trade_lines=None):
    return diff(
        old or schedule(),
        new or schedule(),
        trade_lines if trade_lines is not None else (),
        POLICY,
    )


def section(text: str, heading: str, next_heading: str) -> str:
    """The lines under one heading, so the test reads cleanly."""
    start = text.index(heading) + len(heading)
    end = text.index(next_heading, start)
    return text[start:end]


class TestTheHeadline:
    def test_the_two_schedules_are_described(self):
        the_book = book(
            old=schedule(line()),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        assert "1 lines before" in text
        assert "1 lines after" in text

    def test_the_headline_says_how_many_lines_changed(self):
        the_book = book(
            old=schedule(line(), line(code="5678")),
            new=schedule(line(rate=0.15), line(code="5678")),
            trade_lines=(trade(),),
        )
        assert "1 lines changed" in render_book(the_book)

    def test_two_schedules_that_are_the_same_say_so(self):
        the_book = book(old=schedule(line()), new=schedule(line()), trade_lines=(trade(),))
        assert "the two schedules are the same" in render_book(the_book)

    def test_the_cost_and_the_saving_are_both_in_the_headline(self):
        the_book = book(
            old=schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            new=schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.05)),
            trade_lines=(trade(code="1111"), trade(code="2222")),
        )
        text = render_book(the_book)
        assert "5,000.00 of the changes cost money" in text
        assert "5,000.00 of them save money" in text

    def test_the_net_is_stated_once_and_clearly(self):
        # The defect: the net figure was printed twice, once as a
        # share of something that was not a share.
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        assert "a net 5,000.00 more to pay" in text
        assert text.count("5,000.00") >= 2

    def test_the_duty_totals_are_stated_and_reconcile(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        assert "duty before the change 10,000.00" in text
        assert "after it 15,000.00" in text
        assert "which is 5,000.00 more" in text

    def test_the_headline_says_how_much_of_the_book_the_change_reaches(self):
        the_book = book(
            old=schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            new=schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.10)),
            trade_lines=(trade(code="1111"), trade(code="2222")),
        )
        text = render_book(the_book)
        assert "100,000.00 of trade" in text
        assert "50.0% of the book" in text

    def test_the_book_total_is_stated(self):
        the_book = book(old=schedule(line()), new=schedule(line(rate=0.15)),
                        trade_lines=(trade(),))
        assert "100,000.00 of trade in total" in render_book(the_book)


class TestWhereTheChangesAreFiled:
    def test_a_blocked_line_is_not_filed_under_what_costs_money(self):
        # The defect: a blocked line appeared in the list of things
        # that cost money, with a 0.00 next to it.
        the_book = book(
            old=schedule(line()),
            new=schedule(line(restricted=True)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        costing = section(text, "WHAT COSTS MONEY", "WHAT SAVES MONEY")
        assert "1234" not in costing
        assert "none" in costing

    def test_a_blocked_line_is_filed_under_what_is_blocked(self):
        the_book = book(
            old=schedule(line()),
            new=schedule(line(restricted=True)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        blocked = section(text, "WHAT IS BLOCKED", "WHAT TO DO")
        assert "1234" in blocked
        assert "needs a licence" in blocked

    def test_a_removed_line_is_filed_under_what_is_blocked(self):
        the_book = book(old=schedule(line()), new=schedule(), trade_lines=(trade(),))
        text = render_book(the_book)
        blocked = section(text, "WHAT IS BLOCKED", "WHAT TO DO")
        assert "cannot be imported at all" in blocked

    def test_a_saving_is_filed_under_what_saves_money(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.05)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        saving = section(text, "WHAT SAVES MONEY", "WHAT IS BLOCKED")
        assert "5,000.00 less to pay" in saving
        assert "1234 -> 5,000.00" in saving

    def test_a_line_the_business_does_not_use_is_not_filed_under_what_costs_money(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(),
        )
        text = render_book(the_book)
        costing = section(text, "WHAT COSTS MONEY", "WHAT SAVES MONEY")
        assert "1234" not in costing


class TestWhatToDo:
    def test_a_costing_change_says_what_to_do(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE CHANGES MEAN")
        assert "re-price it" in action
        assert "5,000.00" in action

    def test_a_saving_says_to_claim_it_back(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.05)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE CHANGES MEAN")
        assert "claim it back" in action

    def test_a_blocked_line_says_to_get_a_licence(self):
        the_book = book(
            old=schedule(line()),
            new=schedule(line(restricted=True)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE CHANGES MEAN")
        assert "licence" in action

    def test_a_removed_line_says_to_find_another_line(self):
        the_book = book(old=schedule(line()), new=schedule(), trade_lines=(trade(),))
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE CHANGES MEAN")
        assert "find another line" in action

    def test_nothing_worth_acting_on_is_said_so(self):
        # A change to a line the business does not use is worth no
        # instruction.
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(),
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE CHANGES MEAN")
        assert "nothing here is worth acting on" in action


class TestOneChangeInFull:
    def test_the_line_carries_its_code_and_description(self):
        the_book = book(
            old=schedule(line(description="widgets")),
            new=schedule(line(rate=0.15, description="widgets")),
            trade_lines=(trade(),),
        )
        text = render_impacts(the_book)
        assert "1234  widgets" in text

    def test_the_change_states_the_rate_movement(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_impacts(the_book)
        assert "rate moved by          5.0 points" in text

    def test_the_change_states_the_preference_movement(self):
        the_book = book(
            old=schedule(line(rate=0.20, preferential_rate=0.00)),
            new=schedule(line(rate=0.20, preferential_rate=0.05)),
            trade_lines=(trade(qualifies=True),),
        )
        text = render_impacts(the_book)
        assert "preference moved by    5.0 points" in text

    def test_the_change_states_the_measure_movement(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.10, additional_measure=0.25)),
            trade_lines=(trade(),),
        )
        text = render_impacts(the_book)
        assert "measure moved by       25.0 points" in text

    def test_the_trade_under_the_line_is_stated(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(shipments=7),),
        )
        text = render_impacts(the_book)
        assert "100,000.00 over 7 shipments" in text

    def test_a_line_with_no_trade_says_none(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(),
        )
        text = render_impacts(the_book)
        assert "trade under the line" in text
        assert "none" in text

    def test_the_duty_before_and_after_are_stated(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_impacts(the_book)
        assert "duty before                 10,000.00" in text
        assert "duty after                  15,000.00" in text

    def test_the_impact_is_named(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        assert "IMPACT      costs_money" in render_impacts(the_book)

    def test_the_reason_is_given(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_impacts(the_book)
        assert "WHY" in text
        assert "5,000.00" in text


class TestUnchangedLines:
    def test_an_unchanged_line_with_trade_says_the_amount(self):
        # The defect: an unchanged line got the same detail block as
        # a change, which buried the changes among the noise.
        the_book = book(old=schedule(line()), new=schedule(line()), trade_lines=(trade(),))
        text = render_impacts(the_book)
        assert "has not changed, and 100,000.00 of trade is on it" in text
        assert "duty before" not in text

    def test_an_unchanged_line_with_no_trade_says_so(self):
        the_book = book(old=schedule(line()), new=schedule(line()), trade_lines=())
        text = render_impacts(the_book)
        assert "has not changed, and nothing is imported under it" in text

    def test_an_unchanged_line_still_shows_its_code(self):
        # "Not in the list of changes" and "not in the schedule" are
        # different things.
        the_book = book(old=schedule(line()), new=schedule(line()), trade_lines=())
        assert "1234  widgets" in render_impacts(the_book)


class TestTheLegends:
    def test_every_change_kind_is_explained(self):
        the_book = book(old=schedule(line()), new=schedule(line(rate=0.15)),
                        trade_lines=(trade(),))
        text = render_book(the_book)
        legend = section(text, "WHAT THE CHANGES MEAN", "WHAT THE IMPACTS MEAN")
        for kind in ("rate_up", "rate_down", "preference_changed", "measure_added",
                     "measure_removed", "measure_changed", "restricted",
                     "unrestricted", "added", "removed", "description_changed",
                     "unchanged"):
            assert kind in legend

    def test_every_impact_is_explained(self):
        the_book = book(old=schedule(line()), new=schedule(line(rate=0.15)),
                        trade_lines=(trade(),))
        text = render_book(the_book)
        legend = text[text.index("WHAT THE IMPACTS MEAN"):]
        for impact in ("costs_money", "saves_money", "neutral", "nothing_does",
                       "blocks"):
            assert impact in legend

    def test_the_legend_has_no_kind_the_tool_never_produces(self):
        # The defect in an earlier project: the legend listed a
        # verdict the code could never return.
        the_book = book(old=schedule(line()), new=schedule(line(rate=0.15)),
                        trade_lines=(trade(),))
        text = render_book(the_book)
        legend = section(text, "WHAT THE CHANGES MEAN", "WHAT THE IMPACTS MEAN")
        from tsd import ChangeKind

        for line_text in legend.splitlines():
            if not line_text.strip():
                continue
            kind = line_text.strip().split()[0]
            assert kind in {k.value for k in ChangeKind}


class TestTheWholeReport:
    def test_the_report_has_the_summary_and_every_change(self):
        the_book = book(
            old=schedule(line(code="1111", rate=0.10), line(code="2222", rate=0.10)),
            new=schedule(line(code="1111", rate=0.15), line(code="2222", rate=0.05)),
            trade_lines=(trade(code="1111"), trade(code="2222")),
        )
        text = render_report(the_book)
        assert "THE SCHEDULES" in text
        assert "THE CHANGE  1111" in text
        assert "THE CHANGE  2222" in text

    def test_the_report_never_leaves_a_finding_out(self):
        # Every change the engine found has to appear in the report.
        the_book = book(
            old=schedule(line(code="1111", rate=0.10), line(code="2222")),
            new=schedule(line(code="1111", rate=0.15), line(code="2222", restricted=True)),
            trade_lines=(trade(code="1111"), trade(code="2222")),
        )
        text = render_report(the_book)
        for code in ("1111", "2222"):
            assert f"THE CHANGE  {code}" in text

    def test_the_money_in_the_report_is_the_money_in_the_book(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_report(the_book)
        assert f"{the_book.total_cost:,.2f}" in text

    def test_a_summary_with_no_changes_does_not_crash(self):
        the_book = book(old=schedule(line()), new=schedule(line()), trade_lines=())
        text = render_report(the_book)
        assert "the two schedules are the same" in text


class TestWhatTheWordsMean:
    def test_the_duty_rate_is_never_shown_as_a_money_amount(self):
        # The defect in an earlier project: a row called "duty rate"
        # carried the duty owed, which is money, not a rate.
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_report(the_book)
        # A row may not carry a money amount under the label "duty
        # rate". The legend is allowed to use the phrase in prose.
        for row in text.splitlines():
            if "duty rate" in row and row.strip().startswith("duty rate"):
                assert "%" in row
                assert "0.00" not in row

    def test_a_point_movement_is_a_percentage_not_a_share_of_the_trade(self):
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_impacts(the_book)
        assert "5.0 points" in text
        assert "5.0%" not in text

    def test_the_headline_does_not_describe_a_net_as_a_share_of_itself(self):
        # The defect: "43,000.00 of that costs money and 0.00 of it
        # saves money", where "that" was the net.
        the_book = book(
            old=schedule(line(rate=0.10)),
            new=schedule(line(rate=0.15)),
            trade_lines=(trade(),),
        )
        text = render_book(the_book)
        assert "of that costs money" not in text
        assert "of it saves money" not in text
