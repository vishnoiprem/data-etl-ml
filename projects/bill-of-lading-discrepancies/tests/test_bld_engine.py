"""What the rules come to.

Each test names one rule and pins what the rule says. A test that
would pass on the broken code is not guarding anything, so every rule
that the tool applies is also broken on purpose by the regression
checker and has to make one of these tests fail.
"""

from __future__ import annotations

from datetime import date

import pytest

from bld import (
    Discrepancy,
    DocumentKind,
    Effect,
    FieldKind,
    Policy,
    Resolution,
    Rules,
    Severity,
    Shipment,
    Value,
    assess,
    assess_discrepancy,
    blocking_payment,
    differences_that_are_not_discrepancies,
    find_discrepancies,
    holding_discrepancies,
    real_discrepancies,
    total_at_stake,
    total_to_amend,
    worst_severity,
)


def make_rules(**over) -> Rules:
    """The rules the checking bank applies."""
    base = dict(
        quantity_tolerance_pct=5.0,
        weight_tolerance_pct=5.0,
        later_date_is_discrepancy=True,
        description_must_correspond=True,
        incoterm_must_be_named=True,
        examination_days=5,
        cure_days=7,
        critical_value=100_000.0,
        high_value=50_000.0,
        medium_value=10_000.0,
        amendment_cost=250.0,
    )
    base.update(over)
    return Rules(**base)


def make_policy(
    has_sailed: bool = False,
    cargo_value: float = 185_000.0,
    **over,
) -> Policy:
    """The business the bank is dealing with."""
    return Policy(
        as_at=date(2026, 4, 15),
        rules=make_rules(**over),
        shipment_has_sailed=has_sailed,
        cargo_value=cargo_value,
    )


def value(kind: DocumentKind, field: FieldKind, text: str) -> Value:
    """A fact on a document."""
    return Value(kind=kind, field=field, value=text)


def make_shipment(
    *,
    bill_quantity: str | None = None,
    invoice_quantity: str | None = None,
    packing_quantity: str | None = None,
    bill_weight: str | None = None,
    invoice_weight: str | None = None,
    packing_weight: str | None = None,
    bill_packages: str | None = None,
    invoice_packages: str | None = None,
    packing_packages: str | None = None,
    bill_description: str | None = None,
    invoice_description: str | None = None,
    packing_description: str | None = None,
    bill_date: str | None = None,
    invoice_date: str | None = None,
    bill_incoterm: str | None = None,
    invoice_incoterm: str | None = None,
    bill_parties: str | None = None,
    invoice_parties: str | None = None,
    bill_freight: str | None = None,
    invoice_freight: str | None = None,
    bill_loading: str | None = None,
    invoice_loading: str | None = None,
    bill_discharge: str | None = None,
    invoice_discharge: str | None = None,
    house: tuple[Value, ...] = (),
) -> Shipment:
    """A shipment with only the facts that are named."""
    master: list[Value] = []
    invoice_values: list[Value] = []
    packing_values: list[Value] = []

    def add(
        target: list[Value],
        kind: DocumentKind,
        field: FieldKind,
        text: str | None,
    ) -> None:
        if text is not None:
            target.append(value(kind, field, text))

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.QUANTITY, bill_quantity)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.QUANTITY,
        invoice_quantity)
    add(packing_values, DocumentKind.PACKING_LIST, FieldKind.QUANTITY,
        packing_quantity)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.WEIGHT, bill_weight)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.WEIGHT,
        invoice_weight)
    add(packing_values, DocumentKind.PACKING_LIST, FieldKind.WEIGHT,
        packing_weight)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.PACKAGES, bill_packages)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.PACKAGES,
        invoice_packages)
    add(packing_values, DocumentKind.PACKING_LIST, FieldKind.PACKAGES,
        packing_packages)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.DESCRIPTION,
        bill_description)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.DESCRIPTION,
        invoice_description)
    add(packing_values, DocumentKind.PACKING_LIST, FieldKind.DESCRIPTION,
        packing_description)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.DATE_OF_SHIPMENT,
        bill_date)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE,
        FieldKind.DATE_OF_SHIPMENT, invoice_date)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.INCOTERM, bill_incoterm)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.INCOTERM,
        invoice_incoterm)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.PARTIES, bill_parties)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.PARTIES,
        invoice_parties)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.FREIGHT_TERMS,
        bill_freight)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE, FieldKind.FREIGHT_TERMS,
        invoice_freight)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.PORT_OF_LOADING,
        bill_loading)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE,
        FieldKind.PORT_OF_LOADING, invoice_loading)

    add(master, DocumentKind.BILL_OF_LADING, FieldKind.PORT_OF_DISCHARGE,
        bill_discharge)
    add(invoice_values, DocumentKind.COMMERCIAL_INVOICE,
        FieldKind.PORT_OF_DISCHARGE, invoice_discharge)

    return Shipment(
        reference="TEST-1",
        master_bill=tuple(master),
        house_bill=house,
        invoice=tuple(invoice_values),
        packing_list=tuple(packing_values),
    )


