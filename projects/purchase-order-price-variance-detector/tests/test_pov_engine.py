"""The judgement: what the business agreed to pay, what it paid, and
what the difference is worth.

These tests pin the rules the engine applies, and each one of them
pins a rule that was once broken. A test that cannot fail on the
broken code is not guarding anything, so every rule here has a revert
in `check_pov_regressions.py` that puts the old behaviour back and
checks the suite goes red.
"""

import pytest

from pov import (
    ContractLine,
    Policy,
    PurchaseOrder,
    VarianceKind,
    Verdict,
    analyse,
    book,
)

POLICY = Policy(
    material_amount=250.0,
    recovery_rate=0.85,
    unpriced_tolerance=0.10,
)

BOLTS = ContractLine(
    part="M12 bolt",
    quantity=1_200.0,
    unit_price=2.40,
    supplier="fastenworks",
)

BOLTS_BREAK = ContractLine(
    part="M12 bolt",
    quantity=5_000.0,
    unit_price=2.10,
    supplier="fastenworks",
)

PIPE = ContractLine(
    part="copper pipe",
    quantity=1_000.0,
    unit_price=6.50,
    supplier="metalsco",
)

PIPE_BREAK = ContractLine(
    part="copper pipe",
    quantity=4_000.0,
    unit_price=5.80,
    supplier="metalsco",
)


def an_order(**overrides) -> PurchaseOrder:
    """An order that was overcharged, unless overridden."""
    fields = {
        "reference": "PO-4417",
        "part": "M12 bolt",
        "supplier": "fastenworks",
        "quantity": 2_000.0,
        "charged_unit_price": 2.75,
        "contract": BOLTS,
    }
    fields.update(overrides)
    return PurchaseOrder(**fields)


class TestTheAgreedPrice:
    """What the business agreed to pay."""

    def test_the_agreed_price_is_the_contract_price(self):
        verdict = analyse(an_order(), POLICY)
        assert verdict.agreed_unit_price == pytest.approx(2.40)

    def test_a_quantity_break_applies_when_the_order_reaches_it(self):
        verdict = analyse(
            an_order(quantity=5_000.0, charged_unit_price=2.10),
            POLICY,
            breaks=(BOLTS_BREAK,),
        )
        assert verdict.agreed_unit_price == pytest.approx(2.10)

    def test_a_break_below_the_order_does_not_apply(self):
        verdict = analyse(
            an_order(quantity=1_000.0, charged_unit_price=2.40),
            POLICY,
            breaks=(BOLTS_BREAK,),
        )
        assert verdict.agreed_unit_price == pytest.approx(2.40)

    def test_a_break_belongs_to_its_own_part(self):
        # The break for one part was applied to another, and the tool
        # reported the business as overcharged by a number that had
        # nothing to do with the order.
        verdict = analyse(
            an_order(
                part="copper pipe",
                supplier="metalsco",
                quantity=6_000.0,
                charged_unit_price=6.50,
                contract=PIPE,
            ),
            POLICY,
            breaks=(BOLTS_BREAK, PIPE_BREAK),
        )
        assert verdict.agreed_unit_price == pytest.approx(5.80)

    def test_a_break_belongs_to_its_own_supplier(self):
        other = ContractLine(
            part="M12 bolt",
            quantity=5_000.0,
            unit_price=1.00,
            supplier="someone-else",
        )
        verdict = analyse(
            an_order(quantity=5_000.0, charged_unit_price=2.10),
            POLICY,
            breaks=(other,),
        )
        assert verdict.agreed_unit_price == pytest.approx(2.40)

    def test_an_order_below_the_contracted_quantity_uses_the_contract_price(self):
        # The business negotiated a price and then bought less of it.
        # The volume discount was not earned, but the price was not
        # renegotiated either.
        verdict = analyse(
            an_order(quantity=800.0, charged_unit_price=2.40),
            POLICY,
        )
        assert verdict.agreed_unit_price == pytest.approx(2.40)


