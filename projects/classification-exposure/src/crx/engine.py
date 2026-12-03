"""The judgement.

What is wrong with each product's classification, and what a wrong
classification costs.
"""

from __future__ import annotations

from datetime import date

from crx.model import (
    Book,
    Classification,
    Policy,
    Product,
    ProductAssessment,
    Risk,
    RiskKind,
    Ruling,
    Severity,
    _same_goods,
)

#: The risks that mean the classification is wrong, not merely old.
#: These are the ones where money has already been misstated.
MISSTATEMENT_RISKS = (
    RiskKind.CONTRADICTED_BY_RULING,
    RiskKind.PRODUCT_CHANGED,
    RiskKind.DESCRIPTION_DRIFT,
    RiskKind.MULTIPLE_USE,
)


def _classification_for(book: Book, code: str) -> Classification | None:
    """The classification on a code."""
    for classification in book.classifications:
        if classification.code == code:
            return classification
    return None


def _rulings_for(book: Book, product: Product) -> list[Ruling]:
    """The rulings that are about this product.

    A ruling is only about a product if it was given against the same
    goods. A ruling about somebody else's product says nothing about
    this one, and treating it as though it does is how a business ends
    up told that every one of its codes is wrong.
    """
    return [ruling for ruling in book.rulings if ruling.concerns(product)]


def _description_matches(left: str, right: str) -> bool:
    """Whether two descriptions describe the same goods."""
    return _same_goods(left, right)


def _risks_for(
    product: Product,
    book: Book,
    policy: Policy,
    today: date,
) -> list[Risk]:
    """Everything wrong with this product's classification."""
    risks: list[Risk] = []

    # A public ruling that puts the product in a different code is the
    # strongest signal there is: the authority has already decided the
    # matter, and the business is filing against it.
    for ruling in _rulings_for(book, product):
        if ruling.classification == product.classification:
            continue
        if not ruling.held_by_business:
            risks.append(
                Risk(
                    kind=RiskKind.CONTRADICTED_BY_RULING,
                    product_name=product.name,
                    severity=Severity.NONE,
                    reason_text=(
                        f"Ruling {ruling.reference} says this product belongs under "
                        f"{ruling.classification}, not {product.classification}. "
                        f"The business is filing against a decision the authority has "
                        f"already made."
                    ),
                    action_text=(
                        f"Stop filing under {product.classification}. Ruling "
                        f"{ruling.reference} decides the matter: file under "
                        f"{ruling.classification}, or get a binding ruling of your own "
                        f"if you cannot accept it."
                    ),
                )
            )
        else:
            risks.append(
                Risk(
                    kind=RiskKind.CONTRADICTED_BY_RULING,
                    product_name=product.name,
                    severity=Severity.NONE,
                    reason_text=(
                        f"The business's own ruling {ruling.reference} says this product "
                        f"belongs under {ruling.classification}, not "
                        f"{product.classification}, so it is not filing under the code "
                        f"it has been given."
                    ),
                    action_text=(
                        f"Start filing under {ruling.classification}, the code the "
                        f"business's own ruling {ruling.reference} gives."
                    ),
                )
            )

    # The product has changed since it was classified, so the code was
    # chosen against goods that no longer exist.
    if product.changed_since_classification:
        risks.append(
            Risk(
                kind=RiskKind.PRODUCT_CHANGED,
                product_name=product.name,
                severity=Severity.NONE,
                reason_text=(
                    "The product has changed since it was classified, so the code was "
                    "chosen against goods that are no longer the goods being imported."
                ),
                action_text=(
                    "Reclassify the product. The old classification was made against a "
                    "different product."
                ),
            )
        )

    # The description filed has drifted from the one the classification
    # was made against.
    if not _description_matches(product.description, product.classified_description):
        risks.append(
            Risk(
                kind=RiskKind.DESCRIPTION_DRIFT,
                product_name=product.name,
                severity=Severity.NONE,
                reason_text=(
                    f"The description on the declaration ('{product.description}') is not "
                    f"the description the classification was made against "
                    f"('{product.classified_description}'), so the filing no longer "
                    f"supports the code."
                ),
                action_text=(
                    "Bring the declaration description back into line with the "
                    "classification, or reclassify against the description actually "
                    "being filed."
                ),
            )
        )

    # A product with several uses is classified under one of them.
    if product.other_uses:
        uses = ", ".join(product.other_uses)
        risks.append(
            Risk(
                kind=RiskKind.MULTIPLE_USE,
                product_name=product.name,
                severity=Severity.NONE,
                reason_text=(
                    f"The product is used for more than one purpose ({uses}), and the "
                    f"classification only covers the primary use. Which code applies "
                    f"depends on what the buyer is using it for."
                ),
                action_text=(
                    "Get a ruling for each use, or agree a use with the buyer and file "
                    "under the code that matches it."
                ),
            )
        )

    # The classification is old enough that a ruling may have moved it.
    age_days = (today - product.classified_on).days
    if age_days > policy.classification_horizon_days:
        risks.append(
            Risk(
                kind=RiskKind.STALE_CLASSIFICATION,
                product_name=product.name,
                severity=Severity.NONE,
                reason_text=(
                    f"The classification was made {age_days} days ago, which is past "
                    f"the {policy.classification_horizon_days} days the business "
                    f"treats a classification as settled for."
                ),
                action_text=(
                    "Review the classification. It is old enough that a ruling issued "
                    "since may have moved it."
                ),
            )
        )

    # A product with a wide duty spread and no ruling of the business's
    # own is one where the code is a guess and the guess is expensive.
    # The business is deciding, on its own, how much to owe, and the
    # authority can disagree at no notice.
    #
    # This does not fire when a ruling already concerns the product.
    # The business then knows the answer -- it is just not acting on
    # it -- and telling it to get a ruling it already has is noise on
    # top of a risk that says the same thing.
    classification = _classification_for(book, product.classification)
    already_ruled = bool(_rulings_for(book, product))
    if (
        classification is not None
        and classification.alternative_rate is not None
        and not already_ruled
    ):
        spread = abs(classification.rate - classification.alternative_rate)
        if spread >= policy.ruling_worth_minimum_spread and not product.has_binding_ruling:
            risks.append(
                Risk(
                    kind=RiskKind.NO_BINDING_RULING,
                    product_name=product.name,
                    severity=Severity.NONE,
                    reason_text=(
                        f"The business has no ruling of its own on this product, and "
                        f"the code it files under and the code it probably belongs in "
                        f"are {spread:.1%} apart. The classification is a guess and the "
                        f"guess is expensive."
                    ),
                    action_text=(
                        "Get a binding ruling on this product before the next entry."
                    ),
                )
            )

    return risks