def assess_one(shipment: Shipment, policy: Policy):
    """The assessments for a shipment."""
    return assess(shipment, policy)


def only(assessments):
    """The one assessment, or a failure."""
    assert len(assessments) == 1, f"expected one, got {len(assessments)}"
    return assessments[0]


# ---------------------------------------------------------------------
# The number parser.
# ---------------------------------------------------------------------


class TestTheNumberParser:
    """A bill of lading says "500 cartons", not "500"."""

    def test_a_number_with_a_unit_after_it_is_read(self):
        from bld.engine import _first_number

        assert _first_number("500 cartons") == 500.0

    def test_a_weight_with_a_unit_after_it_is_read(self):
        from bld.engine import _first_number

        assert _first_number("22400 kg") == 22400.0

    def test_a_number_with_thousands_separators_is_read(self):
        from bld.engine import _first_number

        assert _first_number("1,500 cartons") == 1500.0

    def test_a_european_thousands_separator_is_read(self):
        from bld.engine import _first_number

        assert _first_number("18.600 kg") == 18600.0

    def test_a_decimal_is_read_as_a_decimal(self):
        from bld.engine import _first_number

        assert _first_number("12.5 tonnes") == 12.5

    def test_a_number_in_words_is_read(self):
        from bld.engine import _first_number

        assert _first_number("twelve pallets") == 12.0

    def test_a_hundreds_and_tens_number_in_words_is_read(self):
        from bld.engine import _first_number

        assert _first_number("two hundred cartons") == 200.0

    def test_a_number_in_words_with_and_is_read(self):
        from bld.engine import _first_number

        assert _first_number("three hundred and twenty bales") == 320.0

    def test_a_statement_with_no_number_has_no_number(self):
        from bld.engine import _first_number

        assert _first_number("general cargo") is None


# ---------------------------------------------------------------------
# The tolerances.
# ---------------------------------------------------------------------


