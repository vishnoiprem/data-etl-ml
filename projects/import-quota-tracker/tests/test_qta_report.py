"""Tests for what the reader sees.

The report is where a set of numbers becomes advice, and the rules it
has to obey are about the reader rather than about the arithmetic:

- the three numbers in a quota -- the **limit**, what **everybody**
  has used, what **this business** has used -- are shown apart;
- a figure that is an **expectation** is never introduced as a fact;
- a quota that **stops trade** is never filed with one that **costs
  money**, because they are different problems;
- quantities in **different measures** are never added together; and
- every quota the tool judges is **shown somewhere**.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from qta import (  # noqa: E402
    Forecast,
    Measure,
    Policy,
    Quota,
    QuotaKind,
    QuotaLine,
    Status,
    assess,
)
from qta.report import (  # noqa: E402
    render_book,
    render_report,
    render_verdicts,
)

POLICY = Policy(watch_threshold=0.80, tight_threshold=0.95, notice_days=30)

START = date(2026, 1, 1)
END = date(2026, 12, 31)
MID = date(2026, 6, 30)


def quota(
    quota_id: str = "Q-1",
    description: str = "widgets",
    limit: float = 1000.0,
    used_by_all: float = 0.0,
    kind: QuotaKind = QuotaKind.ABSOLUTE,
    measure: Measure = Measure.UNITS,
) -> Quota:
    return Quota(
        quota_id=quota_id,
        description=description,
        tariff_code="1234",
        origin_country="Brazil",
        kind=kind,
        measure=measure,
        limit=limit,
        used_by_all=used_by_all,
        period_start=START,
        period_end=END,
    )


def line(
    quota_obj: Quota | None = None,
    consumed: float = 0.0,
    forecast_quantity: float | None = None,
    forecast_value: float | None = None,
    note: str = "",
    as_of: date = MID,
) -> QuotaLine:
    forecast = None
    if forecast_quantity is not None or forecast_value is not None:
        forecast = Forecast(
            quota_id=(quota_obj or quota()).quota_id,
            quantity=forecast_quantity or 0.0,
            value=forecast_value or 0.0,
        )
    # "Everybody has used" includes this business, so a fixture that
    # draws more than everybody has used is impossible data.
    return QuotaLine(
        quota=quota_obj or quota(),
        consumed=consumed,
        forecast=forecast,
        as_of=as_of,
        note=note,
    )


def book(*lines: QuotaLine, policy: Policy = POLICY):
    return assess(lines, policy, MID)


def section(text: str, heading: str, next_heading: str) -> str:
    """The lines under one heading, so the test reads cleanly."""
    start = text.index(heading) + len(heading)
    end = text.index(next_heading, start)
    return text[start:end]


class TestTheHeadline:
    def test_the_number_of_quotas_is_stated(self):
        the_book = book(line(quota(limit=1000.0), consumed=100.0))
        assert "1 quotas" in render_book(the_book)

    def test_the_date_the_book_was_run_on_is_stated(self):
        the_book = book(line(consumed=100.0))
        assert "2026-06-30" in render_book(the_book)

    def test_a_book_with_no_quotas_says_so(self):
        the_book = book()
        assert "there are no quotas to look at" in render_book(the_book)

    def test_the_number_worth_acting_on_is_stated(self):
        the_book = book(
            line(quota("Q-A", limit=1000.0), consumed=100.0),
            line(quota("Q-B", limit=1000.0, used_by_all=1000.0), consumed=100.0),
        )
        text = render_book(the_book)
        assert "2 quotas, 1 of them worth acting on" in text

    def test_the_worst_severity_is_stated(self):
        the_book = book(line(quota(limit=1000.0), consumed=1200.0))
        assert "the worst of them is critical" in render_book(the_book)

    def test_the_shortfall_is_stated_per_measure(self):
        # The defect: the shortfall was one number across quotas in
        # different measures, so tonnes and dollars were added
        # together.
        the_book = book(
            line(
                quota("Q-A", limit=1000.0, used_by_all=400.0),
                consumed=200.0,
                forecast_quantity=600.0,
            ),
            line(
                quota(
                    "Q-B",
                    limit=2_000_000.0,
                    used_by_all=1_500_000.0,
                    measure=Measure.VALUE,
                ),
                consumed=400_000.0,
                forecast_value=450_000.0,
            ),
        )
        text = render_book(the_book)
        assert "200.00 units of the expected trade does not fit" in text
        assert "350,000.00 value of the expected trade does not fit" in text

    def test_the_shortfall_is_never_one_number_across_measures(self):
        the_book = book(
            line(
                quota("Q-A", limit=1000.0, used_by_all=400.0),
                consumed=200.0,
                forecast_quantity=600.0,
            ),
            line(
                quota(
                    "Q-B",
                    limit=2_000_000.0,
                    used_by_all=1_500_000.0,
                    measure=Measure.VALUE,
                ),
                consumed=400_000.0,
                forecast_value=450_000.0,
            ),
        )
        text = render_book(the_book)
        assert "351,200.00" not in text


class TestWhereTheProblemsAreFiled:
    def test_a_quota_that_stops_trade_is_filed_under_what_stops_trade(self):
        the_book = book(line(quota(limit=1000.0, used_by_all=900.0), consumed=200.0))
        text = render_book(the_book)
        stopped = section(text, "WHAT STOPS TRADE", "WHAT COSTS MONEY")
        assert "Q-1" in stopped

    def test_a_tariff_rate_quota_is_filed_under_what_costs_money(self):
        # The defect: it was filed under what stops trade, but the
        # goods can still be imported at the ordinary rate.
        the_book = book(
            line(
                quota(limit=1000.0, used_by_all=900.0, kind=QuotaKind.TARIFF_RATE),
                consumed=200.0,
            )
        )
        text = render_book(the_book)
        stopped = section(text, "WHAT STOPS TRADE", "WHAT COSTS MONEY")
        costing = text[text.index("WHAT COSTS MONEY"):]
        assert "Q-1" not in stopped
        assert "Q-1" in costing

    def test_the_headline_says_how_many_stop_trade_and_how_many_cost(self):
        the_book = book(
            line(quota("Q-A", limit=1000.0, used_by_all=900.0), consumed=200.0),
            line(
                quota(
                    "Q-B",
                    limit=1000.0,
                    used_by_all=900.0,
                    kind=QuotaKind.TARIFF_RATE,
                ),
                consumed=200.0,
            ),
        )
        text = render_book(the_book)
        assert "1 of them stop trade outright" in text
        assert "1 of them cost money instead" in text

    def test_a_quota_with_room_is_not_filed_under_either(self):
        the_book = book(line(quota(limit=1000.0), consumed=100.0))
        text = render_book(the_book)
        stopped = section(text, "WHAT STOPS TRADE", "WHAT COSTS MONEY")
        costing = text[text.index("WHAT COSTS MONEY"):text.index("WHAT TO DO")]
        assert "Q-1" not in stopped
        assert "Q-1" not in costing


class TestOneQuotaInFull:
    def test_the_three_numbers_are_shown_apart(self):
        # The defect: the limit, what everybody used and what this
        # business used were run together, so a reader could not tell
        # how much was actually available to them.
        the_book = book(line(quota(limit=1000.0, used_by_all=600.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "the quota allows" in text
        assert "other importers have used" in text
        assert "this business has used" in text
        assert "left for this business" in text

    def test_the_other_importers_are_not_called_everybody(self):
        # The defect: the report called the other importers'
        # consumption "everybody", which is the one confusion this
        # tool exists to avoid.
        the_book = book(line(quota(limit=1000.0, used_by_all=600.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "everybody has used" not in text
        assert "used up by everyone" not in text

    def test_the_three_numbers_carry_their_own_values(self):
        the_book = book(line(quota(limit=1000.0, used_by_all=600.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "1,000.00 units" in text
        assert "600.00 units" in text
        assert "200.00 units" in text

    def test_the_headroom_is_shown(self):
        # 400 was left for everybody and this business has taken 200,
        # so 200 is left for this business.
        the_book = book(line(quota(limit=1000.0, used_by_all=600.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "left for this business" in text
        assert "200.00 units" in text

    def test_the_status_and_severity_are_shown(self):
        the_book = book(line(quota(limit=1000.0, used_by_all=900.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "exhausted" in text
        assert "critical" in text

    def test_the_forecast_is_marked_as_an_expectation(self):
        # The defect: a forecast that is not yet a fact was shown in
        # the same column as the numbers that are.
        the_book = book(
            line(quota(limit=1000.0, used_by_all=400.0), consumed=200.0,
                 forecast_quantity=600.0)
        )
        text = render_verdicts(the_book)
        assert "expected to use" in text
        assert "expected, not yet used" in text

    def test_the_days_left_are_shown(self):
        the_book = book(line(quota(limit=1000.0), consumed=100.0))
        text = render_verdicts(the_book)
        assert "days left in the period" in text

    def test_the_burn_rate_is_shown(self):
        the_book = book(line(quota(limit=1000.0), consumed=100.0))
        text = render_verdicts(the_book)
        assert "using per day" in text

    def test_the_note_is_shown(self):
        the_book = book(line(quota(limit=1000.0), consumed=100.0, note="our programme"))
        assert "our programme" in render_verdicts(the_book)

    def test_the_action_is_shown(self):
        the_book = book(line(quota(limit=1000.0, used_by_all=900.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "WHAT TO DO" in text


class TestWhatIsLeft:
    def test_a_business_over_the_cap_is_told_how_far_over(self):
        # The defect: the report showed the business a negative
        # headroom, which read as a mystery number rather than as
        # the fact that it had gone over the cap.
        the_book = book(line(quota(limit=1200.0, used_by_all=900.0), consumed=1350.0))
        text = render_verdicts(the_book)
        assert "over the cap by" in text
        assert "150.00 units" in text

    def test_the_quota_is_over_by_both_draws_together(self):
        # 900 from the other importers and 1,350 from this business is
        # 2,250 against a quota of 1,200, so it is over by 1,050.
        the_book = book(line(quota(limit=1200.0, used_by_all=900.0), consumed=1350.0))
        text = render_verdicts(the_book)
        assert "the quota is over by" in text
        assert "1,050.00 units" in text

    def test_a_quota_used_up_by_the_others_is_not_the_business_s_fault(self):
        # The defect: the report said "left for this business: -610",
        # which blamed the business for the other importers' use of
        # the quota.
        the_book = book(line(quota(limit=800.0, used_by_all=800.0), consumed=610.0))
        text = render_verdicts(the_book)
        assert "-610" not in text
        assert "the quota has gone" in text
        assert "over the cap by" not in text

    def test_a_business_with_room_is_told_how_much(self):
        the_book = book(line(quota(limit=1000.0, used_by_all=600.0), consumed=200.0))
        text = render_verdicts(the_book)
        assert "left for this business" in text
        assert "200.00 units" in text
        assert "the quota is over by" not in text


class TestWhatToDo:
    def test_a_quota_that_stops_trade_says_to_find_another_source(self):
        the_book = book(line(quota(limit=1000.0, used_by_all=900.0), consumed=200.0))
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "another source" in action

    def test_a_tariff_rate_quota_says_the_rate_is_gone(self):
        the_book = book(
            line(
                quota(limit=1000.0, used_by_all=900.0, kind=QuotaKind.TARIFF_RATE),
                consumed=200.0,
            )
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "preferential rate" in action
        assert "ordinary rate" in action

    def test_a_breached_quota_says_the_goods_are_over_the_cap(self):
        the_book = book(line(quota(limit=1000.0), consumed=1200.0))
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "over the cap" in action

    def test_a_tight_quota_with_a_shortfall_says_where_the_shortfall_goes(self):
        # The defect: the action said only "book the space now", which
        # is a plan that cannot work -- the part that does not fit still
        # has to go somewhere.
        the_book = book(
            line(
                quota(limit=1000.0, used_by_all=400.0),
                consumed=200.0,
                forecast_quantity=600.0,
            )
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "book the space now" in action
        assert "200.00" in action
        assert "another source" in action

    def test_a_tight_quota_with_a_shortfall_names_the_space_that_is_left(self):
        # 400 was left for everybody, this business has taken 200, so
        # 400 is still there for it -- and 200 of the forecast does not
        # fit on top of it.
        the_book = book(
            line(
                quota(limit=1000.0, used_by_all=400.0),
                consumed=200.0,
                forecast_quantity=600.0,
            )
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "400.00 units is left for this business" in action

    def test_a_tight_tariff_rate_quota_with_a_shortfall_says_it_costs_more(self):
        the_book = book(
            line(
                quota(limit=1000.0, used_by_all=400.0, kind=QuotaKind.TARIFF_RATE),
                consumed=200.0,
                forecast_quantity=600.0,
            )
        )
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "book the space now" in action
        assert "ordinary rate" in action

    def test_nothing_to_do_is_said_when_there_is_nothing_to_do(self):
        the_book = book(line(quota(limit=1000.0), consumed=100.0))
        text = render_book(the_book)
        action = section(text, "WHAT TO DO", "WHAT THE STATUSES MEAN")
        assert "nothing here is worth acting on" in action


class TestTheLegends:
    def test_every_status_is_explained(self):
        the_book = book(line(consumed=100.0))
        text = render_book(the_book)
        legend = text[text.index("WHAT THE STATUSES MEAN"):]
        for status in ("breached", "exhausted", "tight", "watch", "clear"):
            assert status in legend

    def test_every_severity_is_explained(self):
        the_book = book(line(consumed=100.0))
        text = render_book(the_book)
        legend = text[text.index("WHAT THE SEVERITIES MEAN"):]
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in legend

    def test_every_kind_of_quota_is_explained(self):
        the_book = book(line(consumed=100.0))
        text = render_book(the_book)
        legend = text[text.index("WHAT THE KINDS OF QUOTA MEAN"):]
        for kind in ("absolute", "tariff_rate", "country", "antidumping"):
            assert kind in legend

    def test_the_legend_has_no_status_the_tool_never_produces(self):
        from qta import Status

        the_book = book(line(consumed=100.0))
        text = render_book(the_book)
        legend = section(text, "WHAT THE STATUSES MEAN", "WHAT THE SEVERITIES MEAN")
        for row in legend.splitlines():
            if not row.strip():
                continue
            status = row.strip().split()[0]
            assert status in {s.value for s in Status}


class TestTheWholeReport:
    def test_the_report_has_the_summary_and_every_quota(self):
        the_book = book(
            line(quota("Q-A", limit=1000.0), consumed=100.0),
            line(quota("Q-B", limit=1000.0, used_by_all=900.0), consumed=100.0),
        )
        text = render_report(the_book)
        assert "THE QUOTAS" in text
        assert "THE QUOTA  Q-A" in text
        assert "THE QUOTA  Q-B" in text

    def test_the_report_never_leaves_a_quota_out(self):
        the_book = book(
            line(quota("Q-A", limit=1000.0), consumed=100.0),
            line(quota("Q-B", limit=1000.0), consumed=200.0),
            line(quota("Q-C", limit=1000.0), consumed=300.0),
        )
        text = render_report(the_book)
        for code in ("Q-A", "Q-B", "Q-C"):
            assert f"THE QUOTA  {code}" in text
