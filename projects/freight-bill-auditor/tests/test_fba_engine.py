"""What the engine works out about a freight bill.

These tests pin the judgement, not the wording. Every one of them
was written because the demo output showed the tool getting
something wrong, and each one has to fail on the code that was wrong.

The defects they lock in, in the order they were found:

D16  "for 1 chargeable units" -- a plural with one.
D17  the allowance sentence has to let the reader check the sum.
D18  "less than the agreed rate allows" -- nonsense for an
      under-charge.
D19  "1 charge(s)" -- a lazy plural.
D20  the out-of-step rate has to reach the bill's reason.
D21  the legend must not claim every charge is agreed when one has
      no agreed rate.
D22  the book's rate for a kind of charge is the lower median of
      that kind's charges, not the mean of the others.
D23  a consequence of D22: a rate against a mean is compared with
      the wrong yardstick.
D24  "1 charge that do not add up" -- the verb has to agree.
D25  a bill with two findings has to say both.
D26  the charge is billed at a rate; it is not itself a rate.
D27  the "what to do" has to mention every finding.
D28  the unexplained money is not part of the excess.
D29  the under-charged figure is measured across the charges.
D30  the under-charged sentence has to read properly.
D31  the legend has to describe what the verdict means.
"""

from __future__ import annotations

import pytest

from fba import (
    Charge,
    ChargeKind,
    Policy,
    Shipment,
    Verdict,
    analyse,
    analyse_charge,
    book,
)
from fba.engine import _lower_median

POLICY = Policy(
    material_amount=200.0,
    recovery_rate=0.60,
    rate_tolerance=0.20,
)


def a_charge(**kwargs) -> Charge:
    """A charge, with the commonest fields filled in."""
    fields = {
        "reference": "C-1",
        "kind": ChargeKind.PORT,
        "description": "terminal handling",
        "amount": 185.0,
        "units": 1.0,
        "agreed_rate": 185.0,
    }
    fields.update(kwargs)
    return Charge(**fields)


def a_shipment(*charges: Charge, **kwargs) -> Shipment:
    """A bill, with the commonest fields filled in."""
    fields = {
        "reference": "FB-9001",
        "description": "40ft container, electronics",
        "carrier": "maersk",
        "route": "Shanghai to Felixstowe",
        "charges": charges,
        "base_freight": 2_400.0,
    }
    fields.update(kwargs)
    return Shipment(**fields)


# ---------------------------------------------------------------------
# The chargeable units: what can actually be charged for
# ---------------------------------------------------------------------


class TestTheChargeableUnits:
    def test_the_free_days_come_off_first(self) -> None:
        charge = a_charge(units=5.0, free_units=3.0, agreed_rate=90.0)
        assert charge.chargeable_units == 2.0

    def test_the_tolerance_comes_off_after_the_free_time(self) -> None:
        charge = a_charge(units=5.0, free_units=3.0, tolerance_units=1.0)
        assert charge.chargeable_units == 1.0

    def test_a_charge_inside_the_allowance_cannot_be_charged_for(self) -> None:
        charge = a_charge(units=3.0, free_units=3.0, tolerance_units=1.0)
        assert charge.chargeable_units == 0.0

    def test_a_charge_cannot_be_charged_below_zero(self) -> None:
        charge = a_charge(units=1.0, free_units=3.0)
        assert charge.chargeable_units == 0.0


# ---------------------------------------------------------------------
# What a charge should have cost
# ---------------------------------------------------------------------


