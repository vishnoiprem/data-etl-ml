"""The engine: what went out, what was owed, and what differs."""

from datetime import date, timedelta

import pytest

from audit import (
    AuditPolicy,
    MatchStatus,
    Payment,
    PaymentMethod,
    Supplier,
    SupplierInvoice,
    audit,
    early_payment_opportunities,
    find_duplicates,
)

AS_OF = date(2026, 11, 30)

POLICY = AuditPolicy(
    minimum_amount=50.0,
    write_off_days=180,
    duplicate_tolerance=0.01,
    duplicate_window_days=3,
    cost_of_cash=0.10,
)


def decisions_for(invoices, policy=None, as_of=None):
    """The live decisions for a set of invoices.

    The engine returns the decisions and the offers that have closed.
    Most of these tests are about the decisions, so this helper
    reaches in for them and leaves the closed offers to the tests
    that care about them.
    """
    return early_payment_opportunities(
        invoices, policy or POLICY, as_of or AS_OF
    ).decisions


def supplier(name: str = "Northgate Timber", **kwargs) -> Supplier:
    defaults = {
        "name": name,
        "annual_spend": 100_000.0,
        "account_code": "NT-4412",
        "duplicate_risk": 0.0,
    }
    defaults.update(kwargs)
    return Supplier(**defaults)


def invoice(
    number: str,
    sup: Supplier,
    amount: float,
    due_days: int = 10,
    **kwargs,
) -> SupplierInvoice:
    defaults = {
        "number": number,
        "supplier": sup,
        "amount": amount,
        "issued_on": AS_OF - timedelta(days=due_days + 20),
        "due_on": AS_OF - timedelta(days=due_days),
    }
    defaults.update(kwargs)
    return SupplierInvoice(**defaults)


def payment(
    reference: str,
    sup: Supplier,
    amount: float,
    paid_days: int = 5,
    **kwargs,
) -> Payment:
    defaults = {
        "reference": reference,
        "supplier": sup,
        "amount": amount,
        "paid_on": AS_OF - timedelta(days=paid_days),
        "method": PaymentMethod.BANK_TRANSFER,
        "invoice_number": "",
        "payment_run": "",
    }
    defaults.update(kwargs)
    return Payment(**defaults)


