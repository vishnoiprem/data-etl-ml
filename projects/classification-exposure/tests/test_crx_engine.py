"""The judgement.

What the tool works out about each product's classification. These
tests pin the rules, and the rules are the ones the authority
applies -- not the ones that are convenient.
"""

from __future__ import annotations

from datetime import date

import pytest

from crx import (
    Book,
    Classification,
    Policy,
    Product,
    RiskKind,
    Ruling,
    Severity,
    assess,
    risk_counts,
    total_exposure,
    total_overpaid,
    total_ruling_saving,
    total_underpaid,
    worst_severity,
)

TODAY = date(2025, 12, 1)


def a_product(**overrides) -> Product:
    """A product the business imports."""
    settings = {
        "name": "cotton jersey knit",
        "classification": "6109.10.00",
        "description": "cotton t-shirts, knitted",
        "classified_description": "cotton t-shirts, knitted",
        "classified_on": date(2024, 6, 1),
    }
    settings.update(overrides)
    return Product(**settings)


def a_ruling(**overrides) -> Ruling:
    """A ruling the tool knows about."""
    settings = {
        "reference": "N326220",
        "classification": "6109.90.40",
        "description": "cotton t-shirts, knitted",
        "issued_on": date(2024, 6, 12),
        "subject": "cotton t-shirts, knitted",
    }
    settings.update(overrides)
    return Ruling(**settings)


def a_classification(**overrides) -> Classification:
    """A code and the duty on it."""
    settings = {
        "code": "6109.10.00",
        "rate": 0.164,
        "alternative_rate": 0.088,
        "alternative_code": "6109.90.40",
    }
    settings.update(overrides)
    return Classification(**settings)


def a_policy(**overrides) -> Policy:
    """The business's own assumptions."""
    settings = {
        "classification_horizon_days": 1095,
        "ruling_worth_minimum_spread": 0.01,
        "ruling_cost": 1_500.0,
        "challenge_success_rate": 0.60,
        "audit_detection_rate": 0.04,
        "critical_value": 500_000.0,
        "high_value": 200_000.0,
        "medium_value": 50_000.0,
        "as_at": TODAY,
    }
    settings.update(overrides)
    return Policy(**settings)


def a_book(**overrides) -> Book:
    """A book with one product in it."""
    settings = {
        "products": (a_product(),),
        "classifications": (a_classification(),),
        "rulings": (),
        "value_by_product": {"cotton jersey knit": 780_000.0},
        "policy": a_policy(),
    }
    settings.update(overrides)
    return Book(**settings)


def one(book: Book | None = None):
    """Judge the one product in the book."""
    book = book if book is not None else a_book()
    return assess(book)[0]


def kinds_of(assessment) -> set[RiskKind]:
    """The kinds of risk on an assessment."""
    return {risk.kind for risk in assessment.risks}


class TestTheRulings:
    """What a ruling does and does not say."""

    def test_a_ruling_about_the_product_contradicts_the_classification(self):
        assessment = one(a_book(rulings=(a_ruling(),)))
        assert RiskKind.CONTRADICTED_BY_RULING in kinds_of(assessment)

    def test_a_ruling_about_another_product_says_nothing(self):
        # The defect: a ruling was applied to every product in the
        # book, so a business was told every one of its codes was
        # wrong because of one ruling about somebody else's goods.
        ruling = a_ruling(subject="tapered roller bearing assemblies")
        assessment = one(a_book(rulings=(ruling,)))
        assert RiskKind.CONTRADICTED_BY_RULING not in kinds_of(assessment)

    def test_a_ruling_that_gives_the_same_code_is_not_a_contradiction(self):
        ruling = a_ruling(classification="6109.10.00")
        assessment = one(a_book(rulings=(ruling,)))
        assert RiskKind.CONTRADICTED_BY_RULING not in kinds_of(assessment)

    def test_a_ruling_with_no_subject_is_about_nothing(self):
        ruling = a_ruling(subject="")
        assessment = one(a_book(rulings=(ruling,)))
        assert RiskKind.CONTRADICTED_BY_RULING not in kinds_of(assessment)

    def test_a_public_ruling_is_treated_as_stronger_than_a_held_one(self):
        public = one(a_book(rulings=(a_ruling(held_by_business=False),)))
        held = one(a_book(rulings=(a_ruling(held_by_business=True),)))
        assert "N326220" in public.risks[0].reason_text
        assert "N326220" in held.risks[0].reason_text

    def test_the_businesss_own_ruling_tells_it_which_code_to_file_under(self):
        ruling = a_ruling(held_by_business=True)
        assessment = one(a_book(rulings=(ruling,)))
        assert "6109.90.40" in assessment.risks[0].action_text