class TestTheVariance:
    """The difference between the agreed and the charged price."""

    def test_an_overcharge_is_a_positive_variance(self):
        verdict = analyse(an_order(), POLICY)
        assert verdict.kind is VarianceKind.OVERPAY
        assert verdict.unit_variance == pytest.approx(0.35)

    def test_the_variance_is_the_unit_variance_times_the_quantity(self):
        verdict = analyse(an_order(), POLICY)
        assert verdict.total_variance == pytest.approx(0.35 * 2_000.0)

    def test_the_same_price_is_no_variance(self):
        verdict = analyse(an_order(charged_unit_price=2.40), POLICY)
        assert verdict.kind is VarianceKind.NONE
        assert verdict.total_variance == pytest.approx(0.0)

    def test_an_undercharge_is_a_negative_variance(self):
        verdict = analyse(an_order(charged_unit_price=2.30), POLICY)
        assert verdict.kind is VarianceKind.UNDERPAY
        assert verdict.total_variance == pytest.approx(-0.10 * 2_000.0)

    def test_an_order_with_no_contract_has_no_variance(self):
        verdict = analyse(an_order(contract=None), POLICY)
        assert verdict.kind is VarianceKind.UNPRICED
        assert verdict.agreed_unit_price is None
        assert verdict.unit_variance is None
        assert verdict.total_variance is None


class TestTheRecovery:
    """What the business expects to get back."""

    def test_the_recoverable_is_the_overpayment_times_the_recovery_rate(self):
        verdict = analyse(an_order(), POLICY)
        assert verdict.recoverable == pytest.approx(700.0 * 0.85)

    def test_a_full_recovery_rate_collects_the_whole_overpayment(self):
        verdict = analyse(an_order(), Policy(recovery_rate=1.0))
        assert verdict.recoverable == pytest.approx(700.0)

    def test_an_undercharge_is_not_money_the_business_can_get(self):
        # The business was not charged the difference. The invoice is
        # wrong, and that is a different thing from money.
        verdict = analyse(an_order(charged_unit_price=2.30), POLICY)
        assert verdict.recoverable == pytest.approx(0.0)

    def test_an_order_with_no_contract_is_not_money_the_business_can_get(self):
        verdict = analyse(an_order(contract=None), POLICY)
        assert verdict.recoverable == pytest.approx(0.0)


class TestTheUndelivered:
    """Units that were invoiced but never arrived."""

    def test_a_complete_delivery_has_nothing_undelivered(self):
        verdict = analyse(an_order(delivered_quantity=2_000.0), POLICY)
        assert verdict.undelivered_quantity == pytest.approx(0.0)
        assert verdict.undelivered_value == pytest.approx(0.0)

    def test_units_that_never_arrived_are_counted(self):
        verdict = analyse(an_order(delivered_quantity=1_950.0), POLICY)
        assert verdict.undelivered_quantity == pytest.approx(50.0)
        assert verdict.undelivered_value == pytest.approx(50.0 * 2.75)

    def test_goods_that_never_arrived_are_money_the_business_can_get_back(self):
        # The price was the agreed price and the goods still did not
        # arrive. The price being right does not make the invoice
        # right.
        verdict = analyse(
            an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),
            POLICY,
        )
        assert verdict.recoverable == pytest.approx(50.0 * 2.40 * 0.85)

    def test_the_variance_is_on_the_units_that_were_delivered(self):
        verdict = analyse(
            an_order(delivered_quantity=1_950.0),
            POLICY,
        )
        assert verdict.total_variance == pytest.approx(0.35 * 1_950.0)

    def test_a_short_delivery_at_the_agreed_price_is_not_nothing_to_do(self):
        # This is the whole point. The business paid for 50 bolts it
        # never received, at the agreed price, and the tool said the
        # price charged was the price agreed and there was nothing to
        # do about it.
        verdict = analyse(
            an_order(charged_unit_price=2.40, delivered_quantity=1_500.0),
            POLICY,
        )
        assert verdict.kind is VarianceKind.NONE
        assert verdict.total_variance == pytest.approx(0.0)
        assert verdict.recoverable > 0
        assert verdict.verdict is Verdict.CLAIM

    def test_a_small_short_delivery_is_worth_raising_but_not_claiming(self):
        verdict = analyse(
            an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),
            POLICY,
        )
        assert verdict.verdict is Verdict.DISPUTE

    def test_the_undelivered_money_is_not_counted_as_an_overpayment(self):
        verdict = analyse(
            an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),
            POLICY,
        )
        assert verdict.total_variance == pytest.approx(0.0)


