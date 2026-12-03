"""What the reader sees.

A report is only useful if the reader can trust it, and a reader
trusts a report whose figures add up and whose sentences agree with
the verdicts printed under them. These tests are mostly about those
two things.

The defects they lock in, in the order they were found:

D1   the summary added a gross gap to a recoverable, so the lines
     could never reconcile.
D5   a summary line that contradicted itself.
D6   the reason under the verdict contradicted the verdict.
D10  a rate compared against the book and then never printed.
D11  a share rendered to six significant figures.
D13  a figure presented without saying where it is counted.
D16  "for 1 chargeable units" -- a plural with one.
D19  "1 charge(s)" -- a lazy plural.
D21  the legend must not claim every charge is agreed when one has
     no agreed rate.
D24  "1 charge that do not add up" -- the verb has to agree.
D25  a bill with two findings has to say both.
D26  the charge is billed at a rate; it is not itself a rate.
D27  the "what to do" has to mention every finding.
D28  the unexplained money is not part of the excess.
D29  the under-charged figure is measured across the charges.
D30  the under-charged sentence has to read properly.
D31  the legend has to describe what the verdict means.
D32  a verdict in the legend that no bill can ever get.
"""

from __future__ import annotations

import pytest

from fba import Charge, ChargeKind, Policy, Shipment, Verdict, book
from fba.report import money, render_bill, render_book, render_report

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


def the_book() -> "object":
    """A book with one of everything the report has to say."""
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


# ---------------------------------------------------------------------
# The money
# ---------------------------------------------------------------------


class TestTheMoney:
    def test_the_money_has_two_decimal_places(self) -> None:
        assert money(185.0) == "185.00"

    def test_the_money_has_a_thousands_separator(self) -> None:
        assert money(1_234.5) == "1,234.50"

    def test_the_money_rounds_to_the_nearest_cent(self) -> None:
        assert money(185.006) == "185.01"
        assert money(185.004) == "185.00"

    def test_no_money_is_still_money(self) -> None:
        assert money(0.0) == "0.00"


# ---------------------------------------------------------------------
# One charge
# ---------------------------------------------------------------------


