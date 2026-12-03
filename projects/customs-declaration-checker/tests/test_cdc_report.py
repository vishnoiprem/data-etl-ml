"""Tests for what the reader sees.

The report is where the tool meets a person, so the rules it has to
keep are about the reader rather than the arithmetic:

- every figure in the summary **reconciles**;
- a headline and the list underneath it cover the **same
  declarations**;
- a figure that is an **expectation** is never introduced as a fact;
- every figure says **where it is counted**; and
- every finding the tool works out is **shown somewhere**.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cdc import (  # noqa: E402
    Declaration,
    Origin,
    Policy,
    Preference,
    TariffLine,
    Valuation,
    ValuationBasis,
    book,
)
from cdc.report import money, render_book, render_declaration, render_report  # noqa: E402

PHONES_WRONG = TariffLine(
    code="8517.13",
    description="smartphones",
    rate=0.00,
)
LAPTOPS = TariffLine(
    code="8471.30",
    description="portable computers",
    rate=0.00,
    preferential_rate=0.00,
)
TEXTILES = TariffLine(
    code="5208.32",
    description="cotton garments",
    rate=0.12,
    preferential_rate=0.00,
)
STEEL = TariffLine(
    code="7208.39",
    description="flat rolled iron or steel",
    rate=0.06,
    preferential_rate=0.00,
    additional_measure=0.25,
)
RESTRICTED = TariffLine(
    code="9306.30",
    description="cartridge ammunition",
    rate=0.00,
    restricted=True,
)

POLICY = Policy(material_amount=500.0, recovery_rate=0.50, value_tolerance=0.05)


def make(
    reference: str = "CD-1",
    *,
    line: TariffLine = TEXTILES,
    correct_line: TariffLine | None = None,
    country: str = "vietnam",
    qualifies: bool = False,
    value: float = 100_000.0,
    correct_value: float | None = None,
    duty_paid: float = 0.0,
    preference: Preference = Preference.NONE,
    basis: ValuationBasis = ValuationBasis.TRANSACTION_VALUE,
) -> Declaration:
    return Declaration(
        reference=reference,
        description="some goods",
        declared_line=line,
        correct_line=correct_line,
        origin=Origin(country=country, qualifies=qualifies),
        valuation=Valuation(
            basis=basis,
            customs_value=value,
            correct_value=correct_value,
        ),
        duty_paid=duty_paid,
        preference=preference,
    )


def summary(the_book) -> str:
    """The summary block, without the per-declaration detail."""
    return render_book(the_book)


class TestTheMoney:
    def test_money_has_two_decimals_and_a_thousands_separator(self):
        assert money(14400.0) == "14,400.00"

    def test_money_rounds_to_two_decimals(self):
        assert money(14400.005) == "14,400.00" or money(14400.005) == "14,400.01"


class TestTheDeclaration:
    def test_the_rate_line_shows_a_rate_and_not_a_money_amount(self):
        # The defect: the line called "duty rate" carried the duty
        # owed, so the rate itself was never shown.
        the_book = book((make(value=100_000.0),), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        rate_line = [ln for ln in lines if ln.strip().startswith("duty rate")][0]
        assert "%" in rate_line
        assert "12,000.00" not in rate_line

    def test_the_duty_owed_is_shown_on_its_own_line(self):
        the_book = book((make(value=100_000.0),), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        owed = [ln for ln in lines if ln.strip().startswith("duty owed")][0]
        assert "12,000.00" in owed

    def test_the_rate_includes_the_additional_measure(self):
        # A line with a 0% preferential rate and a 25% additional
        # measure is charged at 25%. Showing 0% makes the duty owed
        # look like it came from nowhere.
        declaration = make(
            line=STEEL,
            value=100_000.0,
            qualifies=True,
            preference=Preference.FTA,
        )
        the_book = book((declaration,), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        rate_line = [ln for ln in lines if ln.strip().startswith("duty rate")][0]
        assert "25.0%" in rate_line

    def test_the_declared_rate_is_shown_when_the_line_is_wrong(self):
        # The defect: only the *correct* line's rate was shown, so a
        # reader saw "duty rate 0.0%" next to "duty paid 14,400.00"
        # and had no way to know the duty was paid at 12% on the
        # wrong line.
        the_book = book(
            (
                make(
                    "CD-1",
                    line=TEXTILES,
                    correct_line=PHONES_WRONG,
                    value=100_000.0,
                    duty_paid=12_000.0,
                ),
            ),
            POLICY,
        )
        lines = render_declaration(the_book.verdicts[0])
        declared = [ln for ln in lines if ln.strip().startswith("declared at")][0]
        assert "12.0%" in declared
        assert "5208.32" in declared

    def test_the_declared_rate_is_not_shown_when_the_line_is_right(self):
        the_book = book((make(value=100_000.0, duty_paid=12_000.0),), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        assert not [ln for ln in lines if ln.strip().startswith("declared at")]

    def test_the_additional_measure_is_said_to_be_on_top_of_the_rate(self):
        declaration = make(
            line=STEEL,
            value=100_000.0,
            qualifies=True,
            preference=Preference.FTA,
        )
        the_book = book((declaration,), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        note = [ln for ln in lines if "additional measure" in ln][0]
        assert "on top of the rate" in note

    def test_the_rules_value_is_shown_when_it_differs(self):
        declaration = make(
            line=LAPTOPS,
            value=200_000.0,
            correct_value=260_000.0,
        )
        the_book = book((declaration,), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        rules = [ln for ln in lines if ln.strip().startswith("the rules say")][0]
        assert "260,000.00" in rules

    def test_the_rules_value_is_not_shown_when_it_is_the_same(self):
        the_book = book((make(value=100_000.0, correct_value=100_000.0),), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        assert not [ln for ln in lines if ln.strip().startswith("the rules say")]

    def test_the_verdict_and_the_reason_are_both_shown(self):
        the_book = book((make(value=100_000.0, duty_paid=22_000.0),), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        assert any("VERDICT" in ln for ln in lines)
        assert any("WHY" in ln for ln in lines)

    def test_a_preference_is_named_in_the_readers_terms(self):
        declaration = make(
            value=100_000.0,
            qualifies=False,
            preference=Preference.GSP,
        )
        the_book = book((declaration,), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        line = [ln for ln in lines if ln.strip().startswith("preference claimed")][0]
        assert "generalised scheme of preferences" in line

    def test_an_unknown_basis_is_named_rather_than_left_blank(self):
        declaration = make(value=96_000.0, basis=ValuationBasis.UNKNOWN)
        the_book = book((declaration,), POLICY)
        lines = render_declaration(the_book.verdicts[0])
        line = [ln for ln in lines if ln.strip().startswith("valued on")][0]
        assert "not stated" in line


class TestTheSummary:
    def test_the_headline_names_the_declarations_it_covers(self):
        # The defect: the headline said a figure was on declarations
        # worth claiming and the reader had to guess which ones.
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=12_400.0),
            ),
            POLICY,
        )
        text = summary(the_book)
        headline = [ln for ln in text.splitlines() if "worth claiming --" in ln][0]
        assert "CD-1" in headline
        assert "CD-3" not in headline

    def test_the_headline_figure_is_the_one_the_list_adds_up_to(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=12_400.0),
            ),
            POLICY,
        )
        text = summary(the_book)
        headline = [ln for ln in text.splitlines() if "worth claiming --" in ln][0]
        assert "10,000.00" in headline
        # The list under it holds 5,000.00 of recoverable.
        assert "5,000.00 would be claimed by" in text

    def test_the_whole_overpayment_is_accounted_for(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=12_400.0),
            ),
            POLICY,
        )
        text = summary(the_book)
        assert "10,400.00 more duty was paid" in text
        assert "the other 400.00 of the over-payment" in text

    def test_the_expected_back_money_is_a_share_of_the_claimed_money(self):
        the_book = book((make(value=100_000.0, duty_paid=22_000.0),), POLICY)
        text = summary(the_book)
        assert "5,000.00 of the 10,000.00 is expected back" in text

    def test_a_book_with_nothing_wrong_says_so(self):
        the_book = book((make(value=100_000.0, duty_paid=12_000.0),), POLICY)
        text = summary(the_book)
        assert "every declaration paid exactly what it owed" in text

    def test_the_underpayment_line_says_which_declarations_it_covers(self):
        # The defect: a value that is wrong was lumped in with "less
        # duty was paid", which is not what it is.
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=2_000.0),
                make(
                    "CD-2",
                    line=TEXTILES,
                    value=100_000.0,
                    correct_value=200_000.0,
                    duty_paid=12_000.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        under = [ln for ln in text.splitlines() if "less duty was paid" in ln][0]
        assert "simply underpaid" in under

    def test_the_misclassified_line_is_not_inside_the_overpayment_split(self):
        # The defect: the misclassified line was printed inside the
        # block that splits the over-payment up, but it describes
        # something else.
        the_book = book(
            (
                make(
                    "CD-1",
                    line=TEXTILES,
                    correct_line=PHONES_WRONG,
                    value=100_000.0,
                    duty_paid=12_000.0,
                ),
            ),
            POLICY,
        )
        lines = summary(the_book).splitlines()
        over_index = next(i for i, ln in enumerate(lines) if "more duty was paid" in ln)
        mis_index = next(
            i for i, ln in enumerate(lines) if "classified under the wrong line" in ln
        )
        assert mis_index > over_index
        # There is a blank line between the over-payment block and
        # the misclassified line, so the misclassified figure cannot
        # be read as part of the over-payment split.
        assert "" in lines[over_index + 1 : mis_index]
        # And the misclassified line does not start with "and", which
        # is what tied it to the block above it.
        assert not lines[mis_index].strip().startswith("and ")

    def test_the_misclassified_figure_is_the_duty_paid_on_the_wrong_line(self):
        the_book = book(
            (
                make(
                    "CD-1",
                    line=TEXTILES,
                    correct_line=PHONES_WRONG,
                    value=100_000.0,
                    duty_paid=12_000.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        assert "12,000.00 of duty was paid on goods that were classified" in text

    def test_the_preference_line_says_the_money_is_at_risk_not_recoverable(self):
        the_book = book(
            (
                make(
                    "CD-1",
                    value=100_000.0,
                    qualifies=False,
                    preference=Preference.GSP,
                    duty_paid=0.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        assert "12,000.00 is at risk" in text
        assert "not recoverable" in text


class TestTheLists:
    def test_worth_claiming_lists_the_declarations_to_claim_on(self):
        the_book = book((make("CD-1", value=100_000.0, duty_paid=22_000.0),), POLICY)
        text = summary(the_book)
        claiming = text.split("WORTH CLAIMING")[1].split("WORTH AMENDING")[0]
        assert "CD-1" in claiming
        assert "5,000.00" in claiming

    def test_an_invalid_preference_is_not_in_the_claiming_list(self):
        # The defect: the declaration was underpaid by 12,000 and
        # appeared in the list of things to claim money back on.
        the_book = book(
            (
                make(
                    "CD-2",
                    value=100_000.0,
                    qualifies=False,
                    preference=Preference.GSP,
                    duty_paid=0.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        claiming = text.split("WORTH CLAIMING")[1].split("WORTH AMENDING")[0]
        assert "CD-2" not in claiming

    def test_an_invalid_preference_is_in_the_amending_list(self):
        the_book = book(
            (
                make(
                    "CD-2",
                    value=100_000.0,
                    qualifies=False,
                    preference=Preference.GSP,
                    duty_paid=0.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        amending = text.split("WORTH AMENDING")[1].split("WHAT THE VERDICTS MEAN")[0]
        assert "CD-2" in amending

    def test_the_amending_list_shows_what_is_at_stake(self):
        # The defect: the list showed the duty *difference*, which is
        # 0.00 on a 0% line and so says nothing about the exposure.
        #
        # The fixture has to be one where the exposure and the
        # difference are genuinely different numbers, or the test
        # cannot tell the two apart. Here the value was understated
        # by 50,000 on a 12% line: the duty was 6,000 short, but
        # what the authority would assess is 18,000.
        the_book = book(
            (
                make(
                    "CD-1",
                    line=TEXTILES,
                    value=100_000.0,
                    correct_value=150_000.0,
                    duty_paid=12_000.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        amending = text.split("WORTH AMENDING")[1].split("WHAT THE VERDICTS MEAN")[0]
        assert "18,000.00 at stake" in amending
        assert "6,000.00" not in amending

    def test_the_amending_list_total_is_the_sum_of_the_entries(self):
        the_book = book(
            (
                make(
                    "CD-1",
                    line=TEXTILES,
                    correct_line=PHONES_WRONG,
                    value=100_000.0,
                    duty_paid=12_000.0,
                ),
                make(
                    "CD-2",
                    value=100_000.0,
                    qualifies=False,
                    preference=Preference.GSP,
                    duty_paid=0.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        amending = text.split("WORTH AMENDING")[1].split("WHAT THE VERDICTS MEAN")[0]
        assert "24,000.00 of duty is at stake on them" in amending

    def test_a_declaration_with_nothing_at_stake_says_so_plainly(self):
        # A 0.00 at stake reads as "nothing to do" when the
        # declaration is still wrong.
        the_book = book(
            (
                make(
                    "CD-1",
                    line=LAPTOPS,
                    value=200_000.0,
                    correct_value=260_000.0,
                    duty_paid=0.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        amending = text.split("WORTH AMENDING")[1].split("WHAT THE VERDICTS MEAN")[0]
        assert "no duty at stake" in amending
        assert "still wrong" in amending

    def test_a_restricted_declaration_says_it_needs_a_licence(self):
        the_book = book((make("CD-1", line=RESTRICTED, value=45_000.0),), POLICY)
        text = summary(the_book)
        amending = text.split("WORTH AMENDING")[1].split("WHAT THE VERDICTS MEAN")[0]
        assert "licence" in amending

    def test_the_legend_explains_every_verdict(self):
        the_book = book((make(value=100_000.0),), POLICY)
        text = summary(the_book)
        legend = text.split("WHAT THE VERDICTS MEAN")[1]
        for name in (
            "accept",
            "overpaid",
            "underpaid",
            "misclassified",
            "preference_wrong",
            "value_wrong",
            "review",
        ):
            assert name in legend


class TestTheWholeReport:
    def test_the_report_holds_the_summary_and_the_declarations(self):
        the_book = book((make("CD-1", value=100_000.0),), POLICY)
        text = render_report(the_book)
        assert "THE DECLARATIONS" in text
        assert "THE DECLARATION  CD-1" in text

    def test_every_declaration_is_in_the_report(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0),
                make("CD-2", value=100_000.0, duty_paid=22_000.0),
            ),
            POLICY,
        )
        text = render_report(the_book)
        assert "THE DECLARATION  CD-1" in text
        assert "THE DECLARATION  CD-2" in text

    def test_the_summary_figures_reconcile_with_the_lists(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make(
                    "CD-2",
                    line=TEXTILES,
                    correct_line=PHONES_WRONG,
                    value=100_000.0,
                    duty_paid=12_000.0,
                ),
            ),
            POLICY,
        )
        text = summary(the_book)
        # The gross over-payment is the claim plus what is left over.
        assert "22,000.00 more duty was paid" in text
        assert "10,000.00 of the over-payment is on" in text
        assert "the other 12,000.00 of the over-payment" in text

    def test_no_verdict_in_the_legend_is_unreachable(self):
        # Every verdict in the legend has to be one the tool can
        # actually produce.
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=12_000.0),
                make("CD-2", value=100_000.0, duty_paid=12_400.0),
                make("CD-2b", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=2_000.0),
                make("CD-4", value=100_000.0, duty_paid=11_700.0),
                make(
                    "CD-5",
                    line=TEXTILES,
                    correct_line=PHONES_WRONG,
                    value=100_000.0,
                    duty_paid=12_000.0,
                ),
                make(
                    "CD-6",
                    value=100_000.0,
                    qualifies=False,
                    preference=Preference.GSP,
                    duty_paid=0.0,
                ),
                make(
                    "CD-7",
                    line=LAPTOPS,
                    value=200_000.0,
                    correct_value=260_000.0,
                    duty_paid=0.0,
                ),
                make("CD-8", value=96_000.0, basis=ValuationBasis.UNKNOWN),
            ),
            POLICY,
        )
        produced = {v.verdict.value for v in the_book.verdicts}
        legend = summary(the_book).split("WHAT THE VERDICTS MEAN")[1]
        for name in (
            "accept",
            "overpaid",
            "overpaid_small",
            "underpaid",
            "underpaid_small",
            "misclassified",
            "preference_wrong",
            "value_wrong",
            "review",
        ):
            assert name in produced, f"{name} is in the legend but cannot happen"
            assert name in legend
