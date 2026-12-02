"""What the tool works out.

These tests pin the rules the engine applies, and each one of them
pins a rule that was once broken -- there is a revert for every rule
in `check_lcc_regressions.py` that puts the old behaviour back and
checks the suite goes red.

The rules, in one place:

- duty is charged on the **value of the goods**, never on the landed
  cost, and a de minimis means no duty at all below the threshold;
- freight is a cost of the **shipment**, spread across the quantity;
- a quote that does not add up is a challenge, and one that is *below*
  the parts does not add up either;
- and the money the business expects back comes from the shipments
  worth challenging, and from no others.
"""

import pytest

from lcc import (
    CostKind,
    Policy,
    Shipment,
    ShipmentVerdict,
    Tariff,
    Verdict,
    analyse,
    book,
)

POLICY = Policy(
    material_amount=250.0,
    recovery_rate=0.70,
    rate_tolerance=0.15,
)

STEEL = Tariff(origin="CN", classification="steel brackets", rate=0.05)


def a_shipment(**overrides) -> Shipment:
    """A shipment whose quote is exactly what the parts come to.

    The defaults are a shipment of 4,000.00 of goods with 350.00 of
    freight and 5% duty, which comes to 4,550.00 -- and the default
    quote says the same, so the default verdict is `accept`.
    """
    fields = {
        "reference": "LC-001",
        "description": "steel brackets",
        "quantity": 100,
        "goods_value": 4_000.0,
        "freight": 350.0,
        "tariff": STEEL,
        "quoted_landed_cost": 4_550.0,
    }
    fields.update(overrides)
    return Shipment(**fields)


class TestTheDuty:
    """Duty, and what it is charged on."""

    def test_duty_is_charged_on_the_goods_value(self):
        verdict = analyse(a_shipment(), POLICY)
        assert verdict.duty == pytest.approx(200.0)

    def test_duty_is_not_charged_on_the_freight(self):
        # The freight is 350.00. If duty were charged on the landed
        # cost the duty would be 227.50 rather than 200.00.
        with_freight = analyse(a_shipment(), POLICY)
        without_freight = analyse(a_shipment(freight=0.0), POLICY)
        assert with_freight.duty == pytest.approx(without_freight.duty)

    def test_duty_is_not_charged_on_the_insurance(self):
        with_insurance = analyse(a_shipment(insurance=500.0), POLICY)
        without_insurance = analyse(a_shipment(), POLICY)
        assert with_insurance.duty == pytest.approx(without_insurance.duty)

    def test_a_shipment_with_no_tariff_pays_no_duty(self):
        verdict = analyse(a_shipment(tariff=None), POLICY)
        assert verdict.duty == pytest.approx(0.0)

    def test_no_duty_element_appears_when_there_is_no_duty(self):
        verdict = analyse(a_shipment(tariff=None), POLICY)
        kinds = [kind for kind, _ in verdict.elements]
        assert CostKind.DUTY not in kinds


class TestTheDeMinimis:
    """The threshold below which no duty is charged."""

    def test_nothing_under_the_threshold_is_charged(self):
        tariff = Tariff(origin="HK", classification="watches", rate=0.08,
                        de_minimis=400.0)
        verdict = analyse(a_shipment(goods_value=380.0, tariff=tariff), POLICY)
        assert verdict.duty == pytest.approx(0.0)

    def test_the_threshold_is_inclusive(self):
        # At exactly the threshold the shipment is still under it.
        tariff = Tariff(origin="HK", classification="watches", rate=0.08,
                        de_minimis=400.0)
        verdict = analyse(a_shipment(goods_value=400.0, tariff=tariff), POLICY)
        assert verdict.duty == pytest.approx(0.0)

    def test_just_over_the_threshold_is_charged(self):
        tariff = Tariff(origin="HK", classification="watches", rate=0.08,
                        de_minimis=400.0)
        verdict = analyse(a_shipment(goods_value=400.01, tariff=tariff), POLICY)
        assert verdict.duty == pytest.approx(32.0008)

    def test_a_shipment_under_the_threshold_is_not_penalised(self):
        tariff = Tariff(origin="HK", classification="watches", rate=0.08,
                        de_minimis=400.0)
        verdict = analyse(
            a_shipment(goods_value=380.0, freight=0.0, tariff=tariff,
                       quoted_landed_cost=380.0),
            POLICY,
        )
        assert verdict.gap == pytest.approx(0.0)
        assert verdict.verdict is Verdict.ACCEPT


