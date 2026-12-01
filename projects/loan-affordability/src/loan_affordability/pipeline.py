"""The rules, and the decision.

`calculate` does the arithmetic. `pipeline` asks the questions: each
rule produces one `Assessment` saying whether the application passes,
and the assessments together produce the verdict.

The design principle is that a lender has to be able to explain the
decision. Every assessment carries a `detail` string written for a
human, not for a log file. When an application is declined, the
reason is in the detail of the failed rule, not buried in a number.
"""

from __future__ import annotations

from .calculate import (
    credited_income,
    debt_to_income,
    disposable_income,
    dti_ceiling_for,
    essential_expenses,
    loan_to_income,
    maximum_affordable_amount,
    monthly_payment,
    product_max_term,
    repayment_to_income,
    savings_in_months,
    security_band_for,
    stressed_payment,
    total_credited_income,
    total_debt_to_income,
    total_debt_service,
    unsecured_or_secured,
)
from .model import (
    Application,
    Assessment,
    EmploymentType,
    Policy,
    ProductType,
    Result,
    Verdict,
)


def _pct(value: float) -> str:
    """A ratio as a percentage, the way a lender would say it."""
    return f"{value * 100:.1f}%"


def _money(value: float) -> str:
    """An amount with thousands separators."""
    return f"{value:,.0f}"


def _check(
    code: str,
    passed: bool,
    title: str,
    detail: str,
    severity: str = "blocking",
) -> Assessment:
    """Build one assessment."""
    return Assessment(
        code=code,
        passed=passed,
        title=title,
        detail=detail,
        severity=severity,
    )


def _assess_term(application: Application, policy: Policy) -> Assessment:
    """The term has to be one the product offers."""
    max_term = product_max_term(application.product)
    policy_max = min(max_term, policy.max_term_months)

    passed = application.term_months <= policy_max
    detail = (
        f"Requested term is {application.term_months} months. "
        f"The longest term for a {application.product.value} loan is {policy_max} months."
    )
    if not passed:
        detail += (
            f" Shorten the term to {policy_max} months or fewer, "
            "or move the application to a product with a longer term."
        )
    return _check("TERM", passed, "Term length", detail)


def _assess_income_cover(application: Application, policy: Policy) -> Assessment:
    """The loan cannot be more than the income supports."""
    if application.requested_amount <= 0:
        return _check(
            "INCOME_COVER",
            True,
            "Income cover",
            "No amount requested, so there is nothing to cover.",
            severity="info",
        )

    multiple = policy.max_income_multiple
    credited = total_credited_income(application, policy)

    if credited <= 0:
        return _check(
            "INCOME_COVER",
            False,
            "Income multiple",
            "No income is credited on this application, so the loan cannot be "
            "measured against it. Every income stream is either too new or too "
            "unstable to lend against. Give it time, or add income the lender "
            "will credit.",
        )

    income_multiple = application.requested_amount / (credited * 12)

    passed = income_multiple <= multiple
    detail = (
        f"Requested {_money(application.requested_amount)} against credited income of "
        f"{_money(credited * 12)} a year "
        f"({income_multiple:.1f}x). "
        f"Policy allows up to {multiple:.1f} times credited income."
    )
    if not passed:
        detail += (
            f" The largest amount that fits is "
            f"{_money(maximum_affordable_amount(application, policy))}, "
            "or reduce the request."
        )
    return _check("INCOME_COVER", passed, "Income multiple", detail)


def _assess_dti(application: Application, policy: Policy) -> Assessment:
    """The repayments cannot eat the income."""
    dti = total_debt_to_income(application, policy)
    ceiling = dti_ceiling_for(application, policy)

    passed = dti <= ceiling
    detail = (
        f"Existing debt service plus this loan is {_pct(dti)} of credited income. "
        f"The ceiling is {_pct(ceiling)}."
    )
    if not passed:
        detail += (
            " Bring the total down, either by repaying existing debt "
            "or by borrowing less."
        )
    elif dti > policy.refer_dti_above:
        detail += (
            f" It is above the {_pct(policy.refer_dti_above)} referral line, "
            "so it goes to a credit officer rather than straight through."
        )
    return _check("DTI", passed, "Debt to income", detail)