class TestMatching:
    def test_a_referenced_payment_matched_to_its_invoice(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert len(result.matches) == 1
        assert result.matches[0].status is MatchStatus.MATCHED
        assert result.unpaid == []
        assert result.unmatched_payments == []

    def test_a_payment_without_a_reference_matched_on_the_amount(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert len(result.matches) == 1
        assert result.matches[0].status is MatchStatus.MATCHED

    def test_a_payment_is_not_matched_to_another_suppliers_invoice(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [invoice("SUP-1", harbour, 1_000.0)],
            [payment("PMT-1", northgate, 1_000.0)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches == []
        assert result.unpaid[0].number == "SUP-1"
        assert result.unmatched_payments[0].reference == "PMT-1"

    def test_a_reference_naming_another_suppliers_invoice_does_not_match(self):
        # The reference names SUP-1, but SUP-1 belongs to Harbour and
        # the payment went to Northgate. The claim does not hold
        # because the supplier does not agree.
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [invoice("SUP-1", harbour, 1_000.0)],
            [payment("PMT-1", northgate, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches == []
        assert result.unmatched_payments[0].reference == "PMT-1"


class TestDuplicates:
    def test_the_same_invoice_paid_twice_is_a_duplicate(self):
        sup = supplier()
        payments = [
            payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
            payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
        ]
        findings = find_duplicates(payments, POLICY)
        assert len(findings) == 1
        assert findings[0].kind == "duplicate payment"
        assert findings[0].amount == 1_000.0

    def test_two_bills_for_the_same_amount_fortnight_apart_are_not_a_duplicate(self):
        sup = supplier()
        payments = [
            payment("PMT-1", sup, 900.0, paid_days=12),
            payment("PMT-2", sup, 900.0, paid_days=1),
        ]
        assert find_duplicates(payments, POLICY) == []

    def test_two_payments_to_different_suppliers_are_not_a_duplicate(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        payments = [
            payment("PMT-1", northgate, 1_000.0, paid_days=5),
            payment("PMT-2", harbour, 1_000.0, paid_days=4),
        ]
        assert find_duplicates(payments, POLICY) == []

    def test_two_payments_to_the_same_supplier_further_apart_are_not_a_duplicate(self):
        sup = supplier()
        payments = [
            payment("PMT-1", sup, 1_000.0, paid_days=20),
            payment("PMT-2", sup, 1_000.0, paid_days=2),
        ]
        assert find_duplicates(payments, POLICY) == []

    def test_a_duplicate_is_not_matched_to_two_invoices(self):
        # A duplicate pair must not be matched to two different
        # invoices, or one duplicate becomes two short payments and
        # the merchant is chased for money they have been given twice.
        #
        # Both payments quote SUP-1, so the pair is a duplicate of
        # SUP-1 and nothing else. SUP-2 is a different invoice that
        # nobody paid, and it is reported as unpaid.
        sup = supplier()
        result = audit(
            [
                invoice("SUP-1", sup, 1_000.0),
                invoice("SUP-2", sup, 1_000.0),
            ],
            [
                payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.breaks == []
        assert [f.kind for f in result.findings] == [
            "duplicate payment",
            "unpaid invoice",
        ]
        assert [i.number for i in result.unpaid] == ["SUP-2"]

    def test_a_duplicated_invoice_is_not_reported_as_unpaid(self):
        # An invoice that was paid twice was paid. Reporting it as
        # unpaid says the merchant still owes the supplier, and a
        # merchant who believes their own report will pay it a third
        # time.
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [
                payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.unpaid == []
        assert [f.kind for f in result.findings] == ["duplicate payment"]


class TestBreaks:
    def test_too_much_going_out_is_an_overpayment(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 640.75)],
            [payment("PMT-1", sup, 700.00, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches[0].status is MatchStatus.OVERPAID
        assert result.total_overpaid == pytest.approx(59.25)

    def test_too_little_going_out_is_a_short_payment(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 3_200.00)],
            [payment("PMT-1", sup, 2_600.00, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches[0].status is MatchStatus.SHORT
        assert result.total_short == pytest.approx(600.00)

    def test_a_penny_within_the_tolerance_is_not_a_break(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.00)],
            [payment("PMT-1", sup, 1_000.005, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.breaks == []


class TestWhatIsLeftOver:
    def test_an_invoice_with_no_payment_is_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.00)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert [i.number for i in result.unpaid] == ["SUP-1"]
        assert result.total_unpaid == 855.00

    def test_a_payment_with_no_invoice_is_unmatched(self):
        sup = supplier()
        result = audit(
            [],
            [payment("PMT-1", sup, 425.00)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert [p.reference for p in result.unmatched_payments] == ["PMT-1"]

    def test_a_disputed_invoice_is_not_reported_as_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_450.00, disputed=True)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.unpaid == []

    def test_an_invoice_too_old_to_chase_is_not_reported_as_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 4_600.00, due_days=200)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.unpaid == []


class TestTheTotals:
    def test_the_invoiced_total_counts_the_whole_book(self):
        # The duplicates, the disputes and the write-offs are all in
        # the book, and the book is what was invoiced.
        sup = supplier()
        result = audit(
            [
                invoice("SUP-1", sup, 1_000.0),
                invoice("SUP-2", sup, 2_500.0, disputed=True),
                invoice("SUP-3", sup, 4_600.0, due_days=200),
            ],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.total_invoiced == 8_100.0

    def test_the_paid_total_counts_every_payment_that_went_out(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [
                payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.total_paid == 2_000.0

    def test_every_invoice_is_accounted_for_exactly_once(self):
        sup = supplier()
        other = supplier("Harbour Metals")
        invoices = [
            invoice("SUP-1", sup, 1_000.0),
            invoice("SUP-2", sup, 2_000.0),
            invoice("SUP-3", sup, 3_000.0, disputed=True),
            invoice("SUP-4", sup, 4_000.0, due_days=200),
        ]
        payments = [
            payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
            payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            payment("PMT-3", other, 500.0, paid_days=2),
        ]
        result = audit(invoices, payments, policy=POLICY, as_of=AS_OF)

        matched = {m.invoice.number for m in result.matches}
        unpaid = {i.number for i in result.unpaid}
        duplicated = {
            p.invoice_number
            for f in result.findings
            if f.kind == "duplicate payment"
            for p in f.payments
            if p.invoice_number
        }

        assert matched | unpaid | duplicated | {"SUP-3", "SUP-4"} == {
            i.number for i in invoices
        }


class TestRecoverability:
    def test_a_card_duplicate_can_be_reversed(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 12_450.0)],
            [
                payment(
                    "PMT-1",
                    sup,
                    12_450.0,
                    paid_days=5,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    sup,
                    12_450.0,
                    paid_days=4,
                    invoice_number="SUP-1",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.recoverable == 12_450.0
        assert result.unrecoverable == 0.0

    def test_a_bank_transfer_duplicate_cannot_be_reversed(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 6_800.0)],
            [
                payment("PMT-1", sup, 6_800.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 6_800.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.recoverable == 0.0
        assert result.unrecoverable == 6_800.0


class TestTheOrder:
    def test_the_most_money_is_first(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [
                invoice("SUP-1", northgate, 500.0),
                invoice("SUP-2", harbour, 5_000.0),
            ],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.findings[0].amount == 5_000.0

    def test_a_reversible_duplicate_is_before_one_that_cannot_be_reversed(self):
        # Both are the same amount, but only one of them can be got
        # back, and that is the one worth a phone call today.
        #
        # The card duplicate is paid EARLIER and so is found first by
        # the duplicate search, which means it cannot be first in the
        # findings because it was found first. If the reversibility is
        # not what puts it at the top, this test fails.
        whitlock = supplier("Whitlock Fixings")
        corrigan = supplier("Corrigan Engineering")
        result = audit(
            [
                invoice("SUP-1", whitlock, 6_800.0),
                invoice("SUP-2", corrigan, 6_800.0),
            ],
            [
                payment("PMT-3", corrigan, 6_800.0, paid_days=5, invoice_number="SUP-2"),
                payment("PMT-4", corrigan, 6_800.0, paid_days=4, invoice_number="SUP-2"),
                payment(
                    "PMT-1",
                    whitlock,
                    6_800.0,
                    paid_days=3,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    whitlock,
                    6_800.0,
                    paid_days=2,
                    invoice_number="SUP-1",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        duplicates = [f for f in result.findings if f.kind == "duplicate payment"]
        assert duplicates[0].payments[0].method is PaymentMethod.CARD
        assert duplicates[1].payments[0].method is PaymentMethod.BANK_TRANSFER

    def test_a_finding_below_the_threshold_is_last(self):
        # The small finding is worth MORE than the large one only if
        # you read the numbers wrongly: 5,000.00 of duplicated money
        # is the one worth chasing, and the 20.00 is not worth the
        # phone call.
        #
        # The 20.00 is a CARD payment and the 5,000.00 is a bank
        # transfer, so the two orderings disagree: by reversibility
        # the 20.00 would come first. Only the threshold puts the
        # 5,000.00 at the top, so if the threshold is not applied this
        # test fails.
        big = supplier("Marchmont Contracts")
        small = supplier("Whitlock Fixings")
        result = audit(
            [
                invoice("SUP-1", big, 5_000.0),
                invoice("SUP-2", small, 20.0),
            ],
            [
                payment("PMT-1", big, 5_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", big, 5_000.0, paid_days=4, invoice_number="SUP-1"),
                payment(
                    "PMT-3",
                    small,
                    20.0,
                    paid_days=3,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-2",
                ),
                payment(
                    "PMT-4",
                    small,
                    20.0,
                    paid_days=2,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-2",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.findings[0].amount == 5_000.0
        assert result.findings[-1].amount == 20.0


class TestTheEarlyPaymentDecision:
    """Whether an invoice is worth paying early.

    These tests are the guard for a defect found by reading the
    source: the policy carried a cost of cash and every invoice
    carried the terms of an early payment discount, and no code read
    either of them. The docstring on the discount said "paying early
    is worth doing only if the discount beats the cost of the cash",
    which is a rule nobody was applying.

    The comparison is the whole point, so most of these fixtures
    change one number and leave the rest alone. An invoice is worth
    paying early when the discount beats the cost of holding the
    cash for the days the discount saves.
    """

    def _an_invoice_with(
        self,
        amount: float = 10_000.0,
        discount: float = 0.02,
        days_early: int = 30,
        **kwargs,
    ) -> SupplierInvoice:
        """An invoice with an early payment offer on it.

        The offer is the only thing this fixture sets. Everything
        else about the invoice -- who it is from, when it was
        issued, how much it is for -- is the same every time, so the
        only thing that can move the decision is the number the
        fixture changes.

        The invoice falls due in a hundred and twenty days, which
        leaves room for any window this fixture uses. A window that
        reached past the due date would close the offer, and the
        tests that need a closed offer ask for one by name.
        """
        defaults = {
            "number": "SUP-3001",
            "supplier": supplier(),
            "amount": amount,
            "issued_on": AS_OF - timedelta(days=20),
            "due_on": AS_OF + timedelta(days=120),
            "early_payment_discount": discount,
            "early_payment_days": days_early,
        }
        defaults.update(kwargs)
        return SupplierInvoice(**defaults)

    def test_a_discount_that_beats_the_cost_of_cash_is_worth_taking(self):
        """2% for thirty days, against cash costing 10% a year.

        Thirty days of cash at ten percent a year is 0.82% of the
        invoice. The discount is 2%, so it is worth 1.18% of the
        invoice and the answer is yes.
        """
        decision = decisions_for(
            [self._an_invoice_with()], POLICY, AS_OF
        )[0]

        assert decision.is_worth_it
        assert decision.net > 0

    def test_the_discount_is_the_invoice_times_the_discount_rate(self):
        """The saving is a share of the invoice, not a fixed amount."""
        decision = decisions_for(
            [self._an_invoice_with(amount=10_000.0, discount=0.02)],
            POLICY,
            AS_OF,
        )[0]

        assert decision.discount == 200.00

    def test_the_cost_is_the_cash_for_the_days_the_discount_saves(self):
        """Thirty days of cash at ten percent a year on ten thousand.

        Ten thousand at ten percent for a year is a thousand, and
        thirty days of that is 82.19.
        """
        decision = decisions_for(
            [self._an_invoice_with(amount=10_000.0, days_early=30)],
            POLICY,
            AS_OF,
        )[0]

        assert decision.cost_of_early == pytest.approx(82.19, abs=0.01)

    def test_a_discount_that_does_not_beat_the_cost_of_cash_is_not_worth_taking(self):
        """Two percent for ninety days does not pay for itself.

        Ninety days of cash at ten percent a year is 2.47% of the
        invoice, and the discount is 2%. The merchant is paying 0.47%
        of the invoice to be paid early.
        """
        decision = decisions_for(
            [self._an_invoice_with(discount=0.02, days_early=90)],
            POLICY,
            AS_OF,
        )[0]

        assert not decision.is_worth_it
        assert decision.net < 0

    def test_the_cost_of_cash_is_read_from_the_policy(self):
        """The merchant's own cost of cash decides the answer.

        The cost of cash was a policy setting nobody read. The same
        invoice, the same discount and the same window is worth
        taking at a cheap cost of cash and not worth taking at an
        expensive one.
        """
        # A 2% discount for thirty days breaks even at a cost of
        # cash of 2% * 365 / 30, which is 24.3% a year. So a cheap
        # cost of cash takes it and an expensive one does not.
        cheap = AuditPolicy(cost_of_cash=0.01)
        dear = AuditPolicy(cost_of_cash=0.30)

        cheap_decision = decisions_for(
            [self._an_invoice_with(discount=0.02, days_early=30)], cheap, AS_OF
        )[0]
        dear_decision = decisions_for(
            [self._an_invoice_with(discount=0.02, days_early=30)], dear, AS_OF
        )[0]

        assert cheap_decision.is_worth_it
        assert not dear_decision.is_worth_it

    def test_a_dearer_cost_of_cash_makes_the_same_offer_worse(self):
        """The net has to move with the cost of cash, not just the verdict."""
        cheap = AuditPolicy(cost_of_cash=0.01)
        dear = AuditPolicy(cost_of_cash=0.30)

        cheap_decision = decisions_for(
            [self._an_invoice_with()], cheap, AS_OF
        )[0]
        dear_decision = decisions_for(
            [self._an_invoice_with()], dear, AS_OF
        )[0]

        assert cheap_decision.cost_of_early < dear_decision.cost_of_early
        assert cheap_decision.net > dear_decision.net

    def test_the_early_payment_days_are_read_from_the_invoice(self):
        """The window is the supplier's, and it decides the cost.

        A discount for paying 90 days early ties the cash up for
        three times as long as one for paying 30 days early, so it
        has to cost three times as much.
        """
        thirty = decisions_for(
            [self._an_invoice_with(days_early=30)], POLICY, AS_OF
        )[0]
        ninety = decisions_for(
            [self._an_invoice_with(days_early=90)], POLICY, AS_OF
        )[0]

        assert thirty.days_early == 30
        assert ninety.days_early == 90
        assert ninety.cost_of_early == pytest.approx(
            thirty.cost_of_early * 3, abs=0.01
        )

    def test_an_invoice_with_no_offer_has_no_decision(self):
        """Nothing to decide, so nothing is decided."""
        decisions = decisions_for(
            [self._an_invoice_with(discount=0.0)], POLICY, AS_OF
        )

        assert decisions == []

    def test_an_offer_of_no_days_is_not_an_early_payment(self):
        """A discount for paying on the due date is not an early payment."""
        decisions = decisions_for(
            [self._an_invoice_with(days_early=0)], POLICY, AS_OF
        )

        assert decisions == []

    def test_a_disputed_invoice_is_not_offered_early(self):
        """The merchant is not going to pay it, so it is not a decision."""
        decisions = decisions_for(
            [self._an_invoice_with(disputed=True)], POLICY, AS_OF
        )

        assert decisions == []

    def test_an_invoice_written_off_is_not_offered_early(self):
        """An invoice too old to chase is not worth paying early."""
        old = self._an_invoice_with(due_on=AS_OF - timedelta(days=200))
        decisions = decisions_for([old], POLICY, AS_OF)

        assert decisions == []

    def test_the_decisions_are_ordered_worth_taking_first(self):
        """The ones worth acting on come first.

        The invoice numbers run the other way on purpose. The one
        worth taking is the higher number and the one to leave is
        the lower, so a list sorted by number comes out in the
        opposite order to a list sorted by what the decision is
        worth. The test therefore fails if the list is sorted by
        anything except the net.
        """
        good = self._an_invoice_with(
            number="SUP-9002", discount=0.02, days_early=30
        )
        bad = self._an_invoice_with(
            number="SUP-9001", discount=0.02, days_early=90
        )

        decisions = decisions_for([bad, good], POLICY, AS_OF)

        assert decisions[0].invoice.number == "SUP-9002"
        assert decisions[0].is_worth_it
        assert decisions[1].invoice.number == "SUP-9001"
        assert not decisions[1].is_worth_it

    def test_the_size_of_the_invoice_does_not_change_the_verdict(self):
        """The discount and the cost both scale with the invoice.

        They cancel, so a big invoice and a small one with the same
        terms get the same answer. This is worth knowing because it
        means a merchant can tell whether an offer is worth taking
        without doing the arithmetic on every invoice.
        """
        small = decisions_for(
            [self._an_invoice_with(amount=100.0)], POLICY, AS_OF
        )[0]
        large = decisions_for(
            [self._an_invoice_with(amount=1_000_000.0)], POLICY, AS_OF
        )[0]

        assert small.is_worth_it == large.is_worth_it
        assert large.net > small.net

    def test_an_offer_that_has_closed_is_not_a_decision(self):
        """A window that reaches past the due date cannot be taken.

        The supplier offers a discount for paying thirty days early.
        The invoice falls due in five days. There is no day on which
        the merchant can pay thirty days early, so the offer is
        gone, and a report that says "take it" is telling the
        merchant to do something it cannot do.
        """
        closed = self._an_invoice_with(
            discount=0.02, days_early=30, due_on=AS_OF + timedelta(days=5)
        )

        decisions = decisions_for([closed], POLICY, AS_OF)

        assert decisions == []

    def test_an_offer_that_closed_before_the_invoice_was_issued_is_not_a_decision(self):
        """A window longer than the invoice's life is not an offer.

        The supplier offers a discount for paying ninety days early
        and the invoice was issued ten days ago and falls due in
        eighty. The last day to pay early was the day the invoice
        arrived, and the merchant paid on the day it received it.
        There is nothing left to decide.
        """
        impossible = self._an_invoice_with(
            discount=0.02,
            days_early=90,
            issued_on=AS_OF - timedelta(days=10),
            due_on=AS_OF + timedelta(days=80),
        )

        decisions = decisions_for([impossible], POLICY, AS_OF)

        assert decisions == []

    def test_an_overdue_invoice_is_not_offered_an_early_payment(self):
        """The discount was for paying early, and it is already late."""
        overdue = self._an_invoice_with(
            discount=0.02, days_early=30, due_on=AS_OF - timedelta(days=2)
        )

        decisions = decisions_for([overdue], POLICY, AS_OF)

        assert decisions == []

    def test_an_offer_that_is_still_open_is_a_decision(self):
        """One day of window is enough.

        The offer closes the day the merchant can no longer pay
        early enough, so the last day itself is still good. The
        fixture is due in thirty-one days and the window is thirty,
        so the last day to pay early is tomorrow.
        """
        barely_open = self._an_invoice_with(
            discount=0.02, days_early=30, due_on=AS_OF + timedelta(days=31)
        )

        decisions = decisions_for([barely_open], POLICY, AS_OF)

        assert len(decisions) == 1
        assert decisions[0].is_worth_it

    def test_the_window_is_the_days_the_cash_is_tied_up(self):
        """The cost is charged over the days the offer saves.

        The merchant pays thirty days early, so the cash is out for
        thirty days and the cost of the cash is charged over thirty
        days. The number of days on the decision is the window, not
        the distance from today to the due date.
        """
        decision = decisions_for(
            [self._an_invoice_with(discount=0.02, days_early=30)], POLICY, AS_OF
        )[0]

        assert decision.days_early == 30
        assert decision.cost_of_early == pytest.approx(
            10_000.0 * 0.10 * (30 / 365), abs=0.01
        )

    def test_the_net_is_the_discount_less_the_cost(self):
        """The two numbers have to add up to the third."""
        decision = decisions_for(
            [self._an_invoice_with()], POLICY, AS_OF
        )[0]

        assert decision.net == pytest.approx(
            decision.discount - decision.cost_of_early, abs=0.001
        )


class TestTheClosedOffers:
    """The offers the merchant can no longer take.

    A closed offer is not a decision, but it is something the
    merchant was sent. The result carries them so that the report
    can say the offer has gone, rather than leaving the merchant
    wondering where it went.
    """

    def _a_closed_offer(self, number: str = "SUP-4001", **kwargs):
        """An invoice whose early payment offer has already closed."""
        defaults = {
            "number": number,
            "supplier": supplier(),
            "amount": 10_000.0,
            "issued_on": AS_OF - timedelta(days=25),
            "due_on": AS_OF + timedelta(days=5),
            "early_payment_discount": 0.02,
            "early_payment_days": 40,
        }
        defaults.update(kwargs)
        return SupplierInvoice(**defaults)

    def test_a_closed_offer_is_kept(self):
        """The offer is gone but it was sent, so it is carried."""
        result = early_payment_opportunities([self._a_closed_offer()], POLICY, AS_OF)

        assert len(result.closed) == 1
        assert result.closed[0].invoice.number == "SUP-4001"

    def test_a_closed_offer_says_what_it_was_worth(self):
        """The merchant has to know what it missed."""
        result = early_payment_opportunities([self._a_closed_offer()], POLICY, AS_OF)

        assert result.closed[0].discount == 200.00

    def test_a_closed_offer_says_when_it_closed(self):
        """The last day to pay early is the day it closed."""
        result = early_payment_opportunities([self._a_closed_offer()], POLICY, AS_OF)

        assert result.closed[0].closed_on == AS_OF + timedelta(days=5) - timedelta(
            days=40
        )

    def test_a_closed_offer_is_not_a_decision(self):
        """The two lists do not overlap."""
        result = early_payment_opportunities([self._a_closed_offer()], POLICY, AS_OF)

        assert result.decisions == []

    def test_a_live_offer_is_not_a_closed_offer(self):
        """Only the ones that have gone are listed as gone."""
        live = self._a_closed_offer(
            number="SUP-4002", due_on=AS_OF + timedelta(days=120)
        )
        result = early_payment_opportunities([live], POLICY, AS_OF)

        assert result.closed == []
        assert len(result.decisions) == 1

    def test_the_two_lists_are_kept_apart(self):
        """A book with one of each sorts into both lists."""
        live = self._a_closed_offer(
            number="SUP-4002", due_on=AS_OF + timedelta(days=120)
        )
        result = early_payment_opportunities(
            [self._a_closed_offer(), live], POLICY, AS_OF
        )

        assert [d.invoice.number for d in result.decisions] == ["SUP-4002"]
        assert [o.invoice.number for o in result.closed] == ["SUP-4001"]

    def test_the_closed_offers_are_ordered_by_when_they_closed(self):
        """The oldest closure first.

        The invoice numbers run the other way on purpose. The offer
        that closed first is the higher number, so a list sorted by
        number comes out in the opposite order to a list sorted by
        the day the offer closed.
        """
        closed_first = self._a_closed_offer(
            number="SUP-4102",
            due_on=AS_OF + timedelta(days=5),
            early_payment_days=50,
        )
        closed_second = self._a_closed_offer(
            number="SUP-4101",
            due_on=AS_OF + timedelta(days=5),
            early_payment_days=20,
        )
        result = early_payment_opportunities(
            [closed_second, closed_first], POLICY, AS_OF
        )

        assert [o.invoice.number for o in result.closed] == [
            "SUP-4102",
            "SUP-4101",
        ]

    def test_the_worth_taking_list_is_a_view_on_the_decisions(self):
        """The result answers the question the report asks."""
        good = self._a_closed_offer(
            number="SUP-4002",
            due_on=AS_OF + timedelta(days=120),
            early_payment_days=30,
        )
        bad = self._a_closed_offer(
            number="SUP-4003",
            due_on=AS_OF + timedelta(days=120),
            early_payment_days=90,
        )
        result = early_payment_opportunities([good, bad], POLICY, AS_OF)

        assert [d.invoice.number for d in result.worth_taking] == ["SUP-4002"]
        assert [d.invoice.number for d in result.not_worth_taking] == ["SUP-4003"]