class TestTheQuantityTolerance:
    """A quantity inside the tolerance is not a discrepancy."""

    def test_a_quantity_inside_the_tolerance_is_not_a_discrepancy(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is False
        assert assessment.effect is Effect.NOT_A_DISCREPANCY

    def test_a_quantity_outside_the_tolerance_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_a_quantity_with_a_unit_is_still_tolerated(self):
        """The tolerance must work on the way documents really write."""
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is False

    def test_a_quantity_in_words_is_still_tolerated(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="five hundred and fifteen cartons",
            packing_quantity="five hundred and fifteen cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is False

    def test_the_tolerance_is_not_available_when_the_invoice_and_packing_differ(self):
        """The tolerance is conditional on the other two documents
        agreeing with each other."""
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="520 cartons",
        )
        assessments = assess_one(shipment, make_policy())
        assert all(a.is_discrepancy for a in assessments)

    def test_a_tolerance_of_none_means_no_tolerance(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(
            assess_one(shipment, make_policy(quantity_tolerance_pct=None))
        )
        assert assessment.is_discrepancy is True

    def test_a_narrower_tolerance_turns_a_tolerated_difference_into_one(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(
            assess_one(shipment, make_policy(quantity_tolerance_pct=1.0))
        )
        assert assessment.is_discrepancy is True


class TestTheWeightTolerance:
    """A weight inside the tolerance is not a discrepancy."""

    def test_a_weight_inside_the_tolerance_is_not_a_discrepancy(self):
        shipment = make_shipment(
            bill_weight="22400 kg",
            invoice_weight="22800 kg",
            packing_weight="22800 kg",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is False

    def test_a_weight_outside_the_tolerance_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_weight="22400 kg",
            invoice_weight="26000 kg",
            packing_weight="26000 kg",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_the_weight_tolerance_is_not_available_when_the_invoice_and_packing_differ(self):
        shipment = make_shipment(
            bill_weight="22400 kg",
            invoice_weight="22800 kg",
            packing_weight="23000 kg",
        )
        assessments = assess_one(shipment, make_policy())
        assert all(a.is_discrepancy for a in assessments)


class TestThePackages:
    """The number of packages is never tolerated."""

    def test_a_different_number_of_packages_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_the_number_of_packages_is_never_tolerated(self):
        """There is no setting that can turn the packages tolerance on.
        The terminal counts the packages, so the count cannot be
        approximate, and a rule that could be turned on would be a
        trap for a caller who set it."""
        from bld.model import Rules

        assert not hasattr(Rules, "packages_tolerance_allowed")

    def test_the_same_number_of_packages_is_not_a_discrepancy(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="400 bales",
            packing_packages="400 bales",
        )
        assessments = assess_one(shipment, make_policy())
        assert assessments == ()


# ---------------------------------------------------------------------
# The dates.
# ---------------------------------------------------------------------


class TestTheDateOfShipment:
    """A bill dated later is a discrepancy. A bill dated earlier is not."""

    def test_a_bill_dated_later_than_the_invoice_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_date="2026-04-08",
            invoice_date="2026-04-05",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD_PAYMENT

    def test_a_bill_dated_earlier_than_the_invoice_is_not_a_discrepancy(self):
        """The bank pays against the earlier date, so an earlier date
        on the bill is not a discrepancy."""
        shipment = make_shipment(
            bill_date="2026-03-28",
            invoice_date="2026-03-30",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is False

    def test_the_same_date_on_both_is_not_a_discrepancy(self):
        shipment = make_shipment(
            bill_date="2026-04-05",
            invoice_date="2026-04-05",
        )
        assessments = assess_one(shipment, make_policy())
        assert assessments == ()

    def test_the_rules_can_stop_a_later_date_being_a_discrepancy(self):
        shipment = make_shipment(
            bill_date="2026-04-08",
            invoice_date="2026-04-05",
        )
        assessment = only(
            assess_one(
                shipment,
                make_policy(later_date_is_discrepancy=False),
            )
        )
        assert assessment.is_discrepancy is False

    def test_a_date_written_in_words_is_read(self):
        shipment = make_shipment(
            bill_date="2026-04-08",
            invoice_date="5 April 2026",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True


# ---------------------------------------------------------------------
# The description.
# ---------------------------------------------------------------------


class TestTheDescription:
    """The description must correspond, not match word for word."""

    def test_a_general_description_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_description="general cargo",
            invoice_description="400 bales of woven polyester fabric",
            packing_description="400 bales of woven polyester fabric",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_a_description_that_corresponds_is_not_a_discrepancy(self):
        shipment = make_shipment(
            bill_description="10 pallets of cotton drill",
            invoice_description="10 pallets of cotton drill, 5000 metres",
            packing_description="10 pallets of cotton drill, 5000 metres",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is False

    def test_the_rules_can_ask_for_an_exact_match_instead(self):
        shipment = make_shipment(
            bill_description="10 pallets of cotton drill",
            invoice_description="10 pallets of cotton drill, 5000 metres",
            packing_description="10 pallets of cotton drill, 5000 metres",
        )
        assessment = only(
            assess_one(
                shipment,
                make_policy(description_must_correspond=False),
            )
        )
        assert assessment.is_discrepancy is True


# ---------------------------------------------------------------------
# The terms of sale.
# ---------------------------------------------------------------------


class TestTheTermsOfSale:
    """The Incoterm and the named place have to agree."""

    def test_a_different_term_of_sale_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.CORRECT

    def test_a_different_named_place_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="FOB Oakland",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True

    def test_the_same_term_and_place_is_not_a_discrepancy(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="FOB Busan",
        )
        assessments = assess_one(shipment, make_policy())
        assert assessments == ()

    def test_a_term_without_a_place_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_incoterm="FOB",
            invoice_incoterm="FOB Busan",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True

    def test_the_rules_can_ask_for_no_named_place(self):
        shipment = make_shipment(
            bill_incoterm="FOB",
            invoice_incoterm="FOB Busan",
        )
        assessment = only(
            assess_one(
                shipment,
                make_policy(incoterm_must_be_named=False),
            )
        )
        assert assessment.is_discrepancy is False


# ---------------------------------------------------------------------
# The other fields.
# ---------------------------------------------------------------------


class TestTheOtherFields:
    """The parties, the ports and the freight terms."""

    def test_a_different_consignee_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_parties="Avilx Textiles Ltd to Meridian Apparel Inc",
            invoice_parties="Avilx Textiles Ltd to Northgate Retail Inc",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_a_different_port_of_discharge_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_discharge="Oakland",
            invoice_discharge="Long Beach",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_a_different_port_of_loading_is_a_discrepancy(self):
        shipment = make_shipment(
            bill_loading="Busan",
            invoice_loading="Ningbo",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True

    def test_different_freight_terms_are_a_discrepancy(self):
        shipment = make_shipment(
            bill_freight="freight collect",
            invoice_freight="freight prepaid",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.CORRECT


# ---------------------------------------------------------------------
# The effect and the resolution.
# ---------------------------------------------------------------------


class TestTheEffect:
    """What each difference does to the cargo."""

    def test_a_wrong_date_holds_the_payment(self):
        shipment = make_shipment(
            bill_date="2026-04-08",
            invoice_date="2026-04-05",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.effect is Effect.HOLD_PAYMENT
        assert assessment.blocks_payment is True
        assert assessment.holds_the_cargo is False

    def test_a_wrong_quantity_holds_the_cargo(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.effect is Effect.HOLD
        assert assessment.holds_the_cargo is True

    def test_a_wrong_term_of_sale_only_has_to_be_corrected(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.effect is Effect.CORRECT
        assert assessment.holds_the_cargo is False
        assert assessment.blocks_payment is False

    def test_a_difference_inside_a_tolerance_has_no_effect(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.effect is Effect.NOT_A_DISCREPANCY


class TestTheResolution:
    """Who has to fix it."""

    def test_a_wrong_date_is_the_carriers_to_fix(self):
        shipment = make_shipment(
            bill_date="2026-04-08",
            invoice_date="2026-04-05",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.resolution is Resolution.DISCLOSE_TO_THE_BANK

    def test_a_wrong_quantity_is_the_shippers_to_fix(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.resolution is Resolution.ASK_THE_SHIPPER_TO_AMEND

    def test_a_wrong_term_of_sale_is_the_carriers_to_fix(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.resolution is Resolution.ASK_THE_CARRIER_TO_AMEND

    def test_a_difference_inside_a_tolerance_needs_nothing(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.resolution is Resolution.NOTHING_TO_DO


# ---------------------------------------------------------------------
# The money.
# ---------------------------------------------------------------------


class TestTheMoney:
    """What the difference is worth."""

    def test_a_hold_is_worth_the_value_of_the_goods(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.amount_at_stake == 185_000.0

    def test_a_correction_is_worth_the_cost_of_the_amendment(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.amount_at_stake == 250.0

    def test_a_difference_inside_a_tolerance_is_worth_nothing(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.amount_at_stake == 0.0

    def test_the_value_of_the_goods_is_counted_once(self):
        """Two holds on the same cargo do not hold twice the money."""
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
            bill_description="general cargo",
            invoice_description="400 bales of woven polyester fabric",
            packing_description="400 bales of woven polyester fabric",
        )
        assessments = assess_one(shipment, make_policy())
        assert len(assessments) == 2
        assert total_at_stake(assessments) == 185_000.0


class TestTheSeverity:
    """The band, cut on the consequences."""

    def test_a_hold_on_a_large_cargo_is_critical(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.severity is Severity.CRITICAL

    def test_a_correction_is_low(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.severity is Severity.LOW

    def test_a_difference_inside_a_tolerance_has_no_severity(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.severity is Severity.NONE

    def test_the_worst_severity_is_the_worst_of_the_shipment(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessments = assess_one(shipment, make_policy())
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_a_shipment_with_no_discrepancies_has_no_severity(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="500 cartons",
            packing_quantity="500 cartons",
        )
        assessments = assess_one(shipment, make_policy())
        assert worst_severity(assessments) is Severity.NONE


# ---------------------------------------------------------------------
# The days to cure.
# ---------------------------------------------------------------------


class TestTheDaysToCure:
    """How long there is to put the discrepancy right."""

    def test_a_discrepancy_has_the_cure_days(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.days_to_cure == 7

    def test_a_shipment_that_has_sailed_has_a_different_clock(self):
        """Cargo that is at sea cannot be put right before it lands."""
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessment = only(assess_one(shipment, make_policy(has_sailed=True)))
        assert assessment.days_to_cure == 30

    def test_a_difference_inside_a_tolerance_has_no_days(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert assessment.days_to_cure == 0


# ---------------------------------------------------------------------
# The note.
# ---------------------------------------------------------------------


class TestTheNote:
    """The reader is told why."""

    def test_a_tolerated_difference_says_it_is_inside_the_tolerance(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert "quantity tolerance" in assessment.note

    def test_an_untolerated_quantity_says_it_is_outside(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert "outside the quantity tolerance" in assessment.note

    def test_a_package_difference_says_it_is_never_tolerated(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert "never tolerated" in assessment.note

    def test_an_earlier_date_says_so(self):
        shipment = make_shipment(
            bill_date="2026-03-28",
            invoice_date="2026-03-30",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert "no later" in assessment.note

    def test_a_general_description_says_it_does_not_correspond(self):
        shipment = make_shipment(
            bill_description="general cargo",
            invoice_description="400 bales of woven polyester fabric",
            packing_description="400 bales of woven polyester fabric",
        )
        assessment = only(assess_one(shipment, make_policy()))
        assert "does not correspond" in assessment.note


# ---------------------------------------------------------------------
# Finding the differences.
# ---------------------------------------------------------------------


class TestTheDifferences:
    """What the tool looks at."""

    def test_documents_that_agree_produce_no_differences(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="500 cartons",
            packing_quantity="500 cartons",
        )
        assert find_discrepancies(shipment) == ()

    def test_a_fact_one_document_does_not_carry_is_not_a_difference(self):
        """The bill carries a weight and no other document does. That is
        a gap, not a difference between two statements."""
        shipment = make_shipment(bill_weight="4800 kg")
        assert find_discrepancies(shipment) == ()

    def test_the_same_difference_is_reported_once(self):
        """The bill is compared with the invoice and with the packing
        list. When both say the same thing, that is one difference."""
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        differences = find_discrepancies(shipment)
        assert len(differences) == 1

    def test_the_invoice_and_the_packing_list_are_compared(self):
        """The tolerance rules depend on whether they correspond, so
        they have to be compared with each other."""
        shipment = make_shipment(
            invoice_quantity="515 cartons",
            packing_quantity="520 cartons",
        )
        differences = find_discrepancies(shipment)
        assert len(differences) == 1
        assert differences[0].against is DocumentKind.COMMERCIAL_INVOICE
        assert differences[0].compared_with is DocumentKind.PACKING_LIST

    def test_a_house_bill_is_compared_with_the_master_bill(self):
        house = (
            value(DocumentKind.HOUSE_BILL, FieldKind.QUANTITY, "500 cartons"),
        )
        shipment = make_shipment(
            bill_quantity="600 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
            house=house,
        )
        differences = find_discrepancies(shipment)
        assert any(
            d.against is DocumentKind.HOUSE_BILL
            and d.compared_with is DocumentKind.BILL_OF_LADING
            for d in differences
        )

    def test_a_shipment_with_no_house_bill_compares_nothing_to_one(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
        )
        differences = find_discrepancies(shipment)
        assert all(d.against is not DocumentKind.HOUSE_BILL for d in differences)


# ---------------------------------------------------------------------
# The lists.
# ---------------------------------------------------------------------


class TestTheLists:
    """The differences, kept apart."""

    def test_a_tolerated_difference_is_not_a_real_discrepancy(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="515 cartons",
            packing_quantity="515 cartons",
        )
        assessments = assess_one(shipment, make_policy())
        assert real_discrepancies(assessments) == ()
        assert len(differences_that_are_not_discrepancies(assessments)) == 1

    def test_a_real_discrepancy_is_not_in_the_tolerable_list(self):
        shipment = make_shipment(
            bill_quantity="500 cartons",
            invoice_quantity="600 cartons",
            packing_quantity="600 cartons",
        )
        assessments = assess_one(shipment, make_policy())
        assert len(real_discrepancies(assessments)) == 1
        assert differences_that_are_not_discrepancies(assessments) == ()

    def test_the_holding_list_is_the_holds(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessments = assess_one(shipment, make_policy())
        assert len(holding_discrepancies(assessments)) == 1
        assert blocking_payment(assessments) == ()

    def test_the_blocking_list_is_the_payment_holds(self):
        shipment = make_shipment(
            bill_date="2026-04-08",
            invoice_date="2026-04-05",
        )
        assessments = assess_one(shipment, make_policy())
        assert len(blocking_payment(assessments)) == 1
        assert holding_discrepancies(assessments) == ()

    def test_the_cost_of_correcting_is_the_sum_of_the_corrections(self):
        shipment = make_shipment(
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        assessments = assess_one(shipment, make_policy())
        assert total_to_amend(assessments) == 250.0

    def test_a_hold_is_not_in_the_cost_of_correcting(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        assessments = assess_one(shipment, make_policy())
        assert total_to_amend(assessments) == 0.0


# ---------------------------------------------------------------------
# The engine, called directly.
# ---------------------------------------------------------------------


class TestTheEngine:
    """The parts the report and the demo call."""

    def test_a_discrepancy_can_be_assessed_on_its_own(self):
        difference = Discrepancy(
            field=FieldKind.PACKAGES,
            against=DocumentKind.BILL_OF_LADING,
            compared_with=DocumentKind.COMMERCIAL_INVOICE,
            bill_value="400 bales",
            other_value="380 bales",
        )
        assessment = assess_discrepancy(difference, make_rules(), make_policy())
        assert assessment.is_discrepancy is True
        assert assessment.effect is Effect.HOLD

    def test_the_tolerance_can_be_withheld_on_its_own(self):
        difference = Discrepancy(
            field=FieldKind.QUANTITY,
            against=DocumentKind.BILL_OF_LADING,
            compared_with=DocumentKind.COMMERCIAL_INVOICE,
            bill_value="500 cartons",
            other_value="515 cartons",
        )
        assessment = assess_discrepancy(
            difference,
            make_rules(),
            make_policy(),
            tolerance_available=False,
        )
        assert assessment.is_discrepancy is True
        assert "not available" in assessment.note

    def test_the_two_documents_are_named_in_the_difference(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
        )
        difference = find_discrepancies(shipment)[0]
        assert difference.against is DocumentKind.BILL_OF_LADING
        assert difference.bill_value == "400 bales"
        assert difference.other_value == "380 bales"


if __name__ == "__main__":
    pytest.main([__file__])