def _assess_lti(application: Application, policy: Policy) -> Assessment:
    """How much is being borrowed against what.

    A mortgage is measured against the property. Everything else is
    measured against the income. Applying the income ceiling to a
    mortgage failed ordinary house purchases, because a mortgage at
    four times annual income is normal and a mortgage at 0.8 times
    annual income would be a bungalow.
    """
    if application.product is ProductType.MORTGAGE:
        return _assess_loan_to_value(application, policy)

    if application.requested_amount <= 0:
        return _check(
            "LTI",
            True,
            "Loan to income",
            "No amount requested, so there is nothing to measure.",
            severity="info",
        )

    lti = loan_to_income(application, policy)

    # The ceiling is a limit. The floor is not: a loan that is small
    # relative to the income costs the lender more to write than it
    # earns, but it is not a risk to the borrower. Treating the floor
    # as a failure declined ordinary small personal loans, and
    # declined any application with nothing requested, because zero
    # is below the floor.
    if lti > policy.max_lti:
        return _check(
            "LTI",
            False,
            "Loan to income",
            f"The loan is {lti:.2f} times credited annual income. "
            f"Policy allows up to {policy.max_lti:.2f} times. "
            f"The maximum that fits is "
            f"{_money(maximum_affordable_amount(application, policy))}.",
        )

    if lti < policy.min_lti:
        return _check(
            "LTI",
            False,
            "Loan to income",
            f"The loan is {lti:.2f} times credited annual income, below the "
            f"{policy.min_lti:.2f} times policy prefers. A loan this small costs "
            "more in origination than it earns. Raising the amount would make "
            "it worth writing.",
            severity="warning",
        )

    return _check(
        "LTI",
        True,
        "Loan to income",
        f"The loan is {lti:.2f} times credited annual income. "
        f"Policy allows between {policy.min_lti:.2f} and {policy.max_lti:.2f} times.",
    )


def _assess_loan_to_value(application: Application, policy: Policy) -> Assessment:
    """A mortgage is measured against the property it secures."""
    if application.property_value <= 0:
        return _check(
            "LTV",
            False,
            "Loan to value",
            "No property value is on the application, so the loan cannot be "
            "measured against the asset it secures. A valuation is needed "
            "before this application can be decided.",
        )

    ltv = application.requested_amount / application.property_value
    ceiling = 0.95

    passed = ltv <= ceiling
    detail = (
        f"Requesting {_money(application.requested_amount)} against a property "
        f"valued at {_money(application.property_value)} is {ltv * 100:.1f}% "
        f"loan to value. The ceiling is {ceiling * 100:.0f}%."
    )
    if not passed:
        detail += (
            f" The most that can be borrowed on this property is "
            f"{_money(application.property_value * ceiling)}. "
            "A larger deposit would cover the difference."
        )
    return _check("LTV", passed, "Loan to value", detail)


def _assess_savings(application: Application, policy: Policy) -> Assessment:
    """Some savings means one bad month is not a default.

    The rule is about the amount held, not the ratio. A borrower with
    no essential costs has nothing to buffer, but they have also not
    shown any savings at all, and the policy asks for a deposit. The
    old code divided by the monthly essentials, which is zero for
    such a borrower, so the ratio came out as infinity and the rule
    passed an application with no savings at all.
    """
    essentials = essential_expenses(application) + application.monthly_rent_or_mortgage

    if essentials <= 0:
        # There are no essential costs, so there is nothing for the
        # savings to buffer. The old code divided by the monthly
        # essentials, which is zero here, so the ratio came out as
        # infinity and the rule passed an application with no savings
        # at all. Inventing a requirement the policy never stated
        # would be no better. The rule passes, and says why, but it
        # notes that no savings were declared.
        if application.savings <= 0:
            return _check(
                "SAVINGS",
                True,
                "Savings buffer",
                "No savings are declared, but there are no essential costs "
                "on file for them to cover. There is no buffer requirement "
                "in this case.",
                severity="info",
            )
        return _check(
            "SAVINGS",
            True,
            "Savings buffer",
            f"Savings of {_money(application.savings)} are on file. There are no "
            "essential costs for them to cover.",
            severity="info",
        )

    required = essentials * policy.min_savings_months
    months = savings_in_months(application, policy)

    passed = application.savings >= required
    detail = (
        f"Savings of {_money(application.savings)} cover {months:.1f} months of "
        f"essential costs ({_money(essentials)} a month). "
        f"Policy requires at least {policy.min_savings_months:.1f} month "
        f"({_money(required)})."
    )
    if not passed:
        detail += (
            f" A deposit of about {_money(required - application.savings)} "
            "would meet the requirement."
        )
    return _check("SAVINGS", passed, "Savings buffer", detail)