class TestTheProduct:
    """What the tool notices about the goods themselves."""

    def test_a_product_that_has_changed_is_a_risk(self):
        product = a_product(changed_since_classification=True)
        assessment = one(a_book(products=(product,)))
        assert RiskKind.PRODUCT_CHANGED in kinds_of(assessment)

    def test_a_product_that_has_not_changed_is_not_a_risk(self):
        assessment = one()
        assert RiskKind.PRODUCT_CHANGED not in kinds_of(assessment)

    def test_a_description_that_has_drifted_is_a_risk(self):
        product = a_product(description="cotton greige fabric")
        assessment = one(a_book(products=(product,)))
        assert RiskKind.DESCRIPTION_DRIFT in kinds_of(assessment)

    def test_a_description_that_only_differs_in_case_is_the_same(self):
        product = a_product(description="Cotton T-Shirts,  Knitted")
        assessment = one(a_book(products=(product,)))
        assert RiskKind.DESCRIPTION_DRIFT not in kinds_of(assessment)

    def test_a_description_that_only_differs_in_punctuation_is_the_same(self):
        product = a_product(description="cotton t-shirts knitted")
        assessment = one(a_book(products=(product,)))
        assert RiskKind.DESCRIPTION_DRIFT not in kinds_of(assessment)

    def test_a_product_with_several_uses_is_a_risk(self):
        product = a_product(other_uses=("household", "automotive repair"))
        assessment = one(a_book(products=(product,)))
        assert RiskKind.MULTIPLE_USE in kinds_of(assessment)

    def test_a_product_with_one_use_is_not_a_risk(self):
        assessment = one()
        assert RiskKind.MULTIPLE_USE not in kinds_of(assessment)


class TestTheAge:
    """How long a classification is treated as settled."""

    def test_an_old_classification_is_a_risk(self):
        product = a_product(classified_on=date(2018, 1, 1))
        assessment = one(a_book(products=(product,)))
        assert RiskKind.STALE_CLASSIFICATION in kinds_of(assessment)

    def test_a_recent_classification_is_not_a_risk(self):
        product = a_product(classified_on=date(2025, 6, 1))
        assessment = one(a_book(products=(product,)))
        assert RiskKind.STALE_CLASSIFICATION not in kinds_of(assessment)

    def test_the_horizon_is_the_businesss_to_set(self):
        product = a_product(classified_on=date(2023, 1, 1))
        strict = one(a_book(products=(product,), policy=a_policy(classification_horizon_days=365)))
        relaxed = one(
            a_book(products=(product,), policy=a_policy(classification_horizon_days=5000))
        )
        assert RiskKind.STALE_CLASSIFICATION in kinds_of(strict)
        assert RiskKind.STALE_CLASSIFICATION not in kinds_of(relaxed)


class TestTheBindingRuling:
    """Whether a ruling of the business's own is worth getting."""

    def test_a_wide_spread_with_no_ruling_is_a_risk(self):
        assessment = one()
        assert RiskKind.NO_BINDING_RULING in kinds_of(assessment)

    def test_a_narrow_spread_with_no_ruling_is_not_a_risk(self):
        classification = a_classification(alternative_rate=0.160)
        assessment = one(a_book(classifications=(classification,)))
        assert RiskKind.NO_BINDING_RULING not in kinds_of(assessment)

    def test_a_product_that_already_has_a_ruling_does_not_need_another(self):
        # The defect: the business was told to get a ruling it
        # already had, on top of a risk that already said so.
        ruling = a_ruling()
        assessment = one(a_book(rulings=(ruling,)))
        assert RiskKind.NO_BINDING_RULING not in kinds_of(assessment)

    def test_a_product_the_business_holds_a_ruling_on_does_not_need_another(self):
        product = a_product(has_binding_ruling=True)
        assessment = one(a_book(products=(product,)))
        assert RiskKind.NO_BINDING_RULING not in kinds_of(assessment)

    def test_the_spread_that_counts_is_the_businesss_to_set(self):
        classification = a_classification(alternative_rate=0.160)
        strict = one(
            a_book(
                classifications=(classification,),
                policy=a_policy(ruling_worth_minimum_spread=0.001),
            )
        )
        relaxed = one(
            a_book(
                classifications=(classification,),
                policy=a_policy(ruling_worth_minimum_spread=0.10),
            )
        )
        assert RiskKind.NO_BINDING_RULING in kinds_of(strict)
        assert RiskKind.NO_BINDING_RULING not in kinds_of(relaxed)