class TestTheMaterialAmount:
    """An overpayment too small to chase is not a claim."""

    def test_a_big_overpayment_is_worth_claiming(self):
        verdict = analyse(an_order(), POLICY)
        assert verdict.verdict is Verdict.CLAIM

    def test_a_small_overpayment_is_worth_raising_but_not_claiming(self):
        verdict = analyse(
            an_order(quantity=300.0, charged_unit_price=2.50),
            POLICY,
        )
        assert verdict.verdict is Verdict.DISPUTE

    def test_a_small_overpayment_is_not_in_the_list_of_claims_worth_making(self):
        b = book(
            (
                an_order(quantity=300.0, charged_unit_price=2.50),
                an_order(),
            ),
            POLICY,
        )
        assert [v.order.reference for v in b.worth_claiming] == ["PO-4417"]

    def test_an_order_with_no_contract_is_monitored_not_claimed(self):
        verdict = analyse(an_order(contract=None), POLICY)
        assert verdict.verdict is Verdict.MONITOR

    def test_an_undercharge_is_reported_as_undercharged(self):
        verdict = analyse(an_order(charged_unit_price=2.30), POLICY)
        assert verdict.verdict is Verdict.UNDERCHARGED

    def test_the_agreed_price_is_reported_as_ok(self):
        verdict = analyse(an_order(charged_unit_price=2.40), POLICY)
        assert verdict.verdict is Verdict.OK


class TestTheReason:
    """The sentence under the verdict."""

    def test_the_reason_says_why_the_verdict_is_what_it_is(self):
        verdict = analyse(an_order(), POLICY)
        assert "overcharged" in verdict.reason_text
        assert "700.00" in verdict.reason_text

    def test_the_reason_of_an_undelivered_order_leads_with_the_goods(self):
        verdict = analyse(
            an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),
            POLICY,
        )
        assert "never delivered" in verdict.reason_text

    def test_the_reason_of_an_undercharge_says_the_invoice_is_wrong(self):
        verdict = analyse(an_order(charged_unit_price=2.30), POLICY)
        assert "invoice is wrong" in verdict.reason_text

    def test_the_reason_of_an_unpriced_order_says_there_is_nothing_to_compare(self):
        verdict = analyse(an_order(contract=None), POLICY)
        assert "nothing to compare" in verdict.reason_text

    def test_each_reason_is_about_the_verdict_it_is_printed_under(self):
        cases = [
            an_order(),
            an_order(quantity=300.0, charged_unit_price=2.50),
            an_order(charged_unit_price=2.40),
            an_order(charged_unit_price=2.30),
            an_order(contract=None),
            an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),
        ]
        reasons = set()
        for order in cases:
            reasons.add(analyse(order, POLICY).reason_text)
        assert len(reasons) == len(cases)


