"""The model: what an invoice is, what a payment is, what the policy says.

These pin down the rules that decide what counts as a match and what
counts as a finding, because those rules are what the whole
reconciliation hangs on.
"""

from __future__ import annotations

from datetime import date

import pytest

from invrec import (
    Invoice,
    MatchPolicy,
    MatchStatus,
    Payment,
)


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
) -> Payment:
    return Payment(received_on=received, amount=amount, reference=reference)


class TestMatchStatus:
    def test_a_matched_payment_is_not_a_break(self):
        assert not MatchStatus.MATCHED.is_break

    def test_a_short_payment_is_a_break(self):
        """Money is missing. That is a finding."""
        assert MatchStatus.SHORT.is_break

    def test_an_overpayment_is_a_break(self):
        """Money is wrong. That is a finding."""
        assert MatchStatus.OVERPAID.is_break

    def test_a_late_payment_is_not_a_break(self):
        """The money arrived in full. What is wrong is when it came,
        and that is not the same problem as money being missing."""
        assert not MatchStatus.LATE.is_break

    def test_a_late_payment_is_late(self):
        assert MatchStatus.LATE.is_late


class TestMatchPolicy:
    def test_a_payment_on_the_due_date_is_on_time(self):
        policy = MatchPolicy()
        assert policy.is_on_time(invoice(), payment())

    def test_a_payment_one_day_late_is_late(self):
        policy = MatchPolicy()
        assert not policy.is_on_time(
            invoice(), payment(received=date(2026, 10, 2))
        )

    def test_a_payment_within_the_tolerance_is_on_time(self):
        """Three days late is on time, because that is what the
        tolerance says."""
        policy = MatchPolicy(on_time_days=3)
        assert policy.is_on_time(
            invoice(), payment(received=date(2026, 10, 4))
        )

    def test_a_payment_beyond_the_tolerance_is_late(self):
        policy = MatchPolicy(on_time_days=3)
        assert not policy.is_on_time(
            invoice(), payment(received=date(2026, 10, 5))
        )

    def test_a_payment_a_penny_short_is_within_the_tolerance(self):
        """A penny out is inside a penny's tolerance. Chasing a penny
        has no credibility left for the cases that matter."""
        policy = MatchPolicy()
        assert not policy.is_short(invoice(), payment(amount=99.99))

    def test_a_payment_a_penny_over_is_within_the_tolerance(self):
        policy = MatchPolicy()
        assert not policy.is_overpaid(invoice(), payment(amount=100.01))

    def test_a_payment_more_than_the_tolerance_short_is_short(self):
        policy = MatchPolicy()
        assert policy.is_short(invoice(), payment(amount=99.90))

    def test_a_payment_more_than_the_tolerance_over_is_overpaid(self):
        policy = MatchPolicy()
        assert policy.is_overpaid(invoice(), payment(amount=100.10))

    def test_a_payment_within_the_tolerance_is_neither(self):
        """A penny out is not worth a phone call, and a merchant who
        chases a penny has no credibility left for the real cases."""
        policy = MatchPolicy(tolerance_amount=0.05)
        assert not policy.is_short(invoice(), payment(amount=99.99))
        assert not policy.is_overpaid(invoice(), payment(amount=100.01))


class TestInvoice:
    def test_an_invoice_past_its_due_date_is_overdue(self):
        past = Invoice(
            number="INV-1",
            customer="Northgate",
            issued_on=date(2026, 9, 1),
            due_on=date(2020, 1, 1),
            amount=100.0,
        )
        assert past.is_overdue

    def test_an_invoice_not_past_its_due_date_is_not_overdue(self):
        assert not invoice(due=date(2099, 1, 1)).is_overdue