def _severity_for(
    risks: list[Risk],
    annual_value: float,
    policy: Policy,
) -> Severity:
    """How much a set of risks is worth worrying about.

    Severity follows the value at stake, because that is what a
    mistake costs. A product nobody buys is not worth an afternoon,
    however badly it is classified.

    But not every risk is a mistake. A classification that is merely
    old is a prompt to look, not a wrong answer, so it cannot on its
    own lift a product to the top of the list -- otherwise the
    biggest product in the book is always the first one to open,
    even when nothing about it is actually wrong.
    """
    if not risks:
        return Severity.NONE

    misstated = any(risk.kind in MISSTATEMENT_RISKS for risk in risks)

    if annual_value >= policy.critical_value:
        return Severity.CRITICAL if misstated else Severity.MEDIUM
    if annual_value >= policy.high_value:
        return Severity.HIGH if misstated else Severity.LOW
    if annual_value >= policy.medium_value:
        return Severity.MEDIUM if misstated else Severity.LOW
    return Severity.LOW


def _exposure_for(
    product: Product,
    classification: Classification | None,
    annual_value: float,
    policy: Policy,
) -> tuple[float, float, float]:
    """What a wrong classification costs.

    Returns the duty paid, the duty that should have been paid, and
    the exposure -- the difference, times the chance the authority
    finds it.
    """
    if classification is None:
        return 0.0, 0.0, 0.0

    duty_paid = annual_value * classification.rate

    if classification.alternative_rate is None:
        # Nothing else is known about this code, so nothing is claimed
        # about what it should have cost.
        return duty_paid, duty_paid, 0.0

    duty_correct = annual_value * classification.alternative_rate

    # Two mistakes pull in opposite directions, and they call for
    # opposite work, so they are kept apart.
    #
    # Under-declared: the business paid less than it owed. The
    # authority charges the shortfall, and only does so if it finds
    # the mistake -- so the money at risk is the shortfall times the
    # chance of a challenge.
    #
    # Over-declared: the business paid more than it owed. That money
    # is recoverable, not at risk, and the authority does not hand it
    # back unless the business claims it. So it is money waiting on a
    # claim, and it is not exposure.
    underpaid = duty_correct - duty_paid
    if underpaid > 0.0:
        exposure = underpaid * policy.challenge_success_rate
    else:
        exposure = 0.0

    return duty_paid, duty_correct, exposure


