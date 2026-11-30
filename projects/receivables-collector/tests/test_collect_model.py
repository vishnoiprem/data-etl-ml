"""The model: what a debt is, who owes it, and what it is worth."""

from datetime import date

import pytest

from collect import (
    CollectionPolicy,
    Customer,
    Debt,
    DisputeStatus,
    PaymentBehaviour,
)

AS_OF = date(2026, 11, 30)


def make_customer(**kwargs) -> Customer:
    defaults = {
        "name": "Northgate Trading",
        "annual_value": 100_000.0,
        "typical_payment_days": 30,
        "behaviour": PaymentBehaviour.USUAL,
        "dispute_status": DisputeStatus.NONE,
        "cost_to_chase": 5.0,
    }
    defaults.update(kwargs)
    return Customer(**defaults)


def make_debt(**kwargs) -> Debt:
    defaults = {
        "invoice_number": "INV-2001",
        "customer": make_customer(),
        "amount": 1_000.0,
        "due_on": AS_OF - __import__("datetime").timedelta(days=30),
        "dispute_status": DisputeStatus.NONE,
        "chases_sent": 0,
    }
    defaults.update(kwargs)
    return Debt(**defaults)


class TestDisputeStatus:
    def test_a_query_does_not_stop_collection(self):
        assert DisputeStatus.QUERY.blocks_collection is False

    def test_a_dispute_stops_collection(self):
        assert DisputeStatus.DISPUTED.blocks_collection is True

    def test_no_dispute_does_not_stop_collection(self):
        assert DisputeStatus.NONE.blocks_collection is False


class TestCustomer:
    def test_a_defaulter_is_recognised(self):
        customer = make_customer(behaviour=PaymentBehaviour.DEFAULTER)
        assert customer.is_defaulter is True

    def test_a_slow_payer_is_not_a_defaulter(self):
        customer = make_customer(behaviour=PaymentBehaviour.SLOW)
        assert customer.is_defaulter is False

    def test_a_prompt_payer_is_not_a_defaulter(self):
        customer = make_customer(behaviour=PaymentBehaviour.PROMPT)
        assert customer.is_defaulter is False


class TestDebt:
    def test_days_overdue_counts_the_days_late(self):
        debt = make_debt(due_on=date(2026, 11, 1))
        assert debt.days_overdue(AS_OF) == 29

    def test_a_debt_not_yet_due_is_zero_days_overdue(self):
        debt = make_debt(due_on=date(2026, 12, 15))
        assert debt.days_overdue(AS_OF) == 0

    def test_days_overdue_is_the_same_whatever_day_it_is_worked_out(self):
        # The date is passed in, not taken from the clock, so a plan
        # worked out for a day comes out the same every time.
        debt = make_debt(due_on=date(2026, 11, 1))
        assert debt.days_overdue(date(2026, 11, 30)) == 29
        assert debt.days_overdue(date(2027, 1, 15)) == 75


class TestRecoveryRate:
    def test_a_normal_customer_pays_at_the_normal_rate(self):
        policy = CollectionPolicy()
        debt = make_debt()
        assert policy.recovery_rate(debt) == 0.80

    def test_a_defaulter_pays_at_the_defaulter_rate(self):
        policy = CollectionPolicy()
        debt = make_debt(customer=make_customer(behaviour=PaymentBehaviour.DEFAULTER))
        assert policy.recovery_rate(debt) == 0.25

    def test_each_chase_lowers_the_odds(self):
        policy = CollectionPolicy()
        debt = make_debt(chases_sent=1)
        assert policy.recovery_rate(debt) == pytest.approx(0.55)

    def test_two_chases_lower_the_odds_further(self):
        policy = CollectionPolicy()
        debt = make_debt(chases_sent=2)
        assert policy.recovery_rate(debt) == pytest.approx(0.30)

    def test_the_odds_never_fall_below_the_floor(self):
        policy = CollectionPolicy()
        debt = make_debt(chases_sent=9)
        assert policy.recovery_rate(debt) == policy.minimum_recovery_rate

    def test_a_defaulter_who_has_been_chased_reaches_the_floor(self):
        policy = CollectionPolicy()
        debt = make_debt(
            customer=make_customer(behaviour=PaymentBehaviour.DEFAULTER),
            chases_sent=1,
        )
        # 0.25 less one chase's decay is zero, so the floor holds.
        assert policy.recovery_rate(debt) == policy.minimum_recovery_rate