def _assess_stress(application: Application, policy: Policy) -> Assessment:
    """The loan has to be serviceable if the rate moves against the lender.

    The stressed payment is added to the existing debt service and the
    whole lot is measured against the same ceiling the debt-to-income
    rule uses. Both rules ask the same question -- what share of the
    income is committed -- so both are measured against the same band.

    Measuring the new loan on its own would hide the existing
    commitments entirely, and those commitments are exactly what the
    borrower has to service out of the same income after the rate
    moves.
    """
    if application.requested_amount <= 0:
        return _check(
            "STRESS",
            True,
            "Rate stress",
            "No amount requested, so there is no payment to stress.",
            severity="info",
        )

    normal = monthly_payment(
        application.requested_amount, application.annual_rate, application.term_months
    )
    stressed = stressed_payment(
        application.requested_amount,
        application.annual_rate,
        application.term_months,
        policy.rate_stress_bps,
    )
    increase = stressed - normal

    credited = total_credited_income(application, policy)
    stressed_ratio = (
        (total_debt_service(application) + stressed) / credited if credited > 0 else 99.0
    )
    ceiling = dti_ceiling_for(application, policy)

    passed = stressed_ratio <= ceiling
    detail = (
        f"If the rate rises {policy.rate_stress_bps / 100:.1f} percentage points the "
        f"payment goes from {_money(normal)} to {_money(stressed)} a month "
        f"(+{_money(increase)}). "
        f"Total debt service would be {_pct(stressed_ratio)} of credited income "
        f"against a {_pct(ceiling)} ceiling."
    )
    if not passed:
        detail += (
            " The loan only works if rates hold. "
            "A shorter term or a smaller amount would leave room for the "
            "increase."
        )
    return _check("STRESS", passed, "Rate stress test", detail)


def _assess_repayment(application: Application, policy: Policy) -> Assessment:
    """This loan alone cannot consume the income."""
    ratio = repayment_to_income(application, policy)
    ceiling = dti_ceiling_for(application, policy)

    passed = ratio <= ceiling
    detail = (
        f"This loan's payment is {_pct(ratio)} of credited income. "
        f"The ceiling for a {application.product.value} loan is {_pct(ceiling)}."
    )
    if not passed:
        detail += " A longer term or a smaller amount would bring it inside the limit."
    return _check("REPAYMENT", passed, "Repayment to income", detail)


def _assess_security(application: Application, policy: Policy) -> Assessment:
    """An unsecured loan is scored more tightly than a secured one.

    This is the second opinion on the debt service ratio, and it is
    judged against the security band rather than against the lender's
    limit. A secured loan may use the whole product band, because the
    asset is there to fall back on. An unsecured loan is judged to a
    share of it.
    """
    security = unsecured_or_secured(application)
    band = security_band_for(application, policy)

    if security == "unsecured":
        detail = (
            "This is an unsecured loan, so the lender has no asset to fall back on "
            f"and the debt service is held to {_pct(band)} of credited income."
        )
    else:
        detail = (
            "This loan is secured, so the lender can fall back on the asset "
            f"and the debt service is held to {_pct(band)} of credited income."
        )

    dti = total_debt_to_income(application, policy)
    passed = dti <= band
    if not passed:
        detail += (
            f" The application is at {_pct(dti)}, which is above the "
            f"{_pct(band)} limit for {'an' if security == 'unsecured' else 'a'} "
            f"{security} loan."
        )
    return _check("SECURITY", passed, "Security and risk band", detail)