class TestTheCurrency:
    """Goods bought in another currency."""

    def test_the_goods_value_is_converted(self):
        verdict = analyse(a_shipment(exchange_rate=1.08), POLICY)
        assert verdict.goods_value == pytest.approx(4_320.0)

    def test_the_duty_is_charged_on_the_converted_value(self):
        verdict = analyse(a_shipment(exchange_rate=1.08), POLICY)
        assert verdict.duty == pytest.approx(216.0)

    def test_the_freight_is_not_converted(self):
        # The freight is already in the currency of the shipment.
        verdict = analyse(a_shipment(exchange_rate=1.08), POLICY)
        freight = [amount for kind, amount in verdict.elements
                   if kind is CostKind.FREIGHT]
        assert freight == [350.0]


class TestTheLandedCost:
    """The parts, and the order they are added in."""

    def test_the_parts_are_the_goods_freight_and_duty(self):
        verdict = analyse(a_shipment(), POLICY)
        assert verdict.computed_landed_cost == pytest.approx(4_550.0)

    def test_the_elements_are_in_the_order_they_are_added(self):
        verdict = analyse(a_shipment(insurance=40.0, handling=90.0), POLICY)
        kinds = [kind for kind, _ in verdict.elements]
        assert kinds == [
            CostKind.GOODS,
            CostKind.FREIGHT,
            CostKind.DUTY,
            CostKind.INSURANCE,
            CostKind.HANDLING,
        ]

    def test_the_elements_add_up_to_the_landed_cost(self):
        verdict = analyse(a_shipment(insurance=40.0, handling=90.0), POLICY)
        assert sum(amount for _, amount in verdict.elements) == pytest.approx(
            verdict.computed_landed_cost
        )

    def test_freight_is_a_cost_of_the_shipment_not_of_each_unit(self):
        # 350.00 of freight across 100 units is 3.50 a unit, and the
        # landed cost is the goods plus 350.00 -- not plus 350.00 for
        # each of the 100 units.
        verdict = analyse(a_shipment(), POLICY)
        assert verdict.computed_landed_cost == pytest.approx(4_550.0)


class TestTheVerdict:
    """What to do about a shipment."""

    def test_a_quote_that_adds_up_is_accepted(self):
        verdict = analyse(a_shipment(), POLICY)
        assert verdict.verdict is Verdict.ACCEPT

    def test_a_quote_that_is_too_high_is_a_challenge(self):
        verdict = analyse(a_shipment(quoted_landed_cost=5_550.0), POLICY)
        assert verdict.verdict is Verdict.CHALLENGE

    def test_a_small_over_quote_is_raised_but_not_escalated(self):
        verdict = analyse(a_shipment(quoted_landed_cost=4_600.0), POLICY)
        assert verdict.verdict is Verdict.CHALLENGE_SMALL

    def test_a_quote_that_is_too_low_is_not_the_businesss_favour(self):
        # It was ACCEPT, with the reason "which is in the business's
        # favour". A quote that does not add up is a quote somebody
        # has to explain.
        verdict = analyse(a_shipment(quoted_landed_cost=3_550.0), POLICY)
        assert verdict.verdict is Verdict.UNDERQUOTED

    def test_a_small_under_quote_is_not_chased(self):
        verdict = analyse(a_shipment(quoted_landed_cost=4_500.0), POLICY)
        assert verdict.verdict is Verdict.UNDERQUOTED_SMALL

    def test_a_wildly_low_quote_is_still_not_accepted(self):
        verdict = analyse(a_shipment(quoted_landed_cost=1_000.0), POLICY)
        assert verdict.verdict is Verdict.UNDERQUOTED

    def test_nothing_quoted_is_nothing_to_judge(self):
        verdict = analyse(a_shipment(quoted_landed_cost=None), POLICY)
        assert verdict.verdict is Verdict.NONE

    def test_an_under_quote_has_no_money_to_recover(self):
        verdict = analyse(a_shipment(quoted_landed_cost=3_550.0), POLICY)
        assert verdict.recoverable == pytest.approx(0.0)


class TestTheRecovery:
    """The money the business expects back."""

    def test_the_recovery_is_a_share_of_the_gap(self):
        verdict = analyse(a_shipment(quoted_landed_cost=5_550.0), POLICY)
        assert verdict.recoverable == pytest.approx(1_000.0 * 0.70)

    def test_a_small_gap_still_has_money_in_it(self):
        verdict = analyse(a_shipment(quoted_landed_cost=4_600.0), POLICY)
        assert verdict.recoverable == pytest.approx(50.0 * 0.70)

    def test_the_material_amount_decides_what_is_worth_arguing_over(self):
        verdict = analyse(a_shipment(quoted_landed_cost=4_600.0), POLICY)
        # 50.00 of gap, 35.00 recoverable, against a 250.00 material
        # amount.
        assert verdict.recoverable < POLICY.material_amount
        assert verdict.verdict is Verdict.CHALLENGE_SMALL