def assess(book: Book) -> tuple[ProductAssessment, ...]:
    """Work out where every product's classification stands."""
    today = book.policy.as_at or date.today()
    assessments: list[ProductAssessment] = []

    for product in book.products:
        risks = _risks_for(product, book, book.policy, today)
        annual_value = max(0.0, book.value_by_product.get(product.name, 0.0))
        classification = _classification_for(book, product.classification)
        duty_paid, duty_correct, exposure = _exposure_for(
            product, classification, annual_value, book.policy
        )
        # Duty paid above what was owed is money the business can claim
        # back -- but only if it claims it. The authority does not hand
        # it back, and a business that does not know it is owed money
        # will never ask for it. So it is a risk of its own, with an
        # action of its own.
        if classification is not None and classification.alternative_rate is not None:
            recoverable = annual_value * (
                classification.rate - classification.alternative_rate
            )
            if recoverable > 0.0:
                risks.append(
                    Risk(
                        kind=RiskKind.OVERPAID_DUTY,
                        product_name=product.name,
                        severity=Severity.NONE,
                        reason_text=(
                            f"{recoverable:,.2f} of duty was paid above what was owed "
                            f"on this product. The money is recoverable, but only if "
                            f"it is claimed."
                        ),
                        action_text=(
                            f"Claim back the {recoverable:,.2f} of duty paid above "
                            f"what was owed, by claiming the difference on the "
                            f"{product.classification} entries against "
                            f"{classification.alternative_code}."
                            if classification.alternative_code
                            else f"Claim back the {recoverable:,.2f} of duty paid "
                            f"above what was owed."
                        ),
                    )
                )

        # The severity is worked out once every risk is known. A
        # product whose only problem is that it paid too much still has
        # a problem, and it is worked on at the size of the money.
        severity = _severity_for(risks, annual_value, book.policy)

        risks = [
            Risk(
                kind=risk.kind,
                product_name=risk.product_name,
                severity=severity,
                reason_text=risk.reason_text,
                action_text=risk.action_text,
            )
            for risk in risks
        ]

        # A ruling is worth getting when the money it would settle is
        # bigger than what it costs to get one. The money a ruling
        # settles is both directions: the exposure that would go away,
        # and the duty the business has overpaid and can claim back.
        spread = 0.0
        if classification is not None and classification.alternative_rate is not None:
            spread = abs(classification.rate - classification.alternative_rate)

        recoverable = max(0.0, duty_paid - duty_correct)
        at_stake = exposure + recoverable

        # A ruling is worth getting only if the business does not
        # already hold one on this product. If it does, the money is
        # settled by filing under the code that ruling gives, and
        # paying a second ruling for the same question is money
        # wasted.
        already_has_ruling = bool(_rulings_for(book, product)) or product.has_binding_ruling

        ruling_worth_getting = (
            spread >= book.policy.ruling_worth_minimum_spread
            and at_stake > book.policy.ruling_cost
            and not already_has_ruling
        )
        ruling_saving = at_stake - book.policy.ruling_cost if ruling_worth_getting else 0.0

        worth_acting = bool(risks) and annual_value >= book.policy.medium_value

        assessments.append(
            ProductAssessment(
                product=product,
                risks=tuple(risks),
                annual_value=annual_value,
                duty_paid=duty_paid,
                duty_at_correct_rate=duty_correct,
                exposure=exposure,
                worth_acting=worth_acting,
                ruling_worth_getting=ruling_worth_getting,
                ruling_cost=book.policy.ruling_cost,
                ruling_saving=ruling_saving,
            )
        )

    return tuple(assessments)


def total_exposure(assessments: tuple[ProductAssessment, ...]) -> float:
    """The money at risk across the book."""
    return sum(assessment.exposure for assessment in assessments)


def total_overpaid(assessments: tuple[ProductAssessment, ...]) -> float:
    """The duty paid above what was owed.

    This is money the business can claim back, not money at risk. It
    is kept apart from the exposure because the two call for opposite
    work: one is a claim, the other is a correction.
    """
    return sum(
        assessment.duty_paid - assessment.duty_at_correct_rate
        for assessment in assessments
        if assessment.duty_paid > assessment.duty_at_correct_rate
    )


def total_underpaid(assessments: tuple[ProductAssessment, ...]) -> float:
    """The duty paid below what was owed, before the chance of a challenge."""
    return sum(
        assessment.duty_at_correct_rate - assessment.duty_paid
        for assessment in assessments
        if assessment.duty_at_correct_rate > assessment.duty_paid
    )


def total_ruling_saving(assessments: tuple[ProductAssessment, ...]) -> float:
    """What getting the rulings worth getting would save."""
    return sum(assessment.ruling_saving for assessment in assessments)


def worst_severity(assessments: tuple[ProductAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = [Severity.NONE, Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]
    worst = Severity.NONE
    for assessment in assessments:
        if order.index(assessment.risks[0].severity if assessment.risks else Severity.NONE) > (
            order.index(worst)
        ):
            worst = assessment.risks[0].severity if assessment.risks else Severity.NONE
    return worst


def risk_counts(assessments: tuple[ProductAssessment, ...]) -> dict[RiskKind, int]:
    """How many products carry each kind of risk."""
    counts = {kind: 0 for kind in RiskKind}
    for assessment in assessments:
        for risk in assessment.risks:
            counts[risk.kind] += 1
    return counts