def _assess_credit_card(application: Application, policy: Policy) -> Assessment:
    """Heavy card repayments are a warning sign."""
    cards = sum(d.monthly_payment for d in application.debts if d.is_credit_card)
    credited = total_credited_income(application, policy)
    ratio = cards / credited if credited > 0 else 0.0

    passed = ratio <= 0.20
    detail = (
        f"Card repayments are {_money(cards)} a month, {_pct(ratio)} of credited income."
    )
    if not passed:
        detail += (
            " Heavy card use usually signals spending the income does not cover. "
            "This needs a credit officer."
        )
    return _check(
        "CREDIT_CARD",
        passed,
        "Credit card exposure",
        detail,
        severity="warning" if not passed else "info",
    )


def _assess_term_and_debt_conflict(application: Application, policy: Policy) -> Assessment:
    """A short term with heavy debt is hard to service."""
    short_term = application.term_months <= 36
    heavy_debt = total_debt_service(application) > 0
    if not (short_term and heavy_debt):
        return _check(
            "TERM_DEBT",
            True,
            "Term and existing debt",
            "The term and the existing commitments do not conflict.",
            severity="info",
        )

    passed = total_debt_to_income(application, policy) <= dti_ceiling_for(
        application, policy
    )
    detail = (
        f"A {application.term_months}-month term on top of "
        f"{_money(total_debt_service(application))} of existing monthly repayments "
        "leaves little room if income drops."
    )
    return _check(
        "TERM_DEBT",
        passed,
        "Term and existing debt",
        detail,
        severity="warning" if not passed else "info",
    )


def _assess_dependents(application: Application, policy: Policy) -> Assessment:
    """Dependents change what the income has to cover."""
    if application.dependents == 0:
        return _check(
            "DEPENDENTS",
            True,
            "Dependents",
            "No dependents declared.",
            severity="info",
        )

    essentials = essential_expenses(application) + application.monthly_rent_or_mortgage
    credited = total_credited_income(application, policy)
    buffer = essentials / credited if credited > 0 else 0.0

    passed = buffer <= 0.60
    detail = (
        f"{application.dependents} dependent(s) declared. Essential costs take "
        f"{_pct(buffer)} of credited income before any loan payment."
    )
    if not passed:
        detail += (
            " There is not enough left over for the loan. "
            "Reduce the essentials or the request."
        )
    return _check(
        "DEPENDENTS",
        passed,
        "Dependents",
        detail,
        severity="warning" if not passed else "info",
    )


def _assess_credit_history(application: Application, policy: Policy) -> Assessment:
    """A borrower with settled debt behind them is a different risk.

    A debt is settled when it still has a balance and is no longer
    being paid. The old test looked at `months_remaining == 0`,
    which is also the default for a live debt -- so every car loan
    on file was reported as a settled default.
    """
    settled = [
        d for d in application.debts if d.balance > 0 and d.monthly_payment <= 0
    ]
    if not settled:
        return _check(
            "CREDIT_HISTORY",
            True,
            "Credit history",
            "No settled debts on file.",
            severity="info",
        )

    names = ", ".join(d.name for d in settled[:3])
    total = sum(d.balance for d in settled)
    return _check(
        "CREDIT_HISTORY",
        False,
        "Credit history",
        f"Settled but unpaid debts on file: {names}, {_money(total)} outstanding. "
        "Check why they were settled before approving.",
        severity="warning",
    )


def _verdict(assessments: list[Assessment], application: Application, policy: Policy) -> Verdict:
    """Turn the assessments into a decision."""
    if any(a.blocking for a in assessments):
        return Verdict.DECLINE

    dti = total_debt_to_income(application, policy)
    if dti > policy.refer_dti_above:
        return Verdict.REFER

    if any(not a.passed for a in assessments):
        return Verdict.REFER

    return Verdict.APPROVE