class TestTheReason:
    """The sentence under the verdict."""

    def test_the_reason_agrees_with_an_accept(self):
        verdict = analyse(a_shipment(), POLICY)
        assert "exactly what the parts" in verdict.reason_text

    def test_the_reason_agrees_with_a_challenge(self):
        verdict = analyse(a_shipment(quoted_landed_cost=5_550.0), POLICY)
        assert "worth challenging" in verdict.reason_text

    def test_the_reason_agrees_with_an_underquote(self):
        verdict = analyse(a_shipment(quoted_landed_cost=3_550.0), POLICY)
        assert "something is missing from it" in verdict.reason_text

    def test_the_reason_agrees_with_nothing_quoted(self):
        verdict = analyse(a_shipment(quoted_landed_cost=None), POLICY)
        assert "nothing has been quoted" in verdict.reason_text

    def test_the_reason_for_a_review_says_the_rate_is_the_problem(self):
        # The reason said "the quote is exactly what the parts of the
        # shipment come to" while the verdict was `review`. The two
        # contradicted each other.
        b = book(
            (
                a_shipment(reference="LC-A"),
                a_shipment(reference="LC-B"),
                a_shipment(reference="LC-C", freight=2_000.0,
                           quoted_landed_cost=6_200.0),
            ),
            POLICY,
        )
        odd = b.verdicts[2]
        assert odd.verdict is Verdict.REVIEW
        # The reason has to name the rate. It may also say that the
        # quote adds up -- that is true -- but on its own that half
        # contradicts the verdict it is printed under.
        assert "out of step" in odd.reason_text

    def test_the_reason_never_contradicts_the_verdict(self):
        cases = [
            a_shipment(),
            a_shipment(quoted_landed_cost=5_550.0),
            a_shipment(quoted_landed_cost=4_600.0),
            a_shipment(quoted_landed_cost=3_550.0),
            a_shipment(quoted_landed_cost=4_500.0),
            a_shipment(quoted_landed_cost=None),
        ]
        for shipment in cases:
            verdict = analyse(shipment, POLICY)
            if verdict.verdict is Verdict.UNDERQUOTED:
                assert "something is missing" in verdict.reason_text
            if verdict.verdict is Verdict.CHALLENGE:
                assert "worth challenging" in verdict.reason_text


class TestTheRate:
    """The freight rate, against the rest of the book."""

    def test_a_shipment_with_freight_has_a_rate(self):
        verdict = analyse(a_shipment(), POLICY)
        assert verdict.freight_rate == pytest.approx(350.0 / 4_000.0)

    def test_a_shipment_with_no_freight_has_no_rate(self):
        verdict = analyse(a_shipment(freight=0.0), POLICY)
        assert verdict.freight_rate is None

    def test_a_shipment_with_no_goods_has_no_rate(self):
        verdict = analyse(a_shipment(goods_value=0.0, freight=100.0), POLICY)
        assert verdict.freight_rate is None

    def test_a_rate_out_of_step_with_the_book_is_worth_reviewing(self):
        b = book(
            (
                a_shipment(reference="LC-A"),
                a_shipment(reference="LC-B"),
                a_shipment(reference="LC-C", freight=2_000.0,
                           quoted_landed_cost=6_200.0),
            ),
            POLICY,
        )
        assert b.verdicts[2].rate_out_of_step is True

    def test_a_rate_in_step_with_the_book_is_not_worth_reviewing(self):
        b = book(
            (
                a_shipment(reference="LC-A"),
                a_shipment(reference="LC-B"),
                a_shipment(reference="LC-C", freight=360.0,
                           quoted_landed_cost=4_560.0),
            ),
            POLICY,
        )
        assert b.verdicts[2].rate_out_of_step is False

    def test_one_odd_shipment_does_not_drag_the_books_rate_towards_it(self):
        # The comparison is against the median, so one enormous freight
        # charge does not hide itself.
        b = book(
            (
                a_shipment(reference="LC-A"),
                a_shipment(reference="LC-B"),
                a_shipment(reference="LC-C"),
                a_shipment(reference="LC-D", freight=20_000.0,
                           quoted_landed_cost=24_200.0),
            ),
            POLICY,
        )
        assert b.verdicts[3].rate_out_of_step is True

    def test_the_books_rate_is_the_middle_one_and_not_the_average(self):
        # The other shipments' freight rates are 1%, 2% and 20%. Their
        # median is 2% and their mean is 7.67%, so a shipment at 5%
        # is out of step against the median and in step against the
        # mean. The book rate is the one most of the book pays, not
        # the one a single large shipment drags the average towards.
        b = book(
            (
                a_shipment(reference="LC-A", freight=40.0,
                           quoted_landed_cost=4_240.0),
                a_shipment(reference="LC-B", freight=80.0,
                           quoted_landed_cost=4_280.0),
                a_shipment(reference="LC-C", freight=800.0,
                           quoted_landed_cost=5_000.0),
                a_shipment(reference="LC-D", freight=200.0,
                           quoted_landed_cost=4_400.0),
            ),
            POLICY,
        )
        # The odd one out here is LC-D at 5%, compared against the
        # other three.
        odd = b.verdicts[3]
        assert odd.freight_rate == pytest.approx(0.05)
        assert odd.book_freight_rate == pytest.approx(0.02)
        assert odd.rate_out_of_step is True

    def test_a_book_with_one_shipment_has_nothing_to_compare_against(self):
        b = book((a_shipment(),), POLICY)
        assert b.verdicts[0].book_freight_rate is None
        assert b.verdicts[0].rate_out_of_step is False

    def test_a_rate_out_of_step_does_not_hide_a_bigger_finding(self):
        # The quote is far too high. The rate is also out of step. The
        # quote is the more urgent finding and the verdict says so.
        b = book(
            (
                a_shipment(reference="LC-A"),
                a_shipment(reference="LC-B"),
                a_shipment(reference="LC-C", freight=2_000.0,
                           quoted_landed_cost=9_000.0),
            ),
            POLICY,
        )
        assert b.verdicts[2].verdict is Verdict.CHALLENGE
        assert b.verdicts[2].rate_out_of_step is True


