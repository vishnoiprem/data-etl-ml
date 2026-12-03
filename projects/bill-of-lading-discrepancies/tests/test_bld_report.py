"""What the reader is shown.

The report is the part a reader acts on, so its tests are about the
report: what it says, what it leaves out, and what it must never say.
A test that would pass on the broken report is not guarding anything.
"""

from __future__ import annotations

from datetime import date

import pytest

from bld import (
    DocumentKind,
    Effect,
    FieldKind,
    Policy,
    Rules,
    Shipment,
    Value,
    assess,
    render_report,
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


def make_policy(has_sailed: bool = False, **over) -> Policy:
    """The business the bank is dealing with."""
    return Policy(
        as_at=date(2026, 4, 15),
        rules=make_rules(**over),
        shipment_has_sailed=has_sailed,
        cargo_value=185_000.0,
    )


def value(kind: DocumentKind, field: FieldKind, text: str) -> Value:
    """A fact on a document."""
    return Value(kind=kind, field=field, value=text)


def make_shipment(**facts) -> Shipment:
    """A shipment with only the facts that are named."""
    master: list[Value] = []
    invoice_values: list[Value] = []
    packing_values: list[Value] = []

    for prefix, target, kind in (
        ("bill", master, DocumentKind.BILL_OF_LADING),
        ("invoice", invoice_values, DocumentKind.COMMERCIAL_INVOICE),
        ("packing", packing_values, DocumentKind.PACKING_LIST),
    ):
        for name, field in (
            ("quantity", FieldKind.QUANTITY),
            ("packages", FieldKind.PACKAGES),
            ("weight", FieldKind.WEIGHT),
            ("description", FieldKind.DESCRIPTION),
            ("date", FieldKind.DATE_OF_SHIPMENT),
            ("parties", FieldKind.PARTIES),
            ("incoterm", FieldKind.INCOTERM),
            ("freight", FieldKind.FREIGHT_TERMS),
            ("loading", FieldKind.PORT_OF_LOADING),
            ("discharge", FieldKind.PORT_OF_DISCHARGE),
        ):
            text = facts.get(f"{prefix}_{name}")
            if text is not None:
                target.append(value(kind, field, text))

    return Shipment(
        reference="TEST-1",
        master_bill=tuple(master),
        house_bill=facts.get("house", ()),
        invoice=tuple(invoice_values),
        packing_list=tuple(packing_values),
    )


def report_for(shipment: Shipment, policy: Policy | None = None) -> str:
    """The report for a shipment."""
    if policy is None:
        policy = make_policy()
    return render_report(assess(shipment, policy), policy, shipment, policy.rules)


def a_hold() -> Shipment:
    """A shipment whose cargo is held."""
    return make_shipment(
        bill_packages="400 bales",
        invoice_packages="380 bales",
        packing_packages="380 bales",
    )


def a_payment_hold() -> Shipment:
    """A shipment whose payment is held."""
    return make_shipment(
        bill_date="2026-04-08",
        invoice_date="2026-04-05",
    )


def a_correction() -> Shipment:
    """A shipment with a difference that only has to be corrected."""
    return make_shipment(
        bill_incoterm="FOB Busan",
        invoice_incoterm="CIF Oakland",
    )


def a_tolerated_difference() -> Shipment:
    """A shipment with a difference inside a tolerance."""
    return make_shipment(
        bill_quantity="500 cartons",
        invoice_quantity="515 cartons",
        packing_quantity="515 cartons",
    )


def a_clean_shipment() -> Shipment:
    """A shipment where the documents agree."""
    return make_shipment(
        bill_quantity="500 cartons",
        invoice_quantity="500 cartons",
        packing_quantity="500 cartons",
    )


# ---------------------------------------------------------------------
# The heading and the summary.
# ---------------------------------------------------------------------


class TestTheHeading:
    """The report says what it is."""

    def test_the_report_says_what_it_is(self):
        report = report_for(a_clean_shipment())
        assert "THE BILL OF LADING DISCREPANCIES" in report

    def test_the_report_names_the_shipment(self):
        report = report_for(a_clean_shipment())
        assert "Shipment TEST-1" in report

    def test_the_report_says_when_the_goods_have_sailed(self):
        report = report_for(a_hold(), make_policy(has_sailed=True))
        assert "The goods have sailed" in report

    def test_the_report_does_not_say_the_goods_have_sailed_when_they_have_not(self):
        report = report_for(a_hold())
        assert "The goods have sailed" not in report


class TestTheSummary:
    """What the report says at the top."""

    def test_a_clean_shipment_says_the_documents_agree(self):
        report = report_for(a_clean_shipment())
        assert "No discrepancies. The documents agree." in report

    def test_one_discrepancy_is_singular(self):
        report = report_for(a_hold())
        assert "1 discrepancy found." in report

    def test_two_discrepancies_are_plural(self):
        shipment = make_shipment(
            bill_packages="400 bales",
            invoice_packages="380 bales",
            packing_packages="380 bales",
            bill_incoterm="FOB Busan",
            invoice_incoterm="CIF Oakland",
        )
        report = report_for(shipment)
        assert "2 discrepancies found." in report

    def test_the_summary_says_how_much_the_cargo_is_worth(self):
        report = report_for(a_hold())
        assert "worth 185,000.00" in report

    def test_the_summary_says_how_many_hold_the_cargo(self):
        report = report_for(a_hold())
        assert "1 of them holds the cargo" in report

    def test_the_summary_says_how_many_stop_the_payment(self):
        report = report_for(a_payment_hold())
        assert "1 of them stops the bank paying" in report

    def test_the_summary_says_what_correcting_costs(self):
        report = report_for(a_correction())
        assert "at a cost of 250.00" in report

    def test_the_summary_says_how_long_the_bank_has(self):
        report = report_for(a_hold())
        assert "The bank has 5 days to examine the documents" in report

    def test_the_summary_says_how_long_the_discrepancies_have(self):
        report = report_for(a_hold())
        assert "put right within 7 days" in report

    def test_the_summary_says_the_days_a_sailed_shipment_has(self):
        """A shipment that is at sea has a different clock, and the
        summary must not quote the days of one that has not sailed."""
        report = report_for(a_hold(), make_policy(has_sailed=True))
        assert "put right within 30 days" in report

    def test_the_summary_does_not_quote_the_wrong_days(self):
        report = report_for(a_hold(), make_policy(has_sailed=True))
        assert "put right within 7 days" not in report


# ---------------------------------------------------------------------
# The lists.
# ---------------------------------------------------------------------


class TestTheHoldingList:
    """What holds the cargo."""

    def test_the_holding_list_has_a_heading(self):
        report = report_for(a_hold())
        assert "WHAT HOLDS THE CARGO" in report

    def test_the_holding_list_names_the_difference(self):
        report = report_for(a_hold())
        assert "the number of packages  400 bales  vs  380 bales" in report

    def test_the_holding_list_says_what_the_two_documents_say(self):
        report = report_for(a_hold())
        assert "The bill of lading says '400 bales'" in report
        assert "the commercial invoice says '380 bales'" in report

    def test_the_holding_list_says_the_cargo_is_held(self):
        report = report_for(a_hold())
        assert "The cargo is held until the paper is fixed." in report

    def test_the_holding_list_says_who_has_to_fix_it(self):
        report = report_for(a_hold())
        assert "Ask the carrier to amend the bill." in report

    def test_the_holding_list_says_the_value_is_counted_once(self):
        report = report_for(a_hold())
        assert "counted once" in report

    def test_a_shipment_with_no_holds_has_no_holding_list(self):
        report = report_for(a_correction())
        assert "WHAT HOLDS THE CARGO" not in report


class TestThePaymentList:
    """What stops the bank paying."""

    def test_the_payment_list_has_a_heading(self):
        report = report_for(a_payment_hold())
        assert "WHAT STOPS THE BANK PAYING" in report

    def test_the_payment_list_says_the_bank_will_not_pay(self):
        report = report_for(a_payment_hold())
        assert "The bank will not pay until the paper is fixed." in report

    def test_the_payment_list_says_to_tell_the_bank(self):
        report = report_for(a_payment_hold())
        assert "Tell the bank." in report

    def test_the_payment_list_says_it_cannot_be_fixed_quietly(self):
        report = report_for(a_payment_hold())
        assert "has to be told to the bank" in report

    def test_a_shipment_with_no_payment_hold_has_no_payment_list(self):
        report = report_for(a_hold())
        assert "WHAT STOPS THE BANK PAYING" not in report


class TestTheCorrectionList:
    """What only has to be corrected."""

    def test_the_correction_list_has_a_heading(self):
        report = report_for(a_correction())
        assert "WHAT ONLY HAS TO BE CORRECTED" in report

    def test_the_correction_list_says_nothing_stops(self):
        report = report_for(a_correction())
        assert "The paper has to be corrected, but nothing stops." in report

    def test_the_correction_list_says_what_it_costs(self):
        report = report_for(a_correction())
        assert "Correcting all of them costs 250.00" in report

    def test_the_correction_list_says_nothing_stops_while_it_is_done(self):
        report = report_for(a_correction())
        assert "Nothing stops while that is done." in report


class TestTheTolerableList:
    """The differences that are not discrepancies."""

    def test_the_tolerable_list_has_a_heading(self):
        report = report_for(a_tolerated_difference())
        assert "DIFFERENCES THAT ARE NOT DISCREPANCIES" in report

    def test_the_tolerable_list_says_why(self):
        report = report_for(a_tolerated_difference())
        assert "Inside the quantity tolerance." in report

    def test_the_tolerable_list_says_the_rules_were_applied(self):
        report = report_for(a_tolerated_difference())
        assert "the rules were applied, not overlooked" in report

    def test_a_shipment_with_no_tolerable_differences_has_no_such_list(self):
        report = report_for(a_hold())
        assert "DIFFERENCES THAT ARE NOT DISCREPANCIES" not in report

    def test_a_tolerated_difference_is_not_counted_as_a_discrepancy(self):
        report = report_for(a_tolerated_difference())
        assert "No discrepancies. The documents agree." in report


# ---------------------------------------------------------------------
# The fact block.
# ---------------------------------------------------------------------


class TestTheFactBlock:
    """The details of each discrepancy."""

    def test_the_fact_block_has_a_heading(self):
        report = report_for(a_hold())
        assert "THE DISCREPANCIES" in report

    def test_the_fact_block_names_the_field(self):
        report = report_for(a_hold())
        assert "  the number of packages" in report

    def test_the_fact_block_shows_both_documents(self):
        report = report_for(a_hold())
        assert "the bill of lading       400 bales" in report
        assert "the commercial invoice   380 bales" in report

    def test_the_fact_block_aligns_the_two_documents(self):
        """The document names are padded to the same width, so the
        two values line up."""
        report = report_for(a_hold())
        the_bill = [
            line
            for line in report.splitlines()
            if line.strip().startswith("the bill of lading")
            and "400 bales" in line
        ]
        the_invoice = [
            line
            for line in report.splitlines()
            if line.strip().startswith("the commercial invoice")
            and "380 bales" in line
        ]
        assert the_bill and the_invoice
        assert the_bill[0].index("400 bales") == the_invoice[0].index("380 bales")

    def test_the_fact_block_says_why_it_matters(self):
        report = report_for(a_hold())
        assert "why it matters   The cargo is held" in report

    def test_the_fact_block_says_what_to_do(self):
        report = report_for(a_hold())
        assert "what to do       Ask the carrier to amend the bill." in report

    def test_the_fact_block_says_why(self):
        report = report_for(a_hold())
        assert "why              The number of packages is never tolerated" in report

    def test_the_fact_block_says_the_severity(self):
        report = report_for(a_hold())
        assert "severity         critical" in report

    def test_the_fact_block_says_the_money_at_stake(self):
        report = report_for(a_hold())
        assert "money at stake   185,000.00" in report

    def test_the_fact_block_says_the_days_to_cure(self):
        report = report_for(a_hold())
        assert "days to cure     7" in report

    def test_the_fact_block_says_the_days_a_sailed_shipment_has(self):
        report = report_for(a_hold(), make_policy(has_sailed=True))
        assert "days to cure     30" in report

    def test_the_fact_block_is_not_printed_for_a_clean_shipment(self):
        report = report_for(a_clean_shipment())
        assert "THE DISCREPANCIES" not in report


# ---------------------------------------------------------------------
# The glossaries.
# ---------------------------------------------------------------------


class TestTheGlossaries:
    """The two explanations the reader is given."""

    def test_the_resolutions_glossary_is_printed(self):
        report = report_for(a_clean_shipment())
        assert "WHAT THE RESOLUTIONS MEAN" in report

    def test_the_severities_glossary_is_printed(self):
        report = report_for(a_clean_shipment())
        assert "WHAT THE SEVERITIES MEAN" in report

    def test_the_resolutions_glossary_explains_the_carrier(self):
        report = report_for(a_clean_shipment())
        assert "Ask the carrier to amend." in report
        assert "the carrier's own document" in report

    def test_the_resolutions_glossary_explains_the_shipper(self):
        report = report_for(a_clean_shipment())
        assert "Ask the shipper to amend." in report

    def test_the_resolutions_glossary_explains_the_bank(self):
        report = report_for(a_clean_shipment())
        assert "Tell the bank." in report

    def test_the_resolutions_glossary_explains_nothing_to_do(self):
        report = report_for(a_clean_shipment())
        assert "Nothing to do." in report

    def test_the_severities_glossary_gives_the_critical_value(self):
        report = report_for(a_clean_shipment())
        assert "More than 100,000.00 is at stake." in report

    def test_the_severities_glossary_gives_the_high_value(self):
        report = report_for(a_clean_shipment())
        assert "More than 50,000.00 is at stake." in report

    def test_the_severities_glossary_gives_the_medium_value(self):
        report = report_for(a_clean_shipment())
        assert "More than 10,000.00 is at stake." in report

    def test_the_severities_glossary_explains_the_low_band(self):
        report = report_for(a_clean_shipment())
        assert "worth urgent work" in report

    def test_the_severities_glossary_explains_the_none_band(self):
        report = report_for(a_clean_shipment())
        assert "Nothing is at stake." in report


# ---------------------------------------------------------------------
# What the report must never say.
# ---------------------------------------------------------------------


class TestWhatTheReportMustNotSay:
    """The failures the report is checked for."""

    def test_a_tolerated_difference_is_never_called_a_discrepancy(self):
        report = report_for(a_tolerated_difference())
        assert "1 discrepancy found" not in report

    def test_a_tolerated_difference_is_never_said_to_hold_the_cargo(self):
        report = report_for(a_tolerated_difference())
        assert "WHAT HOLDS THE CARGO" not in report

    def test_an_earlier_date_is_never_said_to_stop_the_payment(self):
        shipment = make_shipment(
            bill_date="2026-03-28",
            invoice_date="2026-03-30",
        )
        report = report_for(shipment)
        assert "WHAT STOPS THE BANK PAYING" not in report

    def test_the_report_never_says_discrepancys(self):
        for shipment in (a_hold(), a_payment_hold(), a_correction()):
            report = report_for(shipment)
            assert "discrepancys" not in report

    def test_the_report_never_says_one_one(self):
        for shipment in (a_hold(), a_payment_hold(), a_correction()):
            report = report_for(shipment)
            assert "1 one" not in report

    def test_the_report_never_says_a_lower_case_sentence_start(self):
        """Every sentence starts with a capital letter."""
        for shipment in (a_hold(), a_payment_hold(), a_correction()):
            report = report_for(shipment)
            for line in report.splitlines():
                stripped = line.strip()
                if stripped.startswith("the ") and stripped.endswith("."):
                    assert False, f"a lower case sentence: {stripped!r}"

    def test_the_report_never_says_the_wrong_number_of_days(self):
        report = report_for(a_hold(), make_policy(has_sailed=True))
        assert "put right within 7 days" not in report


if __name__ == "__main__":
    pytest.main([__file__])