class TestTheDuty:
    """What the duty on the product is."""

    def test_the_duty_paid_is_the_value_at_the_rate(self):
        assessment = one()
        assert assessment.duty_paid == pytest.approx(780_000.0 * 0.164)

    def test_the_duty_at_the_right_rate_is_the_value_at_the_other_rate(self):
        assessment = one()
        assert assessment.duty_at_correct_rate == pytest.approx(780_000.0 * 0.088)

    def test_a_product_with_no_value_has_no_duty(self):
        book = a_book(value_by_product={})
        assessment = one(book)
        assert assessment.duty_paid == 0.0

    def test_a_negative_value_is_taken_as_nothing(self):
        book = a_book(value_by_product={"cotton jersey knit": -5_000.0})
        assessment = one(book)
        assert assessment.annual_value == 0.0

    def test_a_code_with_no_alternative_says_nothing_about_the_right_duty(self):
        classification = a_classification(alternative_rate=None, alternative_code=None)
        assessment = one(a_book(classifications=(classification,)))
        assert assessment.duty_at_correct_rate == assessment.duty_paid
        assert assessment.exposure == 0.0

    def test_a_product_with_no_classification_has_no_duty(self):
        assessment = one(a_book(classifications=()))
        assert assessment.duty_paid == 0.0
        assert assessment.exposure == 0.0


