"""The engine: matching the invoices against the payments.

The pairing is where the mistakes are, because a payment matched to
the wrong invoice produces a report that says a customer has not paid
when they have. These tests pin down each rule of the pairing.
"""

from __future__ import annotations

from datetime import date

import pytest

from invrec import (
    Invoice,
    MatchPolicy,
    MatchStatus,
    Payment,
    chase_list,
    reconcile,
)

AS_OF = date(2026, 11, 30)


def invoice(
    number: str = "INV-1",
    customer: str = "Northgate Trading",
    due: date = date(2026, 10, 1),
    amount: float = 100.0,
    reference: str = "",
) -> Invoice:
    return Invoice(
        number=number,
        customer=customer,
        issued_on=date(2026, 9, 1),
        due_on=due,
        amount=amount,
        reference=reference or number,
    )


def payment(
    received: date = date(2026, 10, 1),
    amount: float = 100.0,
    reference: str = "",
    customer: str = "",
) -> Payment:
    return Payment(
        received_on=received, amount=amount, reference=reference, customer=customer
    )


def run(invoices, payments, policy=None):
    return reconcile(invoices, payments, policy=policy, as_of=AS_OF)


class TestPairing:
    def test_a_payment_that_quotes_the_reference_matches_that_invoice(self):
        result = run(
            [invoice(number="INV-100", amount=250.0)],
            [payment(amount=250.0, reference="INV-100")],
        )
        assert result.matched_count == 1
        assert not result.unmatched_invoices

    def test_a_payment_without_a_reference_matches_on_the_amount(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=250.0)],
        )
        assert result.matched_count == 1

    def test_the_reference_is_matched_ignoring_case_and_spacing(self):
        """A customer who wrote "inv 100" when the invoice said
        "INV-100" has quoted the reference."""
        result = run(
            [invoice(number="INV-100", amount=250.0)],
            [payment(amount=250.0, reference="inv 100")],
        )
        assert result.matched_count == 1

    def test_a_payment_that_quotes_the_wrong_reference_does_not_match(self):
        result = run(
            [invoice(number="INV-100", amount=250.0)],
            [payment(amount=250.0, reference="INV-999")],
        )
        assert result.matched_count == 0
        assert len(result.unmatched_payments) == 1

    def test_a_payment_that_matches_no_invoice_is_left_over(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=300.0)],
        )
        assert len(result.unmatched_payments) == 1
        assert len(result.unmatched_invoices) == 1

    def test_where_two_invoices_have_the_same_amount_the_older_one_is_paid(self):
        """A customer with two invoices for the same amount pays the
        older one first, and matching on the wrong one makes the
        report say an invoice is unpaid when it is not."""
        result = run(
            [
                invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0),
                invoice(number="INV-200", due=date(2026, 11, 1), amount=250.0),
            ],
            [payment(amount=250.0, reference="")],
        )
        assert result.matched_count == 1
        assert result.matches[0].invoice.number == "INV-100"
        assert [i.number for i in result.unmatched_invoices] == ["INV-200"]

    def test_the_invoice_due_soonest_is_paid_not_the_lowest_numbered(self):
        """Where two invoices have the same amount, the one that was
        due soonest is the one the customer was paying. Taking the
        lowest number instead would put the payment against an
        invoice that was not due yet, and leave the older one looking
        unpaid when it was paid."""
        result = run(
            [
                invoice(number="INV-900", due=date(2026, 10, 1), amount=250.0),
                invoice(number="INV-100", due=date(2026, 11, 1), amount=250.0),
            ],
            [payment(amount=250.0, reference="")],
        )
        assert result.matches[0].invoice.number == "INV-900"
        assert [i.number for i in result.unmatched_invoices] == ["INV-100"]

    def test_a_reference_claims_its_invoice_against_an_unreferenced_payment(self):
        """A reference is a claim on one invoice, and it holds that
        claim.

        The demo has two invoices for 4,250 and two payments for
        4,250, one quoting a reference and one not. The referenced
        payment takes the invoice it names, and the unreferenced one
        takes the invoice that is left. The other way round, the
        unreferenced payment would take the invoice and the
        referenced one would be stranded, which is not what the
        customer meant.
        """
        result = run(
            [
                invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0),
                invoice(number="INV-200", due=date(2026, 10, 1), amount=250.0),
            ],
            [
                payment(received=date(2026, 10, 2), amount=250.0, reference="INV-100"),
                payment(received=date(2026, 10, 2), amount=250.0, reference=""),
            ],
        )
        referenced = [m for m in result.matches if m.payment.reference]
        assert len(referenced) == 1
        assert referenced[0].invoice.number == "INV-100"
        assert len(result.unmatched_payments) == 0

    def test_a_reference_claims_its_invoice_when_only_one_is_left(self):
        """The referenced payment takes the invoice it names, even
        where an unreferenced payment for the same amount arrived
        first."""
        result = run(
            [
                invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0),
                invoice(number="INV-200", due=date(2026, 10, 1), amount=250.0),
            ],
            [
                payment(received=date(2026, 10, 1), amount=250.0, reference=""),
                payment(received=date(2026, 10, 2), amount=250.0, reference="INV-100"),
            ],
        )
        referenced = [m for m in result.matches if m.payment.reference]
        assert len(referenced) == 1
        assert referenced[0].invoice.number == "INV-100"

    def test_an_unreferenced_payment_does_not_take_a_claimed_invoice(self):
        result = run(
            [
                invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0),
                invoice(number="INV-200", due=date(2026, 10, 1), amount=250.0),
            ],
            [
                payment(received=date(2026, 10, 2), amount=250.0, reference="INV-100"),
                payment(received=date(2026, 10, 2), amount=250.0, reference=""),
            ],
        )
        # The unreferenced payment took the invoice that was left.
        unreferenced = [m for m in result.matches if not m.payment.reference]
        assert len(unreferenced) == 1
        assert unreferenced[0].invoice.number == "INV-200"


