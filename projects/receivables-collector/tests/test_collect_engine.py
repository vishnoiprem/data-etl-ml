"""The engine: what to chase, in what order, and for how much."""

from datetime import date, timedelta

import pytest

from collect import (
    CollectionPolicy,
    Customer,
    Debt,
    DisputeStatus,
    PaymentBehaviour,
    build_plan,
    estimate,
    group_by_customer,
)

AS_OF = date(2026, 11, 30)

POLICY = CollectionPolicy(
    write_off_days=180,
    minimum_amount=10.0,
    recovery_rate_normal=0.80,
    recovery_rate_defaulter=0.25,
    decay_per_chase=0.25,
    minimum_recovery_rate=0.05,
    cost_per_chase=5.0,
    days_before_first_chase=7,
)


def customer(name: str, **kwargs) -> Customer:
    defaults = {
        "name": name,
        "annual_value": 100_000.0,
        "typical_payment_days": 30,
        "behaviour": PaymentBehaviour.USUAL,
        "dispute_status": DisputeStatus.NONE,
        "cost_to_chase": 5.0,
    }
    defaults.update(kwargs)
    return Customer(**defaults)


def debt(number: str, cust: Customer, amount: float, days: int = 30, **kwargs) -> Debt:
    defaults = {
        "invoice_number": number,
        "customer": cust,
        "amount": amount,
        "due_on": AS_OF - timedelta(days=days),
        "dispute_status": DisputeStatus.NONE,
        "chases_sent": 0,
    }
    defaults.update(kwargs)
    return Debt(**defaults)


class TestSkipping:
    def test_a_disputed_debt_is_not_chased(self):
        d = debt("INV-1", customer("A"), 1_000.0, dispute_status=DisputeStatus.DISPUTED)
        plan = build_plan([d], policy=POLICY, as_of=AS_OF)
        assert plan.calls == []
        assert plan.skipped[0][1] == "disputed"

    def test_an_account_on_dispute_is_not_chased(self):
        cust = customer("A", dispute_status=DisputeStatus.DISPUTED)
        plan = build_plan([debt("INV-1", cust, 1_000.0)], policy=POLICY, as_of=AS_OF)
        assert plan.calls == []
        assert plan.skipped[0][1] == "account on dispute"

    def test_a_debt_too_old_to_chase_is_not_chased(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0, days=200)], policy=POLICY, as_of=AS_OF
        )
        assert plan.skipped[0][1] == "too old to chase"

    def test_a_debt_too_small_to_chase_is_not_chased(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 4.50)], policy=POLICY, as_of=AS_OF
        )
        assert plan.skipped[0][1] == "too small to chase"

    def test_a_debt_not_yet_due_to_chase_is_not_chased(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0, days=3)], policy=POLICY, as_of=AS_OF
        )
        assert plan.skipped[0][1] == "not yet due to chase"

    def test_a_debt_chased_three_times_is_not_chased(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0, chases_sent=3)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert plan.skipped[0][1] == "chased three times"

    def test_a_disputed_debt_is_skipped_before_the_age_is_considered(self):
        # A dispute means the money is not collectable at all, so it
        # is reported as a dispute rather than as being too old.
        d = debt("INV-1", customer("A"), 1_000.0, days=400, dispute_status=DisputeStatus.DISPUTED)
        plan = build_plan([d], policy=POLICY, as_of=AS_OF)
        assert plan.skipped[0][1] == "disputed"


