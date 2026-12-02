"""The judgement: what managing a category of spend would be worth.

These tests pin the rules the engine applies, and each one of them
pins a rule that was once broken. A test that cannot fail on the
broken code is not guarding anything, so every rule here has a revert
in `check_sug_regressions.py` that puts the old behaviour back and
checks the suite goes red.
"""

import pytest

from sug import (
    Benchmark,
    Category,
    Gap,
    Policy,
    Verdict,
    analyse,
    plan,
)

POLICY = Policy(
    material_amount=5_000.0,
    horizon_months=12,
    capture_rate=0.50,
    max_suppliers=3,
)


def a_category(**overrides) -> Category:
    """A category that is worth fixing, unless overridden.

    2,000 units a year at 120 = 240,000 a year. Half of it off
    contract, so 1,000 units off contract. The benchmark is 96, so the
    gap is 24 a unit and 24,000 a year on the off-contract spend.
    """
    fields = {
        "name": "print",
        "annual_spend": 240_000.0,
        "actual_price": 120.0,
        "benchmark": Benchmark(price=96.00, quality="same_product", alternatives=4),
        "gap": Gap.NO_CONTRACT,
        "supplier_count": 4,
        "off_contract_share": 0.5,
        "remediation_cost": 8_000.0,
    }
    fields.update(overrides)
    return Category(**fields)


class TestThePriceGap:
    """What the business is paying above the benchmark."""

    def test_the_gap_is_the_difference_between_the_price_and_the_benchmark(self):
        category = a_category()
        verdict = analyse(category, POLICY)
        assert verdict.price_gap == pytest.approx(24_000.0)

    def test_the_gap_counts_only_the_spend_that_happened_off_contract(self):
        category = a_category(off_contract_share=0.25)
        verdict = analyse(category, POLICY)
        assert verdict.price_gap == pytest.approx(12_000.0)

    def test_the_gap_of_a_lump_sum_is_the_share_the_business_says_is_addressable(self):
        category = a_category(
            name="marketing",
            annual_spend=1_400_000.0,
            actual_price=0.0,
            benchmark=Benchmark(
                quality="same_category",
                alternatives=2,
                addressable_share=0.20,
            ),
            gap=Gap.NOT_CATEGORISED,
            off_contract_share=1.0,
            lump_sum=True,
        )
        verdict = analyse(category, POLICY)
        assert verdict.price_gap == pytest.approx(280_000.0)

    def test_a_lump_sum_has_no_unit_price(self):
        with pytest.raises(ValueError, match="lump sum has no unit price"):
            a_category(lump_sum=True, actual_price=1.0)

    def test_a_lump_sum_with_no_addressable_share_says_nothing(self):
        category = a_category(
            name="rent",
            annual_spend=1_400_000.0,
            actual_price=0.0,
            benchmark=Benchmark(quality="same_category", alternatives=2),
            gap=Gap.NOT_CATEGORISED,
            lump_sum=True,
        )
        verdict = analyse(category, POLICY)
        assert not verdict.addressable
        assert "share of it is addressable" in verdict.blocked_reason


class TestTheCaptureRate:
    """The business will not get the whole difference."""

    def test_the_saving_is_the_gap_times_the_capture_rate(self):
        verdict = analyse(a_category(), POLICY)
        assert verdict.addressable_saving == pytest.approx(12_000.0)

    def test_a_full_capture_rate_takes_the_whole_gap(self):
        verdict = analyse(a_category(), Policy(capture_rate=1.0))
        assert verdict.addressable_saving == pytest.approx(24_000.0)

    def test_no_capture_rate_takes_nothing(self):
        verdict = analyse(a_category(), Policy(capture_rate=0.0))
        assert verdict.addressable_saving == pytest.approx(0.0)
        assert verdict.verdict is Verdict.IGNORE


class TestTheSaving:
    """The saving over the horizon, after what it costs to do it."""

    def test_the_saving_is_the_run_rate_over_the_horizon_less_the_remediation(self):
        verdict = analyse(a_category(), POLICY)
        assert verdict.saving == pytest.approx(12_000.0 * 12 - 8_000.0)

    def test_a_saving_that_pays_for_itself_is_flagged(self):
        verdict = analyse(a_category(), POLICY)
        assert verdict.pays_back

    def test_a_remediation_that_costs_more_than_it_saves_is_flagged(self):
        verdict = analyse(a_category(remediation_cost=1_000_000.0), POLICY)
        assert not verdict.pays_back
        assert verdict.saving < 0

    def test_a_saving_below_the_material_amount_is_not_worth_the_trouble(self):
        # A gap of 200 a year at a 50% capture rate over 12 periods is
        # 1,200, which is below the 5,000 the business says is worth
        # acting on.
        verdict = analyse(
            a_category(
                annual_spend=100_000.0,
                actual_price=100.0,
                benchmark=Benchmark(price=99.80, quality="same_product", alternatives=2),
                remediation_cost=0.0,
            ),
            POLICY,
        )
        assert verdict.pays_back
        assert verdict.saving < POLICY.material_amount
        assert verdict.verdict is Verdict.ACCEPT


