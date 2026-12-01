"""Tests for the judgement: whether a declaration is right, and what
the difference is worth.

The rules these pin down are the ones that are easy to get wrong:

- the rate that applies depends on the line, on the preference, and
  on whether the goods qualify for it;
- an additional measure is not reduced by a preference;
- a preference claimed and not qualified for is a **liability**, not
  a claim;
- a declaration that adds up is not the same as one that is right;
- and the exposure of a declaration is not the same thing as the
  money that can be claimed back.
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
    Verdict,
    analyse,
    book,
)

# --------------------------------------------------------------- lines

PHONES = TariffLine(
    code="8517.62",
    description="telephones for cellular networks",
    rate=0.00,
    preferential_rate=0.00,
)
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
WINE = TariffLine(
    code="2204.21",
    description="wine in containers of two litres or less",
    rate=0.05,
    preferential_rate=0.00,
)
MACHINERY = TariffLine(
    code="8479.89",
    description="machinery with individual functions",
    rate=0.025,
    preferential_rate=0.00,
)

POLICY = Policy(material_amount=500.0, recovery_rate=0.50, value_tolerance=0.05)


# --------------------------------------------------------------- helpers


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
    """A declaration, with the defaults a test usually wants."""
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


class TestTheRateThatApplies:
    def test_the_ordinary_rate_applies_when_no_preference_is_claimed(self):
        verdict = analyse(make(value=100_000.0), POLICY)
        assert verdict.duty_owed == pytest.approx(12_000.0)

    def test_the_preferential_rate_applies_when_the_goods_qualify(self):
        declaration = make(
            value=100_000.0,
            qualifies=True,
            preference=Preference.FTA,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.duty_owed == pytest.approx(0.0)

    def test_the_ordinary_rate_applies_when_the_goods_do_not_qualify(self):
        declaration = make(
            value=100_000.0,
            qualifies=False,
            preference=Preference.FTA,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.duty_owed == pytest.approx(12_000.0)

    def test_a_preference_the_goods_do_not_qualify_for_is_invalid(self):
        declaration = make(
            value=100_000.0,
            qualifies=False,
            preference=Preference.GSP,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.preference_invalid is True
        assert verdict.verdict is Verdict.PREFERENCE_WRONG

    def test_a_preference_the_goods_qualify_for_is_valid(self):
        declaration = make(
            value=100_000.0,
            qualifies=True,
            preference=Preference.FTA,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.preference_invalid is False

    def test_a_preference_on_a_line_that_has_none_is_invalid(self):
        # PHONES_WRONG has no preferential rate at all, so claiming
        # one is claiming something that does not exist.
        declaration = make(
            line=PHONES_WRONG,
            value=100_000.0,
            qualifies=True,
            preference=Preference.FTA,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.preference_invalid is True

    def test_an_unknown_preference_is_not_yet_wrong(self):
        declaration = make(
            value=100_000.0,
            qualifies=False,
            preference=Preference.UNKNOWN,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.preference_invalid is False

    def test_an_additional_measure_is_charged_on_top_of_the_rate(self):
        declaration = make(
            line=STEEL,
            value=100_000.0,
            qualifies=False,
        )
        verdict = analyse(declaration, POLICY)
        # 6% ordinary + 25% additional measure.
        assert verdict.duty_owed == pytest.approx(31_000.0)

    def test_an_additional_measure_is_not_reduced_by_a_preference(self):
        declaration = make(
            line=STEEL,
            value=100_000.0,
            qualifies=True,
            preference=Preference.FTA,
        )
        verdict = analyse(declaration, POLICY)
        # 0% preferential + 25% additional measure.
        assert verdict.duty_owed == pytest.approx(25_000.0)


class TestTheVerdict:
    def test_a_correct_declaration_is_accepted(self):
        declaration = make(value=100_000.0, duty_paid=12_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.ACCEPT
        assert verdict.difference == pytest.approx(0.0)

    def test_an_overpayment_worth_claiming_is_overpaid(self):
        declaration = make(value=100_000.0, duty_paid=22_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.OVERPAID

    def test_a_small_overpayment_is_reported_but_not_worth_claiming(self):
        declaration = make(value=100_000.0, duty_paid=12_400.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.OVERPAID_SMALL

    def test_an_underpayment_worth_amending_is_underpaid(self):
        declaration = make(value=100_000.0, duty_paid=2_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.UNDERPAID

    def test_a_small_underpayment_is_not_worth_amending(self):
        declaration = make(value=100_000.0, duty_paid=11_700.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.UNDERPAID_SMALL

    def test_a_goods_in_the_wrong_line_is_misclassified(self):
        declaration = make(
            line=TEXTILES,
            correct_line=PHONES_WRONG,
            value=100_000.0,
            duty_paid=12_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.MISCLASSIFIED

    def test_a_misclassification_comes_before_the_money(self):
        # The goods are in the wrong line *and* the duty was overpaid.
        # The classification is the finding that comes first.
        declaration = make(
            line=TEXTILES,
            correct_line=PHONES_WRONG,
            value=100_000.0,
            duty_paid=20_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.MISCLASSIFIED

    def test_a_restricted_line_is_misclassified(self):
        declaration = make(line=RESTRICTED, value=45_000.0, duty_paid=0.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.MISCLASSIFIED
        assert verdict.restricted is True

    def test_an_unknown_valuation_basis_is_a_review(self):
        declaration = make(value=96_000.0, duty_paid=4_800.0, basis=ValuationBasis.UNKNOWN)
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.REVIEW

    def test_a_value_outside_the_tolerance_is_wrong(self):
        declaration = make(
            line=LAPTOPS,
            value=200_000.0,
            correct_value=260_000.0,
            duty_paid=0.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.VALUE_WRONG

    def test_a_value_inside_the_tolerance_is_not_wrong(self):
        # 5% of 200,000 is 10,000. A gap of 8,000 is inside it.
        declaration = make(
            line=LAPTOPS,
            value=200_000.0,
            correct_value=208_000.0,
            duty_paid=0.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.ACCEPT


class TestTheMoney:
    def test_the_recoverable_is_a_share_of_the_overpayment(self):
        declaration = make(value=100_000.0, duty_paid=22_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.difference == pytest.approx(10_000.0)
        assert verdict.recoverable == pytest.approx(5_000.0)

    def test_there_is_nothing_to_recover_from_an_underpayment(self):
        declaration = make(value=100_000.0, duty_paid=2_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.recoverable == pytest.approx(0.0)

    def test_an_invalid_preference_produces_no_recoverable(self):
        # This is the defect: a preference that is not qualified for
        # is a liability, so there is nothing to get back on it.
        declaration = make(
            value=100_000.0,
            qualifies=False,
            preference=Preference.GSP,
            duty_paid=0.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.recoverable == pytest.approx(0.0)


class TestTheExposure:
    def test_an_overpaid_declaration_has_no_exposure(self):
        declaration = make(value=100_000.0, duty_paid=22_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.exposure == pytest.approx(0.0)

    def test_an_underpaid_declaration_is_exposed_by_the_difference(self):
        declaration = make(value=100_000.0, duty_paid=2_000.0)
        verdict = analyse(declaration, POLICY)
        assert verdict.exposure == pytest.approx(10_000.0)

    def test_an_invalid_preference_is_exposed_by_the_duty_it_owes(self):
        # 12% of 100,000 is 12,000, and the declaration paid nothing.
        declaration = make(
            value=100_000.0,
            qualifies=False,
            preference=Preference.GSP,
            duty_paid=0.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.exposure == pytest.approx(12_000.0)

    def test_a_wrong_line_is_exposed_by_what_was_paid_on_it(self):
        # The goods belong under a 0% line, so the duty owed is 0.
        # But 12,000 was paid on the wrong line, and that money is at
        # risk of being asked for again.
        declaration = make(
            line=TEXTILES,
            correct_line=PHONES_WRONG,
            value=100_000.0,
            duty_paid=12_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.exposure == pytest.approx(12_000.0)

    def test_a_wrong_value_on_a_duty_line_is_exposed_by_the_duty_owed(self):
        declaration = make(
            line=TEXTILES,
            value=100_000.0,
            correct_value=200_000.0,
            duty_paid=12_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.exposure == pytest.approx(24_000.0)

    def test_a_wrong_value_is_not_lumped_in_with_an_underpayment(self):
        # The duty was wrong because the value was wrong. That is not
        # the same as having underpaid.
        declaration = make(
            line=TEXTILES,
            value=100_000.0,
            correct_value=200_000.0,
            duty_paid=12_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert verdict.verdict is Verdict.VALUE_WRONG
        assert verdict.difference == pytest.approx(-12_000.0)


class TestTheBook:
    def test_worth_claiming_holds_only_the_declarations_to_claim_on(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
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
        assert [v.declaration.reference for v in the_book.worth_claiming] == ["CD-1"]

    def test_an_invalid_preference_is_worth_amending_not_claiming(self):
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
        assert [v.declaration.reference for v in the_book.worth_amending] == ["CD-2"]
        assert the_book.worth_claiming == ()

    def test_the_claimed_total_covers_exactly_the_worth_claiming(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=12_400.0),
            ),
            POLICY,
        )
        assert the_book.total_claimed == pytest.approx(10_000.0)
        assert the_book.total_recoverable == pytest.approx(5_000.0)

    def test_the_overpaid_elsewhere_is_what_the_claimed_leaves_out(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=12_400.0),
            ),
            POLICY,
        )
        assert the_book.total_overpaid == pytest.approx(10_400.0)
        assert the_book.overpaid_elsewhere == pytest.approx(400.0)
        assert the_book.total_claimed + the_book.overpaid_elsewhere == pytest.approx(
            the_book.total_overpaid
        )

    def test_the_claimed_references_name_the_declarations_covered(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-3", value=100_000.0, duty_paid=12_400.0),
            ),
            POLICY,
        )
        assert the_book.claimed_references == ("CD-1",)

    def test_the_total_exposure_is_the_sum_over_the_worth_amending(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=2_000.0),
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
        assert the_book.total_exposure == pytest.approx(22_000.0)
        assert the_book.total_exposure == pytest.approx(
            sum(v.exposure for v in the_book.worth_amending)
        )

    def test_the_preference_at_risk_is_the_money_that_can_be_asked_for(self):
        # The declaration paid nothing, so the money it paid says
        # nothing about the risk. The risk is the duty it owes.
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
        assert the_book.total_preference_at_risk == pytest.approx(12_000.0)

    def test_the_misclassified_total_is_what_was_paid_on_the_wrong_line(self):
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
        assert the_book.total_misclassified == pytest.approx(12_000.0)

    def test_the_billed_and_owed_totals_cover_every_declaration(self):
        the_book = book(
            (
                make("CD-1", value=100_000.0, duty_paid=22_000.0),
                make("CD-2", value=100_000.0, duty_paid=2_000.0),
            ),
            POLICY,
        )
        assert the_book.total_billed == pytest.approx(24_000.0)
        assert the_book.total_owed == pytest.approx(24_000.0)


class TestTheReason:
    def test_the_reason_for_a_misclassification_names_the_money_paid(self):
        declaration = make(
            line=TEXTILES,
            correct_line=PHONES_WRONG,
            value=100_000.0,
            duty_paid=12_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert "12,000.00" in verdict.reason_text

    def test_the_reason_for_a_wrong_value_does_not_say_the_duty_is_short(self):
        # The duty is 0.00 short, which says nothing. The reason has
        # to say the value is wrong.
        declaration = make(
            line=LAPTOPS,
            value=200_000.0,
            correct_value=260_000.0,
            duty_paid=0.0,
        )
        verdict = analyse(declaration, POLICY)
        assert "0.00 short" not in verdict.reason_text
        assert "260,000.00" in verdict.reason_text

    def test_the_reason_for_a_wrong_value_says_the_duty_was_charged_on_the_wrong_number(self):
        declaration = make(
            line=TEXTILES,
            value=100_000.0,
            correct_value=200_000.0,
            duty_paid=12_000.0,
        )
        verdict = analyse(declaration, POLICY)
        assert "wrong number" in verdict.reason_text

    def test_the_reason_for_a_restricted_line_says_a_licence_is_needed(self):
        declaration = make(line=RESTRICTED, value=45_000.0, duty_paid=0.0)
        verdict = analyse(declaration, POLICY)
        assert "licence" in verdict.reason_text

    def test_the_reason_for_a_correct_declaration_gives_the_rate(self):
        declaration = make(value=100_000.0, duty_paid=12_000.0)
        verdict = analyse(declaration, POLICY)
        assert "12%" in verdict.reason_text