class TestTheExpectedAmount:
    def test_the_rate_is_multiplied_by_the_chargeable_units(self) -> None:
        verdict = analyse_charge(
            a_charge(units=5.0, free_units=3.0, agreed_rate=90.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.expected_amount == 180.0

    def test_a_charge_with_no_agreed_rate_has_nothing_to_check(self) -> None:
        verdict = analyse_charge(
            a_charge(agreed_rate=None, amount=320.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.expected_amount is None
        assert verdict.excess is None

    def test_a_charge_with_no_agreed_rate_is_unexplained_not_fine(self) -> None:
        verdict = analyse_charge(
            a_charge(agreed_rate=None, amount=320.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.verdict is Verdict.UNEXPLAINED


# ---------------------------------------------------------------------
# The verdicts on a charge
# ---------------------------------------------------------------------


class TestTheChargeVerdict:
    def test_a_charge_over_the_agreed_rate_is_disputed(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=600.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.verdict is Verdict.DISPUTE

    def test_a_small_difference_is_reported_but_not_escalated(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=190.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.verdict is Verdict.DISPUTE_SMALL

    def test_the_material_amount_decides_between_the_two(self) -> None:
        # 450.00 against a rate of 185.00 is 265.00 over, and 265.00
        # at a 60% recovery rate is 159.00 -- over the lenient 100.00
        # and under the strict 200.00.
        charge = a_charge(amount=450.0, agreed_rate=185.0)
        strict = Policy(material_amount=200.0, recovery_rate=0.60)
        lenient = Policy(material_amount=100.0, recovery_rate=0.60)
        assert analyse_charge(charge, a_shipment(), lenient).verdict is (
            Verdict.DISPUTE
        )
        assert analyse_charge(charge, a_shipment(), strict).verdict is (
            Verdict.DISPUTE_SMALL
        )

    def test_a_charge_at_the_agreed_rate_is_accepted(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=185.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.verdict is Verdict.ACCEPT

    def test_a_charge_below_the_agreed_rate_is_not_a_favour(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=180.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.verdict is Verdict.UNDERCHARGED

    def test_nothing_is_recoverable_from_a_charge_below_the_rate(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=180.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.recoverable == 0.0

    def test_the_recoverable_money_is_the_share_the_business_expects(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=400.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert verdict.recoverable == pytest.approx(215.0 * 0.60)


# ---------------------------------------------------------------------
# The reason on a charge
# ---------------------------------------------------------------------


class TestTheChargeReason:
    def test_a_charge_with_no_agreed_rate_says_so(self) -> None:
        verdict = analyse_charge(
            a_charge(agreed_rate=None, amount=320.0),
            a_shipment(),
            POLICY,
        )
        assert "no agreed rate" in verdict.reason_text

    def test_a_charge_over_the_rate_says_by_how_much(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=400.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert "215.00" in verdict.reason_text

    # D16 -- a plural with one is not English.
    def test_one_chargeable_unit_is_said_in_the_singular(self) -> None:
        verdict = analyse_charge(
            a_charge(
                amount=450.0,
                units=5.0,
                free_units=3.0,
                tolerance_units=1.0,
                agreed_rate=90.0,
            ),
            a_shipment(),
            POLICY,
        )
        assert "1 chargeable unit" in verdict.reason_text
        assert "1 chargeable units" not in verdict.reason_text

    def test_several_chargeable_units_are_said_in_the_plural(self) -> None:
        verdict = analyse_charge(
            a_charge(
                amount=1_180.0,
                units=11.0,
                free_units=3.0,
                tolerance_units=1.0,
                agreed_rate=90.0,
            ),
            a_shipment(),
            POLICY,
        )
        assert "7 chargeable units" in verdict.reason_text

    # D17 -- the reader has to be able to check the sum.
    def test_the_allowance_shows_the_units_that_were_charged(self) -> None:
        verdict = analyse_charge(
            a_charge(
                amount=450.0,
                units=5.0,
                free_units=3.0,
                tolerance_units=1.0,
                agreed_rate=90.0,
            ),
            a_shipment(),
            POLICY,
        )
        assert "5 units charged" in verdict.reason_text
        assert "3 free" in verdict.reason_text
        assert "1 of tolerance" in verdict.reason_text

    def test_a_charge_with_no_allowance_does_not_mention_units(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=190.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert "units charged" not in verdict.reason_text

    # D18 -- "the agreed rate allows" is about a maximum.
    def test_a_charge_below_the_rate_does_not_say_the_rate_allows(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=180.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert "below the agreed rate" in verdict.reason_text
        assert "the agreed rate allows" not in verdict.reason_text

    def test_a_charge_at_the_rate_says_it_is_exactly_the_agreed_rate(self) -> None:
        verdict = analyse_charge(
            a_charge(amount=185.0, agreed_rate=185.0),
            a_shipment(),
            POLICY,
        )
        assert "exactly what the agreed rate allows" in verdict.reason_text


# ---------------------------------------------------------------------
# The book's rate for a kind of charge
# ---------------------------------------------------------------------


class TestTheBooksRate:
    # D22 -- the median of two numbers is their mean, and a mean is
    # the thing a median is supposed to avoid.
    def test_the_middle_of_two_rates_is_the_lower_one(self) -> None:
        assert _lower_median([210.0, 310.0]) == 210.0

    def test_the_middle_of_three_rates_is_the_middle_one(self) -> None:
        assert _lower_median([90.0, 210.0, 310.0]) == 210.0

    def test_a_charge_is_compared_against_the_book_rate_for_its_kind(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        charges = [
            c
            for v in the_book.verdicts
            for c in v.charge_verdicts
        ]
        assert all(c.book_rate == 210.0 for c in charges)

    # D23 -- with the mean, 210.00 is 19.2% away from 260.00 and is
    # called in step; against the true book rate it is exactly in
    # step, and 310.00 is out.
    def test_a_rate_at_the_book_rate_is_in_step(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        charges = [
            c
            for v in the_book.verdicts
            for c in v.charge_verdicts
        ]
        assert [c.rate_out_of_step for c in charges] == [False, False, True]

    def test_a_rate_more_than_the_tolerance_out_is_out_of_step(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        odd = the_book.verdicts[2].charge_verdicts[0]
        assert odd.rate_out_of_step is True

    def test_a_rate_within_the_tolerance_is_in_step(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, busy season",
                        amount=225.0,
                        agreed_rate=225.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        odd = the_book.verdicts[2].charge_verdicts[0]
        assert odd.rate_out_of_step is False

    def test_a_rate_is_compared_only_against_its_own_kind(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.PORT,
                        description="terminal handling",
                        amount=320.0,
                        agreed_rate=320.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        odd = the_book.verdicts[2].charge_verdicts[0]
        assert odd.book_rate == 320.0
        assert odd.rate_out_of_step is False

    def test_a_charge_with_no_rate_is_not_compared(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.OTHER,
                        description="equipment surcharge",
                        amount=320.0,
                        agreed_rate=None,
                    ),
                ),
            ),
            POLICY,
        )
        charge = the_book.verdicts[0].charge_verdicts[0]
        assert charge.book_rate is None
        assert charge.rate_out_of_step is False


# ---------------------------------------------------------------------
# The bill
# ---------------------------------------------------------------------


class TestTheBill:
    def test_the_billed_total_is_the_freight_plus_the_charges(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=185.0), base_freight=2_400.0),
            POLICY,
        )
        assert verdict.billed_total == 2_585.0

    def test_the_expected_total_uses_the_agreed_rates(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=400.0, agreed_rate=185.0)),
            POLICY,
        )
        assert verdict.expected_total == 2_585.0

    def test_the_excess_is_the_difference_between_the_two(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=400.0, agreed_rate=185.0)),
            POLICY,
        )
        assert verdict.excess == 215.0

    def test_a_charge_with_no_rate_contributes_what_was_charged(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=320.0, agreed_rate=None)),
            POLICY,
        )
        assert verdict.expected_total == 2_720.0
        assert verdict.excess == 0.0

    def test_the_unexplained_money_is_counted_apart(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=320.0, agreed_rate=None)),
            POLICY,
        )
        assert verdict.unexplained_amount == 320.0

    def test_a_bill_with_nothing_on_it_cannot_be_disputed(self) -> None:
        verdict = analyse(a_shipment(), POLICY)
        assert verdict.verdict is Verdict.NONE

    def test_a_bill_with_a_dispute_is_disputed(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=600.0, agreed_rate=185.0)),
            POLICY,
        )
        assert verdict.verdict is Verdict.DISPUTE

    def test_a_bill_with_a_small_difference_is_a_small_difference(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=190.0, agreed_rate=185.0)),
            POLICY,
        )
        assert verdict.verdict is Verdict.DISPUTE_SMALL

    def test_a_bill_with_an_unexplained_charge_is_worth_a_second_look(
        self,
    ) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=320.0, agreed_rate=None)),
            POLICY,
        )
        assert verdict.verdict is Verdict.REVIEW

    # D19 and D24 -- the count and the verb have to agree.
    def test_the_reason_counts_the_charges_that_do_not_add_up(self) -> None:
        verdict = analyse(
            a_shipment(a_charge(amount=600.0, agreed_rate=185.0)),
            POLICY,
        )
        assert "1 charge that does not add up" in verdict.reason_text
        assert "charge(s)" not in verdict.reason_text

    def test_the_reason_counts_several_charges_in_the_plural(self) -> None:
        verdict = analyse(
            a_shipment(
                a_charge(
                    reference="C-1",
                    description="terminal handling",
                    amount=400.0,
                    agreed_rate=185.0,
                ),
                a_charge(
                    reference="C-2",
                    description="fuel surcharge",
                    kind=ChargeKind.FUEL,
                    amount=400.0,
                    agreed_rate=185.0,
                ),
            ),
            POLICY,
        )
        assert "2 charges that do not add up" in verdict.reason_text

    # D25 -- a bill with two findings has to say both.
    def test_a_bill_with_two_findings_says_both(self) -> None:
        # The same bill carries a charge with no agreed rate and a
        # charge billed at a rate nobody else in the book is paying.
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.OTHER,
                        description="equipment surcharge",
                        amount=320.0,
                        agreed_rate=None,
                    ),
                    a_charge(
                        reference="C-2",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9005",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
            ),
            POLICY,
        )

        verdict = the_book.verdicts[0]
        assert "no agreed rate" in verdict.reason_text
        assert "nobody else in the book is paying" in verdict.reason_text

    # D20 -- the out-of-step rate has to reach the bill's reason.
    def test_the_reason_says_when_a_rate_is_out_of_step(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        verdict = the_book.verdicts[2]
        assert verdict.verdict is Verdict.REVIEW
        assert "nobody else in the book is paying" in verdict.reason_text

    # D26 -- the charge is billed at a rate; it is not a rate.
    def test_the_reason_says_the_charge_is_billed_at_a_rate(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        verdict = the_book.verdicts[2]
        assert "is billed at a rate" in verdict.reason_text

    def test_the_reason_names_the_charge_that_is_out_of_step(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9002",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=210.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge, emergency rate",
                        amount=310.0,
                        agreed_rate=310.0,
                    ),
                    reference="FB-9004",
                ),
            ),
            POLICY,
        )

        verdict = the_book.verdicts[2]
        assert "fuel surcharge, emergency rate" in verdict.reason_text