class TestTheGapsThatCannotBeClosed:
    """A gap the business cannot close is not a saving."""

    def test_spend_that_is_already_under_an_agreement_is_not_a_gap(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert not verdict.addressable
        assert "already under an agreement" in verdict.blocked_reason

    def test_a_benchmark_of_a_different_thing_is_not_a_saving(self):
        verdict = analyse(
            a_category(
                benchmark=Benchmark(
                    price=90.00,
                    quality="different_service",
                    alternatives=4,
                )
            ),
            POLICY,
        )
        assert not verdict.addressable
        assert "not the same thing" in verdict.blocked_reason

    def test_a_gap_with_nowhere_to_go_is_not_addressable(self):
        verdict = analyse(
            a_category(
                benchmark=Benchmark(price=96.00, quality="same_product", alternatives=0)
            ),
            POLICY,
        )
        assert not verdict.addressable
        assert "no other supplier" in verdict.blocked_reason

    def test_a_price_below_the_benchmark_is_not_a_gap(self):
        verdict = analyse(
            a_category(
                benchmark=Benchmark(price=200.00, quality="same_product", alternatives=4)
            ),
            POLICY,
        )
        assert not verdict.addressable
        assert "already paying less" in verdict.blocked_reason

    def test_a_gap_that_cannot_be_closed_carries_no_price(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.price_gap == pytest.approx(0.0)

    def test_a_gap_that_cannot_be_closed_carries_no_price_even_when_it_could_be_calculated(self):
        # The fixture here has off-contract spend, so the difference
        # against the benchmark is a number that *could* be worked out.
        # The tool must not report it, because the benchmark is not of
        # the same thing and the difference is not a saving.
        verdict = analyse(
            a_category(
                benchmark=Benchmark(
                    price=90.00,
                    quality="different_service",
                    alternatives=4,
                )
            ),
            POLICY,
        )
        assert not verdict.addressable
        assert verdict.price_gap == pytest.approx(0.0)

    def test_a_gap_with_nowhere_to_go_carries_no_price(self):
        verdict = analyse(
            a_category(
                benchmark=Benchmark(price=96.00, quality="same_product", alternatives=0)
            ),
            POLICY,
        )
        assert verdict.price_gap == pytest.approx(0.0)

    def test_a_gap_that_cannot_be_closed_carries_no_saving(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.addressable_saving == pytest.approx(0.0)

    def test_a_gap_that_cannot_be_closed_is_not_worth_the_trouble(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.verdict is Verdict.IGNORE

    def test_each_reason_is_its_own_reason(self):
        reasons = {
            analyse(a_category(off_contract_share=0.0), POLICY).blocked_reason,
            analyse(
                a_category(
                    benchmark=Benchmark(
                        price=90.00,
                        quality="different_service",
                        alternatives=4,
                    )
                ),
                POLICY,
            ).blocked_reason,
            analyse(
                a_category(
                    benchmark=Benchmark(
                        price=96.00,
                        quality="same_product",
                        alternatives=0
                    )
                ),
                POLICY,
            ).blocked_reason,
            analyse(
                a_category(
                    benchmark=Benchmark(
                        price=200.00,
                        quality="same_product",
                        alternatives=4
                    )
                ),
                POLICY,
            ).blocked_reason,
        }
        assert len(reasons) == 4


class TestABlockedCategoryCarriesNoCost:
    """A category nobody is going to touch is not costing the business
    anything to leave alone."""

    def test_a_blocked_category_does_not_pay_for_its_own_remediation(self):
        # The remediation is 8,000 and there is no saving to net it
        # against, so the saving must be zero and not -8,000.
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.saving == pytest.approx(0.0)

    def test_a_blocked_category_is_not_reported_as_a_negative_saving(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.saving >= 0.0

    def test_a_blocked_category_does_not_drag_the_whole_book_down(self):
        blocked = a_category(name="freight", off_contract_share=0.0)
        good = a_category(name="print")
        book = plan((blocked, good), POLICY)
        assert book.total_saving == pytest.approx(analyse(good, POLICY).saving)


class TestTheVerdict:
    """What to do about the category."""

    def test_a_saving_above_the_material_amount_is_worth_fixing(self):
        verdict = analyse(a_category(), POLICY)
        assert verdict.verdict is Verdict.FIX

    def test_a_saving_below_the_material_amount_is_accepted(self):
        verdict = analyse(
            a_category(
                annual_spend=100_000.0,
                actual_price=100.0,
                benchmark=Benchmark(price=99.80, quality="same_product", alternatives=2),
                remediation_cost=0.0,
            ),
            POLICY,
        )
        assert verdict.verdict is Verdict.ACCEPT

    def test_a_gap_that_cannot_be_closed_is_ignored(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.verdict is Verdict.IGNORE

    def test_the_reason_says_why_the_verdict_is_what_it_is(self):
        verdict = analyse(a_category(), POLICY)
        assert "would save" in verdict.reason_text

    def test_the_reason_of_a_blocked_category_says_why_it_cannot_be_closed(self):
        verdict = analyse(a_category(off_contract_share=0.0), POLICY)
        assert verdict.reason_text.startswith("nothing is worth doing:")
        assert "already under an agreement" in verdict.reason_text


class TestTheBook:
    """The whole book."""

    def test_the_categories_are_ordered_by_what_they_are_worth(self):
        small = a_category(
            name="cleaning",
            annual_spend=10_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.00, quality="same_product", alternatives=2),
            remediation_cost=0.0,
        )
        book = plan((small, a_category()), POLICY)
        assert book.verdicts[0].category.name == "print"

    def test_the_totals_add_up(self):
        categories = (a_category(), a_category(name="cleaning"))
        book = plan(categories, POLICY)
        assert book.total_spend == pytest.approx(480_000.0)
        assert book.total_off_contract == pytest.approx(240_000.0)
        assert book.total_saving == pytest.approx(
            sum(v.saving for v in book.verdicts)
        )

    def test_an_empty_book_has_nothing_in_it(self):
        book = plan((), POLICY)
        assert book.total_spend == pytest.approx(0.0)
        assert book.worth_fixing == ()

    def test_the_worth_fixing_list_holds_the_categories_worth_fixing(self):
        good = a_category(name="print")
        small = a_category(
            name="cleaning",
            annual_spend=10_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.00, quality="same_product", alternatives=2),
            remediation_cost=0.0,
        )
        book = plan((good, small), POLICY)
        assert [v.category.name for v in book.worth_fixing] == ["print"]

    def test_the_worth_fixing_saving_is_the_sum_of_the_worth_fixing_list(self):
        good = a_category(name="print")
        small = a_category(
            name="cleaning",
            annual_spend=10_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.00, quality="same_product", alternatives=2),
            remediation_cost=0.0,
        )
        book = plan((good, small), POLICY)
        assert book.worth_fixing_saving == pytest.approx(
            sum(v.saving for v in book.worth_fixing)
        )

    def test_the_worth_fixing_saving_is_not_the_whole_book(self):
        # A category that does not pay for itself is not worth fixing,
        # and its negative saving must not be claimed against the
        # categories that are. The headline that introduces the list of
        # categories worth fixing has to quote the list.
        good = a_category(name="print")
        bad = a_category(
            name="office plant",
            annual_spend=10_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.00, quality="same_product", alternatives=2),
            remediation_cost=60_000.0,
        )
        book = plan((good, bad), POLICY)
        assert book.worth_fixing_saving == pytest.approx(analyse(good, POLICY).saving)
        assert book.worth_fixing_saving != pytest.approx(book.total_saving)


class TestTheInputs:
    """The tool refuses inputs that make no sense."""

    def test_a_negative_spend_is_refused(self):
        with pytest.raises(ValueError, match="spend cannot be negative"):
            a_category(annual_spend=-1.0)

    def test_an_off_contract_share_above_one_is_refused(self):
        with pytest.raises(ValueError, match="off-contract share"):
            a_category(off_contract_share=1.5)

    def test_a_negative_benchmark_price_is_refused(self):
        with pytest.raises(ValueError, match="benchmark price cannot be negative"):
            a_category(benchmark=Benchmark(price=-1.0))

    def test_a_capture_rate_above_one_is_refused(self):
        with pytest.raises(ValueError, match="capture rate"):
            Policy(capture_rate=1.5)

    def test_a_horizon_of_no_months_is_refused(self):
        with pytest.raises(ValueError, match="horizon must be at least one month"):
            Policy(horizon_months=0)

    def test_an_addressable_share_above_one_is_refused(self):
        with pytest.raises(ValueError, match="addressable share"):
            Benchmark(addressable_share=1.5)