class TestTheOrder:
    def test_the_plan_is_ordered_by_the_money_expected_to_come_in(self):
        small = customer("Small")
        big = customer("Big")
        debts = [
            debt("INV-1", small, 1_000.0),
            debt("INV-2", big, 5_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [c.name for c in plan.calls] == ["Big", "Small"]

    def test_a_bigger_debt_from_a_worse_customer_can_still_come_first(self):
        # The order is on the money expected to arrive, not on the
        # size of the debt. 5,000 at 25 per cent is 1,250, and 1,000
        # at 80 per cent is 800, so the bigger debt is still the
        # better chase. The tool does not pretend otherwise.
        good = customer("Good")
        bad = customer("Bad", behaviour=PaymentBehaviour.DEFAULTER)
        debts = [
            debt("INV-1", good, 1_000.0),
            debt("INV-2", bad, 5_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [c.name for c in plan.calls] == ["Bad", "Good"]

    def test_a_customer_is_ranked_by_their_whole_account_not_one_invoice(self):
        # One customer with three invoices is one call, and the call
        # is worth what the three invoices together are worth.
        many = customer("Many")
        debts = [
            debt("INV-1", many, 3_000.0),
            debt("INV-2", many, 3_000.0),
            debt("INV-3", many, 3_000.0),
            debt("INV-4", customer("One"), 5_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [c.name for c in plan.calls] == ["Many", "One"]

    def test_the_order_is_on_the_money_and_not_on_the_net(self):
        # The first customer owes money on two invoices and costs 100
        # to ring, so the cost is spread to 50 an invoice. They
        # expect 4,800 and net 4,700. The second owes money on one
        # invoice, costs 5 to ring, and expects 4,760 and nets 4,755.
        #
        # On net value the second customer is the better chase. On the
        # money expected they are not, and the money is what comes
        # in, so the first customer comes first.
        dear = customer("Dear", cost_to_chase=100.0)
        cheap = customer("Cheap", cost_to_chase=5.0)
        debts = [
            debt("INV-1", dear, 3_000.0),
            debt("INV-2", dear, 3_000.0),
            debt("INV-3", cheap, 5_950.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        dear_call = next(c for c in plan.calls if c.name == "Dear")
        cheap_call = next(c for c in plan.calls if c.name == "Cheap")
        assert dear_call.expected_recovery > cheap_call.expected_recovery
        assert cheap_call.net_value > dear_call.net_value

        assert [c.name for c in plan.calls] == ["Dear", "Cheap"]

    def test_a_customer_is_ranked_on_their_whole_account_not_one_invoice(self):
        # The first invoice is small and the second is large. If the
        # customer were ranked on their first invoice, they would come
        # after the customer with the single mid-sized invoice.
        mixed = customer("Mixed")
        debts = [
            debt("INV-1", mixed, 100.0),
            debt("INV-2", mixed, 9_000.0),
            debt("INV-3", customer("Other"), 5_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [c.name for c in plan.calls] == ["Mixed", "Other"]

    def test_where_the_money_is_the_same_the_older_debt_comes_first(self):
        a = customer("A")
        b = customer("B")
        debts = [
            debt("INV-1", a, 1_000.0, days=10),
            debt("INV-2", b, 1_000.0, days=60),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [c.name for c in plan.calls] == ["B", "A"]

    def test_the_invoices_are_in_the_plan_s_order_not_their_own(self):
        # The invoices follow their customer, so the detail report
        # and the working order cannot disagree about who comes first.
        #
        # The invoice numbers here run the other way: the customer
        # who is chased first has the higher number. A list sorted on
        # the invoice number puts them the other way round, and the
        # credit controller reads the invoices in the wrong order.
        big = customer("Big")
        small = customer("Small")
        debts = [
            debt("INV-9001", big, 5_000.0),
            debt("INV-1001", small, 1_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        assert [c.name for c in plan.calls] == ["Big", "Small"]
        assert [e.debt.invoice_number for e in plan.estimates] == [
            "INV-9001",
            "INV-1001",
        ]


class TestTheCost:
    def test_one_customer_with_three_invoices_costs_one_call(self):
        cust = customer("A", cost_to_chase=5.0)
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 1_000.0),
            debt("INV-3", cust, 1_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.total_cost == 5.0
        assert plan.calls_needed == 1

    def test_the_cost_is_spread_across_the_customers_invoices(self):
        cust = customer("A", cost_to_chase=6.0)
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 1_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [e.cost for e in plan.worth_chasing] == [3.0, 3.0]

    def test_two_customers_cost_two_calls(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 1_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.total_cost == 10.0
        assert plan.calls_needed == 2

    def test_the_cost_of_the_plan_agrees_with_the_cost_of_the_calls(self):
        # The cost and the net value have to be measured the same
        # way, or the plan says one thing and means another.
        cust = customer("A", cost_to_chase=8.0)
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
            debt("INV-3", customer("B"), 500.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.total_net_value == (
            plan.total_expected_recovery - plan.total_cost
        )


class TestWhoseCostOfChasing:
    """Whose cost of a call it is.

    The merchant sets what a call costs. Some customers cost more than
    that -- a courier, a long distance, a difficult address. The
    merchant's standard cost is the policy's, and a customer's own cost
    overrides it.
    """

    def test_the_merchants_standard_cost_is_used_when_the_customer_has_none(self):
        policy = CollectionPolicy(cost_per_chase=20.0)
        plan = build_plan(
            [debt("INV-1", customer("A", cost_to_chase=None), 1_000.0)],
            policy=policy,
            as_of=AS_OF,
        )
        assert plan.total_cost == 20.0

    def test_the_merchants_standard_cost_changes_the_plan(self):
        # This is the defect: the policy's cost was never read, so a
        # merchant who set the cost of a call to twenty got a plan
        # that charged five, and the plan was wrong in the direction
        # that makes chasing look cheap.
        debts = [debt("INV-1", customer("A", cost_to_chase=None), 1_000.0)]

        cheap = build_plan(debts, policy=CollectionPolicy(cost_per_chase=5.0), as_of=AS_OF)
        dear = build_plan(debts, policy=CollectionPolicy(cost_per_chase=20.0), as_of=AS_OF)

        assert cheap.total_cost == 5.0
        assert dear.total_cost == 20.0

    def test_a_customers_own_cost_overrides_the_standard(self):
        policy = CollectionPolicy(cost_per_chase=20.0)
        plan = build_plan(
            [debt("INV-1", customer("A", cost_to_chase=45.0), 1_000.0)],
            policy=policy,
            as_of=AS_OF,
        )
        assert plan.total_cost == 45.0

    def test_a_dear_customer_can_be_left_alone_because_of_the_cost(self):
        # The cost is what decides whether the call is worth making.
        # A customer who costs thirty to ring is not chased when the
        # money is thin, and is chased when the money is there.
        #
        # The customer is a defaulter, so the odds are 25 per cent.
        cust = customer(
            "A", behaviour=PaymentBehaviour.DEFAULTER, cost_to_chase=30.0
        )

        # 1,000 at 25 per cent is 250 expected, against a call that
        # costs 30: worth chasing.
        worth_it = build_plan(
            [debt("INV-1", cust, 1_000.0)], policy=POLICY, as_of=AS_OF
        )
        assert worth_it.calls_needed == 1

        # At 100, the odds are floored at five per cent, so five
        # pounds is expected against a call that costs thirty.
        # Chasing it throws money away, so it is not chased.
        thin = build_plan(
            [debt("INV-1", cust, 100.0)],
            policy=CollectionPolicy(cost_per_chase=30.0),
            as_of=AS_OF,
        )
        assert thin.calls_needed == 0
        assert thin.skipped[0][1] == "not worth the call"

        # The same debt, and the same customer, but the merchant's
        # standard cost is used because this customer has no cost of
        # their own. Five pounds against five expected is worth it.
        standard = customer(
            "B", behaviour=PaymentBehaviour.DEFAULTER, cost_to_chase=None
        )
        cheap = build_plan(
            [debt("INV-1", standard, 100.0)],
            policy=CollectionPolicy(cost_per_chase=5.0),
            as_of=AS_OF,
        )
        assert cheap.calls_needed == 1

        # And the same customer with a cost of their own is still not
        # chased at thirty: the customer's own cost wins over the
        # merchant's standard one.
        assert cheap.calls[0].cost == 5.0
        assert thin.calls == []

    def test_the_summary_shows_the_cost_the_plan_charged(self):
        policy = CollectionPolicy(cost_per_chase=20.0)
        plan = build_plan(
            [debt("INV-1", customer("A", cost_to_chase=None), 1_000.0)],
            policy=policy,
            as_of=AS_OF,
        )
        assert plan.calls[0].cost == 20.0

    def test_the_summary_shows_a_customers_own_cost(self):
        policy = CollectionPolicy(cost_per_chase=20.0)
        plan = build_plan(
            [debt("INV-1", customer("A", cost_to_chase=45.0), 1_000.0)],
            policy=policy,
            as_of=AS_OF,
        )
        assert plan.calls[0].cost == 45.0

    def test_the_plan_carries_the_policy_it_was_built_under(self):
        policy = CollectionPolicy(cost_per_chase=20.0)
        plan = build_plan(
            [debt("INV-1", customer("A", cost_to_chase=None), 1_000.0)],
            policy=policy,
            as_of=AS_OF,
        )
        # Anything working from the plan has to work from the same
        # rules, and not from a fresh default.
        assert plan.policy.cost_per_chase == 20.0
        assert plan.chase_cost_of(customer("B", cost_to_chase=None)) == 20.0


class TestTheDecision:
    def test_a_customer_is_chased_when_the_call_pays_for_itself(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 100.0)], policy=POLICY, as_of=AS_OF
        )
        assert plan.calls_needed == 1

    def test_a_customer_is_not_chased_when_the_call_costs_more_than_it_brings(self):
        # A defaulter chased twice: 5 per cent of 60 is 3, against a
        # call that costs 5.
        cust = customer("A", behaviour=PaymentBehaviour.DEFAULTER)
        plan = build_plan(
            [debt("INV-1", cust, 60.0, chases_sent=2)], policy=POLICY, as_of=AS_OF
        )
        assert plan.calls_needed == 0

    def test_a_debt_not_worth_chasing_is_reported_with_a_reason(self):
        # It used to disappear: in neither the plan nor the list of
        # what was not being chased. A decision the merchant never
        # sees is a decision they cannot check.
        cust = customer("A", behaviour=PaymentBehaviour.DEFAULTER)
        plan = build_plan(
            [debt("INV-1", cust, 60.0, chases_sent=2)], policy=POLICY, as_of=AS_OF
        )
        assert len(plan.skipped) == 1
        assert plan.skipped[0][0].invoice_number == "INV-1"
        assert "worth the call" in plan.skipped[0][1]

    def test_a_customer_with_one_good_invoice_is_rung_even_if_another_is_worthless(self):
        # The decision is about the customer. This customer is worth
        # 800 against a call that costs 5, so they are rung, and the
        # worthless invoice is raised on that call. The second invoice
        # is a defaulter's, chased twice, so five per cent of 60 is 3,
        # which is worth less than the call on its own.
        cust = customer("Ashcombe", behaviour=PaymentBehaviour.DEFAULTER)
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 60.0, chases_sent=2),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.calls_needed == 1
        assert {e.debt.invoice_number for e in plan.worth_chasing} == {
            "INV-1",
            "INV-2",
        }

    def test_a_customer_who_is_not_worth_a_call_is_not_rung_on_one_good_invoice(self):
        # The other side of the same rule, and the only fixture that
        # can tell it apart.
        #
        # One call, two invoices, thirty pounds. The odds are floored
        # at five per cent, so 400 is expected at twenty pounds and 60
        # is expected at three. Together that is 23, which is less
        # than the thirty the call costs, so this customer is not worth
        # ringing.
        #
        # Judged on the first invoice alone it looks different: 20
        # expected against that invoice's share of the call, 15. So a
        # rule that compares the customer's money against the cost of
        # one invoice would chase them, and the merchant would make a
        # call that loses seven pounds.
        cust = customer(
            "Ashcombe", behaviour=PaymentBehaviour.DEFAULTER, cost_to_chase=30.0
        )
        debts = [
            debt("INV-1", cust, 400.0, chases_sent=2),
            debt("INV-2", cust, 60.0, chases_sent=2),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        assert plan.calls_needed == 0
        assert plan.worth_chasing == []
        assert len(plan.skipped) == 2
        assert all(
            reason == "not worth the call" for _, reason in plan.skipped
        )

    def test_a_worthless_invoice_is_raised_on_a_call_that_is_being_made(self):
        # The cost has to be spread thin enough for the difference to
        # show. This customer's call costs 30 and covers three
        # invoices, so ten pounds of cost lands on each. The third
        # invoice is a defaulter's, chased twice: five per cent of 60
        # is 3, which is worth less than 10.
        #
        # Judged invoice by invoice, that invoice is dropped. Judged
        # as a customer, the call brings in 500 against a cost of 30,
        # so all three invoices are raised on it.
        cust = customer(
            "Ashcombe", behaviour=PaymentBehaviour.DEFAULTER, cost_to_chase=30.0
        )
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 1_000.0),
            debt("INV-3", cust, 60.0, chases_sent=2),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        assert plan.calls_needed == 1
        assert {e.debt.invoice_number for e in plan.worth_chasing} == {
            "INV-1",
            "INV-2",
            "INV-3",
        }

    def test_an_invoice_worth_nothing_on_its_own_rides_along_with_a_call_being_made(self):
        # Pelham is rung anyway for the other invoice, and one call
        # covers every invoice the customer owes.
        cust = customer("A", behaviour=PaymentBehaviour.DEFAULTER)
        debts = [
            debt("INV-1", cust, 3_000.0, chases_sent=0),
            debt("INV-2", cust, 60.0, chases_sent=2),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.calls_needed == 1
        assert {e.debt.invoice_number for e in plan.worth_chasing} == {
            "INV-1",
            "INV-2",
        }


class TestTheAccounting:
    def test_every_debt_is_either_chased_or_skipped(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("A"), 500.0),
            debt("INV-3", customer("B"), 4.50),
            debt("INV-4", customer("C"), 1_000.0, dispute_status=DisputeStatus.DISPUTED),
            debt("INV-5", customer("D"), 1_000.0, days=3),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        chased = {e.debt.invoice_number for e in plan.worth_chasing}
        skipped = {d.invoice_number for d, _ in plan.skipped}

        assert chased | skipped == {d.invoice_number for d in debts}
        assert not (chased & skipped)

    def test_the_outstanding_is_everything_that_is_owed(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 500.0),
            debt("INV-3", customer("C"), 4.50),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.total_outstanding == sum(d.amount for d in debts)

    def test_the_expected_recovery_is_the_money_the_plan_expects(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 2_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.total_expected_recovery == pytest.approx(800.0 + 1_600.0)


class TestTheRecoveryRate:
    """Which money the recovery rate is measured against.

    The expected recovery is earned on the money the plan chases. It
    is compared against the money the plan chases. Comparing it
    against the whole book instead reads as though the calls were
    landing far worse than they are.
    """

    def test_the_rate_on_the_chased_money_uses_the_chased_money(self):
        # 1,000 chased at 80 per cent is 800 expected, and 1,000 is
        # what is being chased. There is nothing else in the book, so
        # the two denominators agree -- which is exactly what makes
        # this fixture useless for telling the two apart.
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0)], policy=POLICY, as_of=AS_OF
        )
        assert plan.chased_outstanding == 1_000.0
        assert plan.recovery_rate_on_chased == pytest.approx(0.80)

    def test_the_rate_on_the_chased_money_is_not_the_rate_on_the_whole_book(self):
        # Two debts: 1,000 chased at 80 per cent, and 9,000 that is
        # too old to chase and will never be collected. The expected
        # recovery is 800.
        #
        #   800 / 1,000 (chased)   = 80%
        #   800 / 10,000 (whole book) = 8%
        #
        # The plan chases 1,000 and expects 800 of it, which is 80%
        # of what it goes after. Measured against the whole book it
        # reads 8%, and the merchant concludes their calls are landing
        # one time in ten when they are landing four times in five.
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 9_000.0, days=400),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        assert plan.chased_outstanding == 1_000.0
        assert plan.total_outstanding == 10_000.0
        assert plan.total_expected_recovery == pytest.approx(800.0)

        assert plan.recovery_rate_on_chased == pytest.approx(0.80)
        assert plan.recovery_rate_on_book == pytest.approx(0.08)
        # And the two are not the same number, which is the whole
        # point of the fix.
        assert plan.recovery_rate_on_chased != pytest.approx(
            plan.recovery_rate_on_book
        )

    def test_the_rate_on_the_whole_book_is_the_ceiling_on_the_whole_effort(self):
        # The whole-book rate cannot exceed the rate on the chased
        # money, because the book is bigger and the same expected
        # recovery is being divided by more.
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 9_000.0, days=400),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.recovery_rate_on_book <= plan.recovery_rate_on_chased

    def test_a_plan_with_nothing_chased_has_no_recovery_rate(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0, days=400)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert plan.worth_chasing == []
        assert plan.recovery_rate_on_chased == 0.0
        assert plan.recovery_rate_on_book == 0.0

    def test_an_empty_plan_has_no_recovery_rate(self):
        plan = build_plan([], policy=POLICY, as_of=AS_OF)
        assert plan.recovery_rate_on_chased == 0.0
        assert plan.recovery_rate_on_book == 0.0

    def test_the_chased_outstanding_excludes_the_money_not_being_chased(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 9_000.0, days=400),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert plan.chased_outstanding == 1_000.0
        assert plan.total_outstanding == 10_000.0

    def test_the_two_rates_tell_the_two_questions_apart(self):
        # The rate on the chased money is the quality of the calls.
        # The rate on the book is how much of the debt problem the
        # plan solves. A merchant with a lot of dead debt has a low
        # book rate and a perfectly good chase rate, and the two
        # numbers have to be able to say so.
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 9_000.0, days=400),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        # One call, 800 expected, 5 of cost.
        assert plan.calls_needed == 1
        assert plan.recovery_rate_on_chased == pytest.approx(0.80)
        # And the book is mostly money nobody is chasing.
        assert plan.recovery_rate_on_book < 0.10


class TestGrouping:
    def test_a_customer_appears_once_with_all_their_invoices(self):
        cust = customer("A")
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
            debt("INV-3", customer("B"), 500.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        rows = group_by_customer(plan, AS_OF)
        assert len(rows) == 2

        a = next(r for r in rows if r.name == "A")
        assert a.invoice_count == 2
        assert a.outstanding == 3_000.0
        assert a.expected_recovery == pytest.approx(2_400.0)

    def test_the_rows_come_out_in_the_plan_s_order(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 5_000.0),
            debt("INV-3", customer("C"), 3_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        rows = group_by_customer(plan, AS_OF)
        assert [r.name for r in rows] == [c.name for c in plan.calls]


class TestEstimate:
    def test_an_estimate_is_worth_what_the_debt_will_bring_in(self):
        d = debt("INV-1", customer("A"), 1_000.0)
        result = estimate(d, AS_OF, POLICY)
        assert result.recovery_rate == pytest.approx(0.80)
        assert result.expected_recovery == pytest.approx(800.0)
        assert result.net_value == pytest.approx(795.0)