def assess(application: Application, policy: Policy | None = None) -> Result:
    """Assess an application and explain the decision.

    The result carries the verdict, every rule that ran with its
    reasoning, the metrics that were calculated, and the amount the
    borrower could actually be advanced.
    """
    if policy is None:
        policy = Policy()

    assessments: list[Assessment] = [
        _assess_term(application, policy),
        _assess_income_cover(application, policy),
        _assess_dti(application, policy),
        _assess_lti(application, policy),
        _assess_savings(application, policy),
        _assess_stress(application, policy),
        _assess_repayment(application, policy),
        _assess_security(application, policy),
        _assess_credit_card(application, policy),
        _assess_term_and_debt_conflict(application, policy),
        _assess_dependents(application, policy),
        _assess_credit_history(application, policy),
    ]

    credited = total_credited_income(application, policy)
    payment = monthly_payment(
        application.requested_amount, application.annual_rate, application.term_months
    )

    metrics = {
        "credited_income": credited,
        "gross_annual_income": application.gross_annual_income,
        "net_annual_income": application.net_annual_income,
        "disposable_income": disposable_income(application, policy),
        "total_debt_service": total_debt_service(application),
        "dti": debt_to_income(application, policy),
        "total_dti": total_debt_to_income(application, policy),
        "lti": loan_to_income(application, policy),
        "repayment_to_income": repayment_to_income(application, policy),
        "savings_months": savings_in_months(application, policy),
    }

    result = Result(
        verdict=_verdict(assessments, application, policy),
        assessments=assessments,
        metrics=metrics,
        max_affordable_amount=maximum_affordable_amount(application, policy),
        monthly_payment=payment,
        stressed_payment=stressed_payment(
            application.requested_amount,
            application.annual_rate,
            application.term_months,
            policy.rate_stress_bps,
        ),
    )
    result.issues = [a.detail for a in result.blocking_failures]
    return result


def what_would_change_the_answer(
    application: Application, policy: Policy | None = None
) -> list[str]:
    """The concrete steps that would turn a decline into an approval.

    This is the part a borrower actually wants to hear. For each
    blocking failure it works out what would have to be different and
    whether it is achievable, so the answer is not just "no".
    """
    if policy is None:
        policy = Policy()

    result = assess(application, policy)
    if result.verdict != Verdict.DECLINE:
        return []

    steps: list[str] = []
    affordable = maximum_affordable_amount(application, policy)
    current_payment = monthly_payment(
        application.requested_amount, application.annual_rate, application.term_months
    )
    affordable_payment = monthly_payment(
        affordable, application.annual_rate, application.term_months
    )

    for assessment in result.blocking_failures:
        if assessment.code == "LTV":
            steps.append(
                "Increase the deposit. The property supports "
                f"{_money(application.property_value * 0.95)}, so a larger deposit "
                "brings the loan inside the ceiling."
            )
        elif assessment.code == "LTI" or assessment.code == "DTI":
            if affordable <= 0:
                steps.append(
                    "There is no room in the income for a loan of this size. "
                    "Repaying existing debt, reducing the essentials, or adding "
                    "income the lender will credit are the routes to a decision."
                )
            elif affordable < application.requested_amount:
                steps.append(
                    f"Reduce the request from {_money(application.requested_amount)} to "
                    f"about {_money(affordable)}. That brings the payment to "
                    f"{_money(affordable_payment)} a month, down from {_money(current_payment)}."
                )
        elif assessment.code == "SAVINGS":
            essentials = (
                essential_expenses(application) + application.monthly_rent_or_mortgage
            )
            needed = essentials * policy.min_savings_months - application.savings
            steps.append(
                f"Build savings to {_money(essentials * policy.min_savings_months)}. "
                f"That is about {_money(needed)} more than the "
                f"{_money(application.savings)} on file."
            )
        elif assessment.code == "TERM":
            steps.append(
                f"Shorten the term to {product_max_term(application.product)} months or fewer, "
                "or apply for a product with a longer term."
            )
        elif assessment.code == "INCOME_COVER":
            steps.append(
                f"Reduce the amount requested. Policy allows up to "
                f"{policy.max_income_multiple:.1f} times credited income, which is "
                f"{_money(total_credited_income(application, policy) * 12 * policy.max_income_multiple)}."
            )
        elif assessment.code == "STRESS":
            steps.append(
                "Reduce the term or the amount. The payment only works if rates hold, "
                "and a stress of "
                f"{policy.rate_stress_bps / 100:.1f} percentage points breaks it."
            )
        elif assessment.code == "REPAYMENT":
            steps.append(
                "Extend the term or reduce the amount so this loan's payment "
                "fits inside a third of credited income."
            )
        elif assessment.code == "SECURITY":
            steps.append(
                "Offer security for the loan, or reduce the existing repayments "
                "so the total comes inside the band for the product."
            )
        else:
            steps.append(f"Resolve: {assessment.title}. {assessment.detail}")

    # The same step can be suggested by two rules. Say it once.
    unique: list[str] = []
    for step in steps:
        if step not in unique:
            unique.append(step)
    return unique