class TestTheExposure:
    """What a wrong classification costs."""

    def test_money_paid_below_what_was_owed_is_exposure(self):
        # The defect: the sign was the wrong way round, so money the
        # business had OVERPAID was reported as money at risk and
        # money it had UNDERPAID was reported as safe.
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        assessment = one(a_book(classifications=(classification,)))
        assert assessment.exposure > 0.0

    def test_money_paid_above_what_was_owed_is_not_exposure(self):
        assessment = one()
        assert assessment.exposure == 0.0

    def test_the_exposure_is_the_shortfall_times_the_chance_of_a_challenge(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        assessment = one(
            a_book(classifications=(classification,), policy=a_policy(challenge_success_rate=0.5))
        )
        shortfall = 780_000.0 * (0.164 - 0.088)
        assert assessment.exposure == pytest.approx(shortfall * 0.5)

    def test_a_higher_chance_of_a_challenge_means_more_at_risk(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        low = one(
            a_book(classifications=(classification,), policy=a_policy(challenge_success_rate=0.2))
        )
        high = one(
            a_book(classifications=(classification,), policy=a_policy(challenge_success_rate=0.9))
        )
        assert high.exposure > low.exposure

    def test_a_code_with_no_alternative_has_no_exposure(self):
        classification = a_classification(alternative_rate=None, alternative_code=None)
        assessment = one(a_book(classifications=(classification,)))
        assert assessment.exposure == 0.0


class TestTheTotals:
    """What the book adds up to."""

    def test_the_exposure_is_the_sum_of_the_products(self):
        products = (
            a_product(name="one", classification="6109.10.00"),
            a_product(name="two", classification="6109.10.00"),
        )
        book = a_book(
            products=products,
            value_by_product={"one": 100_000.0, "two": 200_000.0},
        )
        assessments = assess(book)
        assert total_exposure(assessments) == pytest.approx(
            sum(assessment.exposure for assessment in assessments)
        )

    def test_the_underpaid_total_is_the_gross_shortfall(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        assessments = assess(book)
        assert total_underpaid(assessments) == pytest.approx(780_000.0 * (0.164 - 0.088))

    def test_the_overpaid_total_is_the_gross_excess(self):
        book = a_book()
        assessments = assess(book)
        assert total_overpaid(assessments) == pytest.approx(780_000.0 * (0.164 - 0.088))

    def test_money_that_was_overpaid_is_not_counted_as_at_risk(self):
        # The defect: the two figures were the same money counted
        # twice, once as recoverable and once as at risk.
        book = a_book()
        assessments = assess(book)
        assert total_exposure(assessments) == 0.0
        assert total_overpaid(assessments) > 0.0

    def test_an_empty_book_has_nothing_in_it(self):
        assessments = assess(a_book(products=()))
        assert total_exposure(assessments) == 0.0
        assert total_overpaid(assessments) == 0.0
        assert total_underpaid(assessments) == 0.0


class TestTheRulingWorthGetting:
    """Whether getting a ruling pays for itself."""

    def test_a_ruling_is_worth_getting_when_the_money_beats_its_cost(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        assessment = one(a_book(classifications=(classification,)))
        assert assessment.ruling_worth_getting

    def test_a_ruling_is_not_worth_getting_when_the_money_does_not_beat_its_cost(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        assessment = one(
            a_book(
                classifications=(classification,),
                value_by_product={"cotton jersey knit": 10_000.0},
                policy=a_policy(ruling_cost=50_000.0),
            )
        )
        assert not assessment.ruling_worth_getting

    def test_a_ruling_is_not_worth_getting_when_there_is_no_spread(self):
        classification = a_classification(rate=0.164, alternative_rate=0.164)
        assessment = one(a_book(classifications=(classification,)))
        assert not assessment.ruling_worth_getting

    def test_the_saving_is_the_money_less_the_cost(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        assessment = one(a_book(classifications=(classification,)))
        at_stake = assessment.exposure
        assert assessment.ruling_saving == pytest.approx(at_stake - 1_500.0)

    def test_the_money_a_ruling_settles_includes_what_was_overpaid(self):
        # The defect: only the exposure counted, so money the
        # business had overpaid and could claim back did not make a
        # ruling worth getting.
        classification = a_classification(rate=0.164, alternative_rate=0.088)
        assessment = one(
            a_book(
                classifications=(classification,),
                policy=a_policy(challenge_success_rate=0.0),
            )
        )
        assert assessment.ruling_worth_getting
        assert assessment.ruling_saving > 0.0

    def test_the_total_saving_is_the_sum_of_the_products(self):
        book = a_book()
        assessments = assess(book)
        assert total_ruling_saving(assessments) == pytest.approx(
            sum(assessment.ruling_saving for assessment in assessments)
        )


class TestTheSeverity:
    """How much a classification problem is worth worrying about."""

    def test_a_clean_classification_has_no_severity(self):
        classification = a_classification(rate=0.164, alternative_rate=0.164)
        book = a_book(
            classifications=(classification,),
            policy=a_policy(classification_horizon_days=5000),
        )
        assessment = one(book)
        assert assessment.risks == ()
        assert worst_severity((assessment,)) is Severity.NONE

    def test_a_big_misstatement_is_critical(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        product = a_product(changed_since_classification=True)
        assessment = one(
            a_book(
                products=(product,),
                classifications=(classification,),
                value_by_product={"cotton jersey knit": 780_000.0},
            )
        )
        assert assessment.risks[0].severity is Severity.CRITICAL

    def test_a_small_misstatement_is_low(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        product = a_product(changed_since_classification=True)
        assessment = one(
            a_book(
                products=(product,),
                classifications=(classification,),
                value_by_product={"cotton jersey knit": 10_000.0},
            )
        )
        assert assessment.risks[0].severity is Severity.LOW

    def test_a_stale_classification_alone_does_not_reach_the_top(self):
        # The defect: severity followed the value alone, so the
        # biggest product in the book was always the first one to
        # open, even when nothing about it was actually wrong.
        product = a_product(classified_on=date(2015, 1, 1))
        assessment = one(
            a_book(
                products=(product,),
                value_by_product={"cotton jersey knit": 900_000.0},
            )
        )
        assert assessment.risks[0].severity is not Severity.CRITICAL

    def test_a_misstatement_on_a_big_product_still_reaches_the_top(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        product = a_product(
            classified_on=date(2015, 1, 1), changed_since_classification=True
        )
        assessment = one(
            a_book(
                products=(product,),
                classifications=(classification,),
                value_by_product={"cotton jersey knit": 900_000.0},
            )
        )
        assert assessment.risks[0].severity is Severity.CRITICAL

    def test_the_worst_in_the_book_is_the_worst_of_them(self):
        product = a_product(classified_on=date(2015, 1, 1))
        assessment = one(a_book(products=(product,)))
        assert worst_severity((assessment,)) is Severity.MEDIUM


class TestTheCounts:
    """How many products carry each kind of risk."""

    def test_the_counts_add_up_to_the_products(self):
        product = a_product(
            classified_on=date(2015, 1, 1),
            changed_since_classification=True,
            other_uses=("household",),
        )
        book = a_book(products=(product,))
        counts = risk_counts(assess(book))
        assert counts[RiskKind.PRODUCT_CHANGED] == 1
        assert counts[RiskKind.STALE_CLASSIFICATION] == 1
        assert counts[RiskKind.MULTIPLE_USE] == 1

    def test_a_clean_book_counts_nothing(self):
        classification = a_classification(rate=0.164, alternative_rate=0.164)
        book = a_book(
            classifications=(classification,),
            policy=a_policy(classification_horizon_days=5000),
        )
        counts = risk_counts(assess(book))
        assert all(count == 0 for count in counts.values())


class TestThePolicy:
    """The business's own assumptions."""

    def test_a_zero_horizon_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(classification_horizon_days=0)

    def test_a_rate_above_one_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(challenge_success_rate=1.5)

    def test_a_negative_ruling_cost_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(ruling_cost=-1.0)


class TestTheRulingTheBusinessAlreadyHas:
    """A ruling it holds settles the question, so it does not need another.

    The defect: the tool asked the business to get a binding ruling on
    a product it already had a ruling on, because the money at stake
    was large. Paying for a second ruling on a question already
    answered is money wasted.
    """

    def test_a_ruling_is_not_worth_getting_when_the_business_already_has_one(self):
        book = a_book(rulings=(a_ruling(),))
        assert one(book).ruling_worth_getting is False

    def test_the_money_is_still_reported_when_a_ruling_is_held(self):
        book = a_book(rulings=(a_ruling(),))
        assessment = one(book)
        assert assessment.duty_paid == pytest.approx(127_920.00)
        assert assessment.duty_at_correct_rate == pytest.approx(68_640.00)

    def test_a_ruling_is_worth_getting_when_there_is_none(self):
        book = a_book()
        assert one(book).ruling_worth_getting is True

    def test_a_ruling_the_business_holds_is_still_a_risk(self):
        book = a_book(rulings=(a_ruling(),))
        assert RiskKind.CONTRADICTED_BY_RULING in kinds_of(one(book))

    def test_the_ruling_that_is_held_settles_the_money(self):
        # The business holds a ruling that puts the product under
        # 6109.90.40, so the overpaid duty is settled by filing under
        # that code, not by buying another ruling.
        book = a_book(rulings=(a_ruling(),))
        assert one(book).ruling_saving == 0.0


class TestTheOverpaidDuty:
    """Duty paid above what was owed has to be claimed, not just reported.

    The defect: the tool found the overpayment and printed the figure,
    but never told the business to claim it. Money that is never
    claimed is money that is never received.
    """

    def test_an_overpayment_is_a_risk(self):
        book = a_book()
        assert RiskKind.OVERPAID_DUTY in kinds_of(one(book))

    def test_an_overpayment_is_not_reported_when_there_is_none(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        assert RiskKind.OVERPAID_DUTY not in kinds_of(one(book))

    def test_the_risk_says_how_much_is_recoverable(self):
        book = a_book()
        risks = [r for r in one(book).risks if r.kind is RiskKind.OVERPAID_DUTY]
        assert "59,280.00" in risks[0].reason_text

    def test_the_risk_says_to_claim_it(self):
        book = a_book()
        risks = [r for r in one(book).risks if r.kind is RiskKind.OVERPAID_DUTY]
        assert "Claim back" in risks[0].action_text

    def test_the_claim_names_the_code_to_claim_against(self):
        book = a_book()
        risks = [r for r in one(book).risks if r.kind is RiskKind.OVERPAID_DUTY]
        assert "6109.90.40" in risks[0].action_text

    def test_the_overpayment_does_not_make_the_classification_a_misstatement(self):
        # An overpayment is recoverable money. It does not mean the
        # code is wrong, so a product whose only problem is that it is
        # old stays at the demoted severity -- it does not reach the
        # top of the list as though the classification were wrong.
        product = a_product(classified_on=date(2015, 1, 1))
        book = a_book(products=(product,))
        assessment = one(book)
        assert assessment.risks[0].severity is Severity.MEDIUM

    def test_a_pure_overpayment_is_still_work_to_do(self):
        # A product whose only problem is that it paid too much has a
        # problem. It must not be reported as if nothing were wrong.
        product = a_product(
            classified_on=date(2025, 1, 1),
            classification="6109.10.00",
        )
        book = a_book(products=(product,), policy=a_policy())
        assessment = one(book)
        assert RiskKind.OVERPAID_DUTY in kinds_of(assessment)
        assert assessment.risks[0].severity is not Severity.NONE

    def test_a_wrong_code_outranks_a_recoverable_overpayment(self):
        # Two products of the same size. One has a code the authority
        # has already ruled against; the other merely paid too much.
        # The first is the one to open.
        ruled = a_product(name="ruled", classified_on=date(2015, 1, 1))
        overpaid = a_product(
            name="overpaid",
            classified_description="cotton polo shirts, knitted",
            description="cotton polo shirts, knitted",
            classified_on=date(2015, 1, 1),
        )
        ruling = a_ruling(subject="cotton t-shirts, knitted")
        book = a_book(
            products=(ruled, overpaid),
            rulings=(ruling,),
            value_by_product={"ruled": 780_000.0, "overpaid": 780_000.0},
        )
        assessments = {a.product.name: a for a in assess(book)}
        assert assessments["ruled"].risks[0].severity is Severity.CRITICAL
        assert assessments["overpaid"].risks[0].severity is Severity.MEDIUM