class TestTheBook:
    """The whole book."""

    def test_the_overpaid_total_is_the_sum_of_the_overpayments(self):
        b = book((an_order(),), POLICY)
        assert b.total_overpaid == pytest.approx(700.0)

    def test_the_recoverable_total_is_the_sum_of_the_recoveries(self):
        b = book((an_order(),), POLICY)
        assert b.total_recoverable == pytest.approx(700.0 * 0.85)

    def test_the_undercharged_total_is_counted_separately(self):
        # It is not a saving. It is an invoice that is wrong, and it
        # must not be counted as money.
        b = book((an_order(charged_unit_price=2.30),), POLICY)
        assert b.total_underpaid == pytest.approx(200.0)
        assert b.total_recoverable == pytest.approx(0.0)

    def test_the_undelivered_total_is_counted_separately(self):
        b = book(
            (an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),),
            POLICY,
        )
        assert b.total_undelivered == pytest.approx(50.0 * 2.40)

    def test_the_undelivered_money_is_not_inside_the_overpayment_total(self):
        b = book(
            (an_order(charged_unit_price=2.40, delivered_quantity=1_950.0),),
            POLICY,
        )
        assert b.total_overpaid == pytest.approx(0.0)
        assert b.total_recoverable > b.total_overpaid

    def test_the_unpriced_spend_is_measured(self):
        b = book((an_order(contract=None),), POLICY)
        assert b.unpriced_spend == pytest.approx(2_000.0 * 2.75)

    def test_the_unpriced_share_is_the_share_of_the_book(self):
        b = book(
            (
                an_order(contract=None),
                an_order(),
            ),
            POLICY,
        )
        total = 2_000.0 * 2.75 + 2_000.0 * 2.75
        assert b.unpriced_share == pytest.approx(2_000.0 * 2.75 / total)

    def test_the_worth_claiming_total_is_the_sum_of_the_worth_claiming_list(self):
        b = book((an_order(),), POLICY)
        assert b.worth_claiming_total == pytest.approx(
            sum(v.recoverable for v in b.worth_claiming)
        )

    def test_the_orders_are_ordered_by_what_can_be_claimed(self):
        small = an_order(quantity=300.0, charged_unit_price=2.50)
        b = book((small, an_order()), POLICY)
        assert b.verdicts[0].order.reference == "PO-4417"

    def test_an_empty_book_has_nothing_in_it(self):
        b = book((), POLICY)
        assert b.total_overpaid == pytest.approx(0.0)
        assert b.worth_claiming == ()


class TestTheInputs:
    """The tool refuses inputs that make no sense."""

    def test_a_negative_ordered_quantity_is_refused(self):
        with pytest.raises(ValueError, match="ordered quantity"):
            PurchaseOrder("PO-1", "bolt", "s", -1.0, 1.0)

    def test_a_zero_ordered_quantity_is_refused(self):
        with pytest.raises(ValueError, match="ordered quantity"):
            PurchaseOrder("PO-1", "bolt", "s", 0.0, 1.0)

    def test_a_negative_charged_price_is_refused(self):
        with pytest.raises(ValueError, match="charged unit price"):
            PurchaseOrder("PO-1", "bolt", "s", 1.0, -1.0)

    def test_a_negative_delivered_quantity_is_refused(self):
        with pytest.raises(ValueError, match="delivered quantity"):
            PurchaseOrder("PO-1", "bolt", "s", 1.0, 1.0, delivered_quantity=-1.0)

    def test_delivering_more_than_was_ordered_is_refused(self):
        with pytest.raises(ValueError, match="more than was ordered"):
            PurchaseOrder("PO-1", "bolt", "s", 10.0, 1.0, delivered_quantity=11.0)

    def test_a_zero_contract_quantity_is_refused(self):
        with pytest.raises(ValueError, match="contracted quantity"):
            ContractLine("bolt", 0.0, 1.0)

    def test_a_negative_contract_price_is_refused(self):
        with pytest.raises(ValueError, match="contracted unit price"):
            ContractLine("bolt", 1.0, -1.0)

    def test_a_recovery_rate_above_one_is_refused(self):
        with pytest.raises(ValueError, match="recovery rate"):
            Policy(recovery_rate=1.5)

    def test_a_negative_material_amount_is_refused(self):
        with pytest.raises(ValueError, match="material amount"):
            Policy(material_amount=-1.0)

    def test_an_unpriced_tolerance_above_one_is_refused(self):
        with pytest.raises(ValueError, match="unpriced tolerance"):
            Policy(unpriced_tolerance=1.5)
