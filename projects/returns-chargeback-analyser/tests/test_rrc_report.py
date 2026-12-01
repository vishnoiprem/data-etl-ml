"""The sentences.

The report is the product. A correct engine that prints the wrong
sentence is not a working tool, so these tests check the sentences,
not the arithmetic.
"""

from __future__ import annotations

from rrc import (
    Case,
    Category,
    Policy,
    Reason,
    Reason_,
    plan,
    render_category,
    render_cost,
    render_plan,
    render_report,
)

POLICY = Policy(material_amount=500.0, horizon_months=12)


def a_reason(**overrides) -> Reason_:
    values = {
        "reason": Reason.WRONG_ITEM,
        "count": 100,
        "refund_amount": 40.0,
        "goods_cost": 15.0,
        "handling_cost": 2.0,
        "postage_cost": 4.0,
        "second_sale_share": 0.0,
        "recoverable": 0.0,
    }
    values.update(overrides)
    return Reason_(**values)


def a_category(**overrides) -> Category:
    values = {
        "name": "clothing",
        "case": Case.RETURN,
        "margin_per_sale": 15.0,
        "reasons": (a_reason(),),
    }
    values.update(overrides)
    return Category(**values)


def one_report(category=None, policy=None) -> str:
    book = plan((category or a_category(),), policy or POLICY)
    return "\n".join(render_category(book.verdicts[0]))


def fixable_category(**overrides) -> Category:
    """A category with a fix that pays back."""
    values = {
        "reasons": (
            a_reason(count=100, refund_amount=40.0, fix_cost=1_000.0,
                     fix_effectiveness=0.8),
        ),
    }
    values.update(overrides)
    return a_category(**values)