class TestTheCharge:
    def _render(self, **kwargs) -> str:
        charge = a_charge(**kwargs)
        the_charge = book((a_shipment(charge),), POLICY).verdicts[
            0
        ].charge_verdicts[0]
        return "\n".join(_render_one(the_charge))

    def test_the_charge_shows_what_was_charged(self) -> None:
        text = self._render(amount=190.0)
        assert "190.00" in text

    def test_the_charge_shows_the_agreed_rate(self) -> None:
        text = self._render(amount=190.0, agreed_rate=185.0)
        assert "185.00" in text

    def test_the_charge_says_how_much_it_is_over(self) -> None:
        text = self._render(amount=190.0, agreed_rate=185.0)
        assert "5.00" in text

    def test_a_charge_with_no_rate_says_none_is_agreed(self) -> None:
        text = self._render(agreed_rate=None, amount=320.0)
        assert "none agreed" in text

    def test_the_charge_shows_the_units_that_were_charged(self) -> None:
        text = self._render(units=5.0, free_units=3.0, agreed_rate=90.0)
        assert "units charged" in text

    def test_the_charge_shows_the_allowance(self) -> None:
        text = self._render(units=5.0, free_units=3.0, agreed_rate=90.0)
        assert "3 free" in text

    def test_the_charge_shows_the_chargeable_units(self) -> None:
        text = self._render(units=5.0, free_units=3.0, agreed_rate=90.0)
        assert "chargeable units" in text

    def test_a_charge_with_one_unit_does_not_mention_units(self) -> None:
        text = self._render()
        assert "units charged" not in text

    def test_the_charge_shows_the_verdict(self) -> None:
        text = self._render()
        assert "VERDICT" in text
        assert "accept" in text

    def test_the_charge_shows_the_reason(self) -> None:
        text = self._render()
        assert "WHY" in text

    # D10 -- a finding worked out and never printed is not a finding.
    def test_a_rate_that_is_out_of_step_is_said_so(self) -> None:
        the_book_ = book(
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
        odd = the_book_.verdicts[2].charge_verdicts[0]
        text = "\n".join(_render_one(odd))
        assert "out of step" in text

    def test_a_rate_that_is_in_step_is_said_so(self) -> None:
        text = self._render()
        assert "in step" in text

    def test_the_rate_comparison_says_what_the_book_rate_is(self) -> None:
        text = self._render()
        assert "the rest of the book is at" in text


def _render_one(charge_verdict) -> list[str]:
    """One charge on a bill, as the report renders it."""
    from fba.report import render_charge

    return render_charge(charge_verdict)


# ---------------------------------------------------------------------
# One bill
# ---------------------------------------------------------------------


class TestTheBill:
    def _render(self, verdict) -> str:
        return "\n".join(render_bill(verdict))

    def test_the_bill_shows_the_reference(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "FB-9001" in text

    def test_the_bill_shows_the_carrier_and_the_route(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "maersk" in text
        assert "Shanghai to Felixstowe" in text

    def test_the_bill_shows_the_base_freight(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "base freight" in text
        assert "2,400.00" in text

    def test_the_bill_shows_the_total(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "THE TOTAL" in text

    def test_the_bill_shows_the_verdict(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "VERDICT" in text

    def test_a_bill_with_no_charges_says_so(self) -> None:
        book_ = book((a_shipment(),), POLICY)
        text = self._render(book_.verdicts[0])
        assert "no other charges on this bill" in text

    def test_a_bill_with_no_charges_says_there_is_nothing_to_judge(
        self,
    ) -> None:
        book_ = book((a_shipment(),), POLICY)
        text = self._render(book_.verdicts[0])
        assert "nothing to judge" in text
        assert "nothing to dispute" not in text

    # D6 -- the reason must not contradict the verdict.
    def test_the_reason_agrees_with_the_verdict(self) -> None:
        for verdict in the_book().verdicts:
            text = self._render(verdict)
            assert "every charge on the bill matches" not in text or (
                verdict.verdict is Verdict.ACCEPT
            )

    # D13 -- a figure has to say where it is counted.
    def test_the_recovery_says_where_it_is_counted(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "expected-back figure" in text

    def test_a_small_difference_says_it_is_not_in_the_figure(self) -> None:
        text = self._render(the_book().verdicts[1])
        assert "not in the book's" in text

    # D19 -- no lazy plurals.
    def test_there_are_no_lazy_plurals_in_the_report(self) -> None:
        text = render_report(the_book())
        assert "charge(s)" not in text

    # D24 -- the verb agrees with the count.
    def test_the_bill_reason_agrees_in_number(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "1 charge that does not add up" in text

    # D25 -- both findings are said.
    def test_a_bill_with_two_findings_says_both(self) -> None:
        the_book_ = book(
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
        text = self._render(the_book_.verdicts[0])
        assert "no agreed rate" in text
        assert "nobody else in the book is paying" in text

    # D27 -- the "what to do" says what to do about every finding.
    def test_the_actions_mention_the_unexplained_money(self) -> None:
        the_book_ = book(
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
        text = self._render(the_book_.verdicts[0])
        assert "no agreed rate" in text.split("WHAT TO DO")[1]

    def test_the_actions_mention_the_out_of_step_rate(self) -> None:
        the_book_ = book(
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
        text = self._render(the_book_.verdicts[0])
        actions = text.split("WHAT TO DO")[1]
        assert "nobody else in the book is paying" in actions

    def test_a_bill_to_dispute_says_what_to_ask_for(self) -> None:
        text = self._render(the_book().verdicts[0])
        assert "ask for" in text
        assert "216.00" in text

    def test_a_small_difference_says_it_is_not_worth_a_credit_note(self) -> None:
        text = self._render(the_book().verdicts[1])
        assert "credit note" in text

    def test_a_clean_bill_says_there_is_nothing_to_do(self) -> None:
        the_book_ = book(
            (a_shipment(a_charge(amount=185.0, agreed_rate=185.0)),),
            POLICY,
        )
        text = self._render(the_book_.verdicts[0])
        assert "nothing to do" in text


# ---------------------------------------------------------------------
# The whole book
# ---------------------------------------------------------------------


class TestTheBookReport:
    def test_the_report_says_how_many_bills_there_are(self) -> None:
        text = render_book(the_book())
        assert "3 bills" in text

    def test_the_report_says_what_was_billed(self) -> None:
        text = render_book(the_book())
        assert "billed in all" in text

    def test_the_report_says_how_much_was_accessorial(self) -> None:
        text = render_book(the_book())
        assert "accessorials" in text

    # D11 -- a share is not a measurement.
    def test_the_share_is_written_to_one_decimal_place(self) -> None:
        text = render_book(the_book())
        shares = [
            part.split("%")[0]
            for part in text.replace("(", " ").replace(")", " ").split()
            if part.endswith("%")
        ]
        assert shares
        for share in shares:
            assert len(share.split(".")[-1]) <= 1

    # D1 -- the summary has to reconcile.
    def test_the_two_shares_add_up_to_the_gross(self) -> None:
        book_ = the_book()
        assert (
            book_.total_excess_worthwhile + book_.total_excess_small
            == pytest.approx(book_.total_excess)
        )

    def test_the_gross_is_printed(self) -> None:
        text = render_book(the_book())
        assert "365.00 more was billed" in text

    def test_the_worthwhile_share_is_printed(self) -> None:
        text = render_book(the_book())
        assert "360.00 of that is on bills worth disputing" in text

    def test_the_small_share_is_printed(self) -> None:
        text = render_book(the_book())
        assert "5.00 of that is on bills whose" in text

    def test_the_expected_back_is_a_share_of_the_worthwhile(self) -> None:
        book_ = the_book()
        assert book_.total_recoverable == pytest.approx(
            book_.total_excess_worthwhile * book_.policy.recovery_rate
        )

    def test_the_report_says_the_two_add_up(self) -> None:
        text = render_book(the_book())
        assert "add up to 365.00" in text

    def test_the_gross_is_counted_once_and_not_added_to_anything(self) -> None:
        text = render_book(the_book())
        # The gross is said once as the headline, once as the sum of
        # the two shares, and once more where each of the other two
        # figures says it is not included. It is never *added* to
        # either of them.
        assert "365.00 of that is on bills worth disputing" not in text
        assert "365.00 of that is expected back" not in text

    def test_the_recoverable_is_not_presented_as_a_share_of_the_gross(
        self,
    ) -> None:
        text = render_book(the_book())
        assert "of that is expected back" not in text

    def test_no_figure_that_is_not_a_share_of_the_gross_is_called_one(
        self,
    ) -> None:
        text = render_book(the_book())
        gross = money(the_book().total_excess)
        shares = {
            gross,
            money(the_book().total_excess_worthwhile),
            money(the_book().total_excess_small),
        }
        recoverable = money(the_book().total_recoverable)

        # The block is the run of lines that splits the gross up.
        lines = text.split("\n")
        start = next(
            i
            for i, line in enumerate(lines)
            if "more was billed than the agreed rates allow" in line
        )
        end = next(
            i
            for i, line in enumerate(lines)
            if "which is all of it" in line
        )

        for line in lines[start : end + 1]:
            if "of that" not in line:
                continue
            figure = line.strip().split(" ")[0]
            assert figure in shares, (
                f"a figure is presented as a share of the gross: {line!r}"
            )
            assert figure != recoverable

    # D28 -- the unexplained money is not part of the excess.
    def test_the_unexplained_money_says_it_is_not_in_the_excess(self) -> None:
        text = render_book(the_book())
        assert "not in the 365.00 above" in text

    # D29 -- the under-charged figure is printed.
    def test_a_charge_below_the_rate_is_reported_in_the_summary(self) -> None:
        book_ = book(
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
        text = render_book(book_)
        assert "30.00 was charged below the agreed rates" in text

    def test_the_under_charged_money_says_it_is_not_in_the_excess(self) -> None:
        book_ = book(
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
        text = render_book(book_)
        assert "not in the 0.00 above either" in text

    def test_the_worth_disputing_list_adds_up_to_the_total(self) -> None:
        book_ = the_book()
        assert sum(v.recoverable for v in book_.worth_disputing) == (
            pytest.approx(book_.total_recoverable)
        )

    def test_the_worth_disputing_list_names_every_bill(self) -> None:
        text = render_book(the_book())
        for verdict in the_book().worth_disputing:
            assert verdict.shipment.reference in text

    def test_the_headline_and_the_list_are_the_same_bills(self) -> None:
        book_ = the_book()
        text = render_book(book_)
        listed = [
            v.shipment.reference
            for v in book_.worth_disputing
            if v.shipment.reference in text
        ]
        assert listed == [
            v.shipment.reference for v in book_.worth_disputing
        ]

    def test_a_book_with_nothing_to_dispute_says_none(self) -> None:
        book_ = book(
            (a_shipment(a_charge(amount=185.0, agreed_rate=185.0)),),
            POLICY,
        )
        text = render_book(book_)
        assert "no bill is above the agreed rates" in text

    def test_the_legend_explains_every_verdict(self) -> None:
        text = render_book(the_book())
        for verdict in Verdict:
            assert verdict.value in text

    # D21 and D31 -- the legend has to describe what the verdicts mean.
    def test_the_review_legend_does_not_claim_every_charge_is_agreed(
        self,
    ) -> None:
        text = render_book(the_book())
        for line in text.split("\n"):
            if line.strip().startswith("review"):
                assert "every charge is agreed" not in line

    def test_the_undercharged_legend_says_a_charge(self) -> None:
        text = render_book(the_book())
        for line in text.split("\n"):
            if line.strip().startswith("undercharged"):
                meaning = line.split("undercharged", 1)[1]
                assert "charge is below the agreed rate" in meaning

    # D32 -- the legend's "none" has to mean what it says.
    def test_a_bill_with_no_charges_is_none(self) -> None:
        book_ = book((a_shipment(),), POLICY)
        text = render_book(book_)
        assert "none" in text


# ---------------------------------------------------------------------
# The whole report
# ---------------------------------------------------------------------


class TestTheWholeReport:
    def test_the_report_has_the_summary_and_every_bill(self) -> None:
        text = render_report(the_book())
        assert "THE BILLS" in text
        for verdict in the_book().verdicts:
            assert verdict.shipment.reference in text

    def test_the_report_has_no_lazy_plurals(self) -> None:
        assert "charge(s)" not in render_report(the_book())

    def test_the_report_has_no_doubled_commas(self) -> None:
        assert ",," not in render_report(the_book())