class TestTheBook:
    """The whole book."""

    def test_the_book_totals_the_landed_cost(self):
        b = book((a_shipment(), a_shipment(reference="LC-002")), POLICY)
        assert b.total_landed_cost == pytest.approx(9_100.0)

    def test_the_book_totals_the_duty(self):
        b = book((a_shipment(), a_shipment(reference="LC-002")), POLICY)
        assert b.total_duty == pytest.approx(400.0)

    def test_the_book_totals_the_freight(self):
        b = book((a_shipment(), a_shipment(reference="LC-002")), POLICY)
        assert b.total_freight == pytest.approx(700.0)

    def test_the_duty_rate_is_a_share_of_the_landed_cost(self):
        b = book((a_shipment(),), POLICY)
        assert b.duty_rate == pytest.approx(200.0 / 4_550.0)

    def test_an_empty_book_has_a_duty_rate_of_nothing(self):
        b = book((), POLICY)
        assert b.duty_rate == pytest.approx(0.0)


class TestTheOverquote:
    """The quotes that are above the parts."""

    def test_the_gross_overquote_covers_every_shipment(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        assert b.total_challenged == pytest.approx(1_050.0)

    def test_the_worthwhile_share_covers_only_the_worth_challenging(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        assert b.total_challenged_worthwhile == pytest.approx(1_000.0)

    def test_the_small_share_covers_the_rest(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        assert b.total_overquoted_small == pytest.approx(50.0)

    def test_the_two_shares_add_up_to_the_gross(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        assert (
            b.total_challenged_worthwhile + b.total_overquoted_small
            == pytest.approx(b.total_challenged)
        )

    def test_the_expected_back_figure_covers_only_the_worth_challenging(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        assert b.total_recoverable == pytest.approx(700.0)

    def test_the_expected_back_figure_is_not_the_gross_overquote(self):
        # It was the sum of every shipment's recoverable, so it
        # covered shipments the list did not.
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        assert b.total_recoverable != pytest.approx(b.total_challenged)
        assert b.total_recoverable == pytest.approx(b.worth_challenging_total)


class TestTheUnderquote:
    """The quotes that are below the parts."""

    def test_the_gross_underquote_covers_every_shipment(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=3_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_500.0),
            ),
            POLICY,
        )
        assert b.total_underquoted == pytest.approx(1_050.0)

    def test_the_worthwhile_share_covers_only_the_material_ones(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=3_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_500.0),
            ),
            POLICY,
        )
        assert b.total_underquoted_worthwhile == pytest.approx(1_000.0)

    def test_the_two_shares_add_up_to_the_gross(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=3_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_500.0),
            ),
            POLICY,
        )
        assert (
            b.total_underquoted_worthwhile + b.total_underquoted_small
            == pytest.approx(b.total_underquoted)
        )

    def test_the_underquoted_shipments_are_the_ones_in_the_list(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=3_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_500.0),
            ),
            POLICY,
        )
        assert len(b.underquoted) == 1
        assert b.underquoted[0].shipment.reference == "LC-A"
        assert b.total_underquoted_worthwhile == pytest.approx(
            abs(b.underquoted[0].gap or 0.0)
        )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