def income_breakdown(application: Application, policy: Policy | None = None) -> list[dict]:
    """How each income stream was treated, and why.

    A borrower who is told their income was counted at half wants to
    know which stream and why, so the decision can be challenged.
    """
    if policy is None:
        policy = Policy()

    rows: list[dict] = []
    for income in application.incomes:
        credited = credited_income(income, policy)
        rows.append(
            {
                "source": income.source,
                "employment": income.employment.value,
                "stability": income.stability.value,
                "monthly_gross": income.monthly_gross,
                "monthly_net": income.monthly_net,
                "years_in_role": income.years_in_role,
                "credited": credited,
                "share": credited / income.monthly_net if income.monthly_net > 0 else 0.0,
            }
        )
    return rows


def products_available(application: Application, policy: Policy | None = None) -> list[str]:
    """Which products this borrower could be offered.

    Run against the maximum affordable amount, so this is what a
    lender would actually put in front of the customer.
    """
    if policy is None:
        policy = Policy()

    results: list[str] = []

    for product in ProductType:
        if not _product_suits_applicant(product, application):
            continue
        term = min(product_max_term(product), policy.max_term_months)
        if term <= 0:
            continue
        # A mortgage runs until the end of the working life. Offering
        # a 300-month mortgage to someone who is 71 is offering them
        # a loan they will never finish, so the term is capped at the
        # years of service left before retirement.
        if product is ProductType.MORTGAGE:
            term = min(term, max(0, (65 - application.age)) * 12)
            if term <= 0:
                continue
        # The affordable amount is worked out for this product and
        # this term. A longer term spreads the same payment over more
        # months, so more can be borrowed, and each product has its
        # own debt service ceiling. One number for the whole shelf
        # would say the term and the product make no difference, and
        # they are the two things that decide the answer.
        affordable = maximum_affordable_amount(
            application, policy, product=product, term_months=term
        )
        if affordable <= 0:
            continue
        results.append(
            f"{product.value}: up to {_money(affordable)} over {term} months"
        )
    return results


def _product_suits_applicant(product: ProductType, application: Application) -> bool:
    """Whether this product makes sense for this borrower.

    Offering a bridge loan to someone on a pension, or a business loan
    to someone with no business, is noise. The borrower only wants to
    hear about the products they could actually take.
    """
    if product is ProductType.BRIDGE:
        # A bridge loan finances a purchase that completes later. It
        # is a business product, and it is not for a retiree.
        if application.age >= 60:
            return False
        if application.dependents > 0:
            return False

    if product is ProductType.BUSINESS:
        # A business loan needs an income the lender will credit. A
        # pension or a salary alone does not qualify.
        if all(
            income.employment in (EmploymentType.RETIRED, EmploymentType.INVESTMENT)
            for income in application.incomes
        ):
            return False

    if product is ProductType.AUTO:
        # An auto loan needs a car. There is no vehicle on the
        # application, so this is only worth offering when the
        # borrower already has other vehicle debt.
        if not any(debt.name.lower().find("car") >= 0 for debt in application.debts):
            return False

    return True