class TestTheCost:
    """One reason, rendered."""

    def test_the_reason_is_named(self):
        cost = plan((a_category(),), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "wrong item" in text

    def test_the_count_is_shown(self):
        cost = plan((a_category(),), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "(100)" in text

    def test_the_refund_is_shown(self):
        cost = plan((a_category(),), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "4,000.00" in text

    def test_the_handling_and_the_postage_are_shown(self):
        cost = plan((a_category(),), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "handling" in text
        assert "postage" in text

    def test_the_goods_that_came_back_are_shown_as_stock(self):
        cost = plan((a_category(),), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "back as stock" in text

    def test_the_goods_that_were_lost_are_shown(self):
        category = a_category(reasons=(a_reason(resaleable=False),))
        cost = plan((category,), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "not recovered" in text

    def test_the_second_sale_is_shown(self):
        category = a_category(
            reasons=(a_reason(resaleable=True, second_sale_share=0.7),),
            margin_per_sale=20.0,
        )
        cost = plan((category,), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "the second sale" in text

    def test_a_recovery_the_business_has_not_said_is_not_shown(self):
        category = a_category(reasons=(a_reason(recoverable=None),))
        cost = plan((category,), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "claimed back" not in text

    def test_a_claimed_recovery_is_shown(self):
        category = a_category(reasons=(a_reason(recoverable=50.0),))
        cost = plan((category,), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "claimed back" in text

    def test_a_win_on_appeal_is_shown(self):
        category = a_category(
            case=Case.CHARGEBACK,
            reasons=(a_reason(refund_amount=100.0),),
            appeal_win_rate=0.5,
        )
        cost = plan((category,), POLICY).verdicts[0].costs[0]
        text = "\n".join(render_cost(cost))
        assert "won on appeal" in text


class TestTheCategory:
    """One category, rendered."""

    def test_the_category_is_named(self):
        assert "clothing" in one_report()

    def test_the_verdict_is_shown(self):
        assert "VERDICT" in one_report()

    def test_the_period_cost_and_the_horizon_cost_are_both_shown(self):
        # The two figures are on different bases, so both have to be
        # there and both have to say which they are.
        text = one_report()
        assert "a period" in text
        assert "over 12 periods" in text

    def test_a_return_says_the_goods_come_back(self):
        assert "the goods come back" in one_report()

    def test_a_chargeback_says_the_goods_do_not_come_back(self):
        category = a_category(case=Case.CHARGEBACK)
        text = one_report(category)
        assert "the goods do not come back" in text

    def test_goods_that_cannot_be_sold_again_are_not_called_stock(self):
        # "They are stock again" would be a lie the arithmetic does not
        # support.
        category = a_category(reasons=(a_reason(resaleable=False),))
        text = one_report(category)
        assert "stock again" not in text
        assert "cannot be sold again" in text

    def test_whose_fault_it_is_is_shown(self):
        assert "the business's" in one_report()

    def test_a_carrier_loss_says_it_should_be_claimed(self):
        category = a_category(
            reasons=(a_reason(reason=Reason.NOT_RECEIVED),)
        )
        text = one_report(category)
        assert "claimed from the carrier" in text

    def test_a_change_of_mind_says_it_is_not_a_failure(self):
        category = a_category(reasons=(a_reason(reason=Reason.CHANGED_MIND),))
        text = one_report(category)
        assert "not a failure" in text


class TestTheFix:
    """The fix, rendered."""

    def test_the_fix_is_shown_when_there_is_one(self):
        text = one_report(fixable_category())
        assert "THE FIX" in text

    def test_the_fix_is_left_out_when_there_is_none(self):
        assert "THE FIX" not in one_report()

    def test_the_fix_cost_and_the_saving_are_both_shown(self):
        text = one_report(fixable_category())
        assert "1,000.00" in text
        assert "over 12 periods" in text

    def test_a_fix_that_does_not_pay_back_is_shown_and_turned_down(self):
        # The business asked what it would cost to put the reason
        # right. The answer is a number and a reason, not silence.
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "THE FIXES THAT DO NOT PAY BACK" in text
        assert "100,000.00" in text

    def test_a_fix_that_saves_too_little_is_shown_and_turned_down(self):
        # A fix that comes out ahead by less than the material amount is
        # not worth doing either. Leaving it out would say the business
        # had no other option, when the tool has already priced it and
        # found it wanting.
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "THE FIXES THAT DO NOT PAY BACK" in text
        assert "100.00" in text

    def test_a_fix_that_saves_too_little_says_why_it_was_turned_down(self):
        # It does pay back -- 480 over 12 periods less the 100 the fix
        # costs is 380 -- so saying it "does not pay back" would be
        # wrong. The reason it was turned down has to be the one that
        # applies.
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "less than the 500.00" in text
        assert "it would cost more than it saves" not in text

    def test_a_fix_that_saves_nothing_says_it_costs_more_than_it_saves(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "it would cost more than it saves" in text

    def test_a_paying_fix_is_not_shown_as_not_paying_back(self):
        text = one_report(fixable_category())
        assert "THE FIXES THAT DO NOT PAY BACK" not in text

    def test_a_fix_that_costs_more_than_it_saves_does_not_say_it_saves_a_negative(self):
        # "it would save -37,612.20" is not a sentence. A negative
        # saving read as "it saves nothing" when in fact it costs more
        # than it saves, and the reader is left to work that out.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "it would save            -" not in text
        assert "it would avoid" in text

    def test_a_fix_that_costs_more_than_it_says_what_it_would_avoid(self):
        # 100 x 40 = 4,000 a period, 48,000 over a year, all of it
        # avoided by the fix.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "it would avoid            48,000.00" in text
        assert "but it costs 100,000.00 to do it" in text

    def test_a_second_fix_that_pays_back_is_shown(self):
        # A category can have two fixes worth making. The tool names
        # the best one, but showing only that one leaves the second
        # looking as if it had been ruled out.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
                a_reason(
                    reason=Reason.NOT_AS_DESCRIBED,
                    count=38,
                    refund_amount=42.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "THE OTHER FIXES THAT PAY BACK" in text
        assert "not as described" in text

    def test_the_only_fix_is_not_shown_twice(self):
        text = one_report(fixable_category())
        assert "THE OTHER FIXES THAT PAY BACK" not in text

    def test_a_carriers_loss_is_not_shown_as_a_rejected_fix(self):
        # The business cannot put a carrier's failure right, so there
        # is no fix to turn down -- there is a claim to make.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        text = one_report(category)
        assert "THE FIXES THAT DO NOT PAY BACK" not in text


class TestTheBook:
    """Every category, costed."""

    def test_the_book_counts_the_categories(self):
        book = plan((a_category(), a_category(name="shoes")), POLICY)
        assert "2 categories" in render_plan(book)

    def test_the_book_shows_the_period_cost(self):
        book = plan((a_category(),), POLICY)
        text = render_plan(book)
        assert "a period of losses" in text
        assert "3,100.00" in text

    def test_the_book_shows_the_horizon_cost(self):
        # The horizon figure is the period figure times the horizon,
        # and it has to be the horizon figure that is shown against the
        # horizon. A period figure labelled as a horizon figure is the
        # kind of thing that makes a reader think the business is
        # losing twelve times what it is.
        book = plan((a_category(),), POLICY)
        text = render_plan(book)
        assert "37,200.00 compared over 12 periods" in text

    def test_the_book_names_what_would_be_saved(self):
        book = plan((fixable_category(),), POLICY)
        text = render_plan(book)
        assert "would be saved by" in text
        assert "clothing -> wrong item" in text

    def test_the_book_says_the_horizon_it_used(self):
        book = plan((a_category(),), Policy(material_amount=500.0, horizon_months=24))
        assert "compared over 24 periods" in render_plan(book)

    def test_an_empty_book_says_so(self):
        book = plan((), POLICY)
        assert "no categories" in render_plan(book)

    def test_the_book_explains_the_verdicts(self):
        book = plan((a_category(),), POLICY)
        text = render_plan(book)
        assert "WHAT THE VERDICTS MEAN" in text
        for word in ("fix", "accept", "ignore"):
            assert word in text

    def test_the_whole_report_has_every_category(self):
        book = plan((a_category(), a_category(name="shoes")), POLICY)
        text = render_report(book)
        assert text.count("clothing") >= 2
        assert "shoes" in text

    def test_the_category_costs_are_shown_a_period_at_a_time(self):
        # Each category's line says what it costs a period. A period
        # figure shown next to a horizon saving has to say which it is.
        book = plan((a_category(),), POLICY)
        assert "costs 3,100.00 a period" in render_plan(book)