class TestFindings:
    def test_a_short_payment_is_a_finding(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=200.0, reference="INV-1")],
        )
        assert len(result.breaks) == 1
        assert result.breaks[0].status is MatchStatus.SHORT

    def test_the_difference_is_what_is_still_owed(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=200.0, reference="INV-1")],
        )
        assert result.breaks[0].difference == pytest.approx(-50.0)

    def test_an_overpayment_is_a_finding(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=300.0, reference="INV-1")],
        )
        assert len(result.breaks) == 1
        assert result.breaks[0].status is MatchStatus.OVERPAID

    def test_a_late_payment_is_not_a_finding(self):
        """The money arrived in full. What is wrong is when it came."""
        result = run(
            [invoice(due=date(2026, 10, 1), amount=250.0)],
            [payment(received=date(2026, 10, 20), amount=250.0, reference="INV-1")],
        )
        assert len(result.breaks) == 0
        assert len(result.late) == 1

    def test_a_short_payment_that_is_also_late_is_reported_as_short(self):
        """The money that is missing matters more than the days it is
        late."""
        result = run(
            [invoice(due=date(2026, 10, 1), amount=250.0)],
            [payment(received=date(2026, 10, 20), amount=200.0, reference="INV-1")],
        )
        assert result.breaks[0].status is MatchStatus.SHORT