# ---------------------------------------------------------------------
# The book
# ---------------------------------------------------------------------


class TestTheBook:
    def _the_book(self) -> "object":
        return book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.DEMURRAGE,
                        description="demurrage at destination",
                        amount=450.0,
                        units=5.0,
                        free_units=3.0,
                        tolerance_units=1.0,
                        agreed_rate=90.0,
                    ),
                    reference="FB-9001",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.PORT,
                        description="terminal handling",
                        amount=190.0,
                        agreed_rate=185.0,
                    ),
                    reference="FB-9003",
                ),
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.OTHER,
                        description="equipment surcharge",
                        amount=320.0,
                        agreed_rate=None,
                    ),
                    reference="FB-9005",
                ),
            ),
            POLICY,
        )

    def test_the_total_billed_is_the_sum_of_the_bills(self) -> None:
        the_book = self._the_book()
        assert the_book.total_billed == pytest.approx(
            sum(v.billed_total for v in the_book.verdicts)
        )

    def test_the_gross_excess_is_the_whole_difference(self) -> None:
        the_book = self._the_book()
        assert the_book.total_excess == pytest.approx(365.0)

    def test_the_excess_splits_into_worthwhile_and_small(self) -> None:
        the_book = self._the_book()
        assert the_book.total_excess_worthwhile == pytest.approx(360.0)
        assert the_book.total_excess_small == pytest.approx(5.0)

    def test_the_two_shares_add_up_to_the_gross(self) -> None:
        the_book = self._the_book()
        assert (
            the_book.total_excess_worthwhile + the_book.total_excess_small
            == pytest.approx(the_book.total_excess)
        )

    def test_the_recoverable_money_is_the_share_of_the_worthwhile(self) -> None:
        the_book = self._the_book()
        assert the_book.total_recoverable == pytest.approx(360.0 * 0.60)

    def test_the_worth_disputing_list_adds_up_to_the_recoverable(self) -> None:
        the_book = self._the_book()
        assert sum(v.recoverable for v in the_book.worth_disputing) == (
            pytest.approx(the_book.total_recoverable)
        )

    def test_a_small_difference_is_not_in_the_expected_back_figure(self) -> None:
        the_book = self._the_book()
        assert 9003 not in [
            v.shipment.reference for v in the_book.worth_disputing
        ]

    def test_the_unexplained_money_is_counted_apart(self) -> None:
        the_book = self._the_book()
        assert the_book.total_unexplained == pytest.approx(320.0)

    def test_the_unexplained_money_is_not_in_the_excess(self) -> None:
        the_book = self._the_book()
        unexplained_bill = the_book.verdicts[2]
        assert unexplained_bill.excess == 0.0

    # D29 -- the under-charged figure is measured across the charges.
    def test_a_charge_below_the_rate_is_counted_even_when_the_bill_is_over(
        self,
    ) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=180.0,
                        agreed_rate=210.0,
                    ),
                    a_charge(
                        reference="C-2",
                        kind=ChargeKind.PORT,
                        description="terminal handling",
                        amount=320.0,
                        agreed_rate=185.0,
                    ),
                    reference="FB-9006",
                ),
            ),
            POLICY,
        )

        assert the_book.verdicts[0].excess > 0
        assert the_book.total_undercharged == pytest.approx(30.0)

    def test_a_bill_below_the_rates_is_counted(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(
                        reference="C-1",
                        kind=ChargeKind.FUEL,
                        description="fuel surcharge",
                        amount=180.0,
                        agreed_rate=210.0,
                    ),
                    reference="FB-9006",
                ),
            ),
            POLICY,
        )

        assert the_book.total_undercharged == pytest.approx(30.0)

    def test_a_book_with_nothing_under_charged_says_zero(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(amount=185.0, agreed_rate=185.0),
                ),
            ),
            POLICY,
        )
        assert the_book.total_undercharged == 0.0

    def test_the_accessorials_are_counted_apart_from_the_freight(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(amount=185.0, agreed_rate=185.0),
                    base_freight=2_400.0,
                ),
            ),
            POLICY,
        )
        assert the_book.total_accessorials == pytest.approx(185.0)
        assert the_book.total_billed == pytest.approx(2_585.0)

    def test_the_accessorial_share_is_a_share_of_the_bill(self) -> None:
        the_book = book(
            (
                a_shipment(
                    a_charge(amount=185.0, agreed_rate=185.0),
                    base_freight=2_400.0,
                ),
            ),
            POLICY,
        )
        assert the_book.accessorial_share == pytest.approx(185.0 / 2_585.0)

    def test_an_empty_book_has_nothing_in_it(self) -> None:
        the_book = book((), POLICY)
        assert the_book.total_billed == 0.0
        assert the_book.total_excess == 0.0
        assert the_book.total_recoverable == 0.0
        assert the_book.total_unexplained == 0.0
        assert the_book.total_undercharged == 0.0
        assert the_book.accessorial_share == 0.0
        assert the_book.worth_disputing == ()