class TestTotals:
    def test_the_outstanding_is_what_is_owed(self):
        result = run(
            [
                invoice(number="INV-100", amount=250.0),
                invoice(number="INV-200", amount=400.0),
            ],
            [payment(amount=200.0, reference="INV-100")],
        )
        # The 50 short on INV-100 plus the whole of INV-200.
        assert result.outstanding == pytest.approx(450.0)

    def test_the_overpaid_is_the_extra_paid(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=300.0, reference="INV-1")],
        )
        assert result.overpaid == pytest.approx(50.0)

    def test_the_overpaid_does_not_include_the_unidentified_payments(self):
        """An overpayment is known to be too much for a particular
        invoice. A payment that matches nothing at all is a different
        thing, and adding the two together makes one customer look as
        though they owe the merchant thousands."""
        result = run(
            [invoice(amount=250.0)],
            [
                payment(amount=300.0, reference="INV-1"),
                payment(amount=475.0),
            ],
        )
        assert result.overpaid == pytest.approx(50.0)
        assert result.unidentified == pytest.approx(475.0)

    def test_the_unidentified_is_the_payments_that_matched_nothing(self):
        result = run(
            [invoice(amount=250.0)],
            [payment(amount=300.0, reference="INV-1"), payment(amount=475.0)],
        )
        assert result.unidentified == pytest.approx(475.0)

    def test_the_invoiced_includes_the_written_off_invoices(self):
        """They were invoiced, the money was expected and it did not
        arrive, and a report that leaves them out makes the merchant
        look better at collecting money than they are."""
        result = run(
            [
                invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0),
                invoice(number="INV-OLD", due=date(2026, 1, 1), amount=999.0),
            ],
            [payment(amount=250.0, reference="INV-100")],
            policy=MatchPolicy(write_off_days=90),
        )
        assert result.total_invoiced == pytest.approx(1249.0)


class TestWriteOffs:
    def test_an_old_invoice_is_written_off_and_not_chased(self):
        result = run(
            [invoice(number="INV-OLD", due=date(2026, 1, 1), amount=999.0)],
            [],
            policy=MatchPolicy(write_off_days=90),
        )
        assert len(result.written_off) == 1
        assert chase_list(result, MatchPolicy(write_off_days=90)) == []

    def test_a_written_off_invoice_is_not_matched_by_a_payment_of_the_same_amount(self):
        """An invoice that has been written off has been given up on
        deliberately, and a payment that happens to be the right
        amount is not that invoice being paid."""
        result = run(
            [invoice(number="INV-OLD", due=date(2026, 1, 1), amount=999.0)],
            [payment(amount=999.0, reference="INV-OLD")],
            policy=MatchPolicy(write_off_days=90),
        )
        assert result.matched_count == 0
        assert len(result.written_off) == 1

    def test_a_written_off_invoice_is_not_outstanding(self):
        """It has been given up on, and saying it is still owed would
        mean the number never goes down and the merchant stops
        believing it."""
        result = run(
            [invoice(number="INV-OLD", due=date(2026, 1, 1), amount=999.0)],
            [],
            policy=MatchPolicy(write_off_days=90),
        )
        assert result.outstanding == pytest.approx(0.0)


class TestChaseList:
    def test_an_unpaid_invoice_is_chased(self):
        result = run(
            [invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0)],
            [],
        )
        chase = chase_list(result)
        assert len(chase) == 1
        assert chase[0].amount_owed == pytest.approx(250.0)

    def test_a_short_payment_is_chased_for_the_shortfall(self):
        """A customer who paid 200 of a 250 invoice owes 50. Chasing
        them for 250 is chasing them for money they have already
        paid, which is how a merchant loses the customer."""
        result = run(
            [invoice(number="INV-100", amount=250.0)],
            [payment(amount=200.0, reference="INV-100")],
        )
        chase = chase_list(result)
        assert len(chase) == 1
        assert chase[0].amount_owed == pytest.approx(50.0)

    def test_a_late_payment_is_not_chased(self):
        """The money arrived. There is nothing to chase for."""
        result = run(
            [invoice(number="INV-100", due=date(2026, 10, 1), amount=250.0)],
            [payment(received=date(2026, 10, 20), amount=250.0, reference="INV-100")],
        )
        assert chase_list(result) == []

    def test_an_invoice_too_small_to_chase_is_not_chased(self):
        result = run(
            [invoice(number="INV-100", amount=0.50)],
            [],
            policy=MatchPolicy(minimum_to_chase=1.0),
        )
        assert chase_list(result, MatchPolicy(minimum_to_chase=1.0)) == []
