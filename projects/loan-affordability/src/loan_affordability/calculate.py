"""The arithmetic of affordability.

Three things live here:

- the monthly payment on a loan, which is an annuity
- how much of the income a lender should believe
- the ratios that decide whether the numbers work

Everything else is the report.
"""

from __future__ import annotations

from .model import (
    Application,
    Income,
    IncomeStability,
    Policy,
    ProductType,
)


def monthly_payment(principal: float, annual_rate: float, term_months: int) -> float:
    """The monthly payment on an amortising loan.

    This is the standard annuity formula:

        p = P * r / (1 - (1 + r)^-n)

    where r is the monthly rate and n the number of payments.

    Two edge cases matter. A zero-interest loan is just the principal
    divided by the term, and the formula divides by zero at r = 0.
    And a single-payment loan has no annuity at all.
    """
    if principal <= 0:
        return 0.0
    if term_months <= 0:
        raise ValueError("term must be positive")

    if annual_rate == 0:
        return principal / term_months

    r = annual_rate / 12
    return principal * r / (1 - (1 + r) ** (-term_months))


def total_interest(principal: float, annual_rate: float, term_months: int) -> float:
    """How much interest the loan costs over its life."""
    return monthly_payment(principal, annual_rate, term_months) * term_months - principal


def stressed_payment(
    principal: float, annual_rate: float, term_months: int, stress_bps: float
) -> float:
    """The payment if the rate rose by the stress amount.

    A lender who approves at today's rate and the rate moves up two
    percentage points is approving a loan the borrower cannot service.
    The stress test is what stops that.
    """
    stressed_rate = annual_rate + (stress_bps / 10_000)
    return monthly_payment(principal, stressed_rate, term_months)


#: How much of each income stream a lender should believe.
#:
#: The key is the share of the income that is counted. A salaried
#: job with a stable history is counted in full. A commission-only
#: salesperson in a volatile line of work is counted at a fraction,
#: because their last month is not a salary.
CREDIT_FACTORS: dict[IncomeStability, float] = {
    IncomeStability.VERY_STABLE: 1.00,
    IncomeStability.STABLE: 0.95,
    IncomeStability.VARIABLE: 0.75,
    IncomeStability.VOLATILE: 0.50,
}

#: The ratio reported when there is no credited income to divide by.
#:
#: A borrower whose income is credited at nothing has committed an
#: infinite share of it. The old sentinel was 1.0, which is exactly
#: 100% -- indistinguishable from a borrower who genuinely spends all
#: their income, and comfortably inside the 36% DTI ceiling. This is
#: far above any real ceiling, so the comparison fails loudly and the
#: report shows the application is not merely stretched but unbankable.
NO_CREDITED_INCOME_RATIO: float = 99.0


#: How long a borrower must have been in the role before a variable
#: income is credited at all.
#:
#: This is in months. The comparison it guards used to be written as
#: `years_in_role < 6`, which reads as six *years* of service but was
#: intended as six *months*. A contractor with eighteen months of
#: trading was credited at nothing, and the ratios that decide the
#: application all collapsed to their zero-income sentinel.
MINIMUM_VARIABLE_MONTHS_IN_ROLE: float = 6.0

#: A bonus has to be a pattern before it counts as income. Three years
#: in the role is long enough to see one.
MINIMUM_BONUS_YEARS_IN_ROLE: float = 3.0


def credited_income(income: Income, policy: Policy) -> float:
    """The monthly income a lender should count from this stream.

    Two adjustments. The first is the stability factor, which is a
    policy choice about how much of a variable income to believe. The
    second is a floor on the income multiple: nobody lends against
    six months of income that stopped.
    """
    factor = CREDIT_FACTORS[income.stability]

    # A bonus is not salary. It is counted at half and only if it has
    # been a pattern -- three years in the role is enough to see one.
    if income.is_variable_bonus:
        factor = min(factor, 0.50)
        if income.years_in_role < MINIMUM_BONUS_YEARS_IN_ROLE:
            factor = min(factor, 0.25)

    credited = income.monthly_net * factor

    # A borrower who has not been in the role long enough to have a
    # track record is not credited at all.
    if (
        income.years_in_role * 12 < MINIMUM_VARIABLE_MONTHS_IN_ROLE
        and income.stability in (IncomeStability.VARIABLE, IncomeStability.VOLATILE)
    ):
        credited = 0.0

    return credited


def total_credited_income(application: Application, policy: Policy) -> float:
    """The monthly income the lender counts."""
    return sum(credited_income(income, policy) for income in application.incomes)


def total_debt_service(application: Application) -> float:
    """What the borrower already pays each month on other debts."""
    return sum(debt.monthly_payment for debt in application.debts)


def credit_card_payments(application: Application) -> float:
    """The repayments on cards.

    Cards are treated differently from other debt. The balance on a
    card is not a loan the borrower chose; it is spending they have
    already done and have to repay. A lender who ignores the card
    repayments is lending against money that has already gone.
    """
    return sum(
        debt.monthly_payment for debt in application.debts if debt.is_credit_card
    )


def essential_expenses(application: Application) -> float:
    """The costs that do not go away.

    Only the essentials count. A discretionary expense can be cut;
    rent, utilities and childcare cannot.
    """
    return sum(
        expense.monthly_amount
        for expense in application.expenses
        if expense.is_essential
    )


def disposable_income(application: Application, policy: Policy) -> float:
    """What is left after everything.

    Credited income, less existing debt service, less the essentials,
    less the rent or the existing mortgage.
    """
    return (
        total_credited_income(application, policy)
        - total_debt_service(application)
        - essential_expenses(application)
        - application.monthly_rent_or_mortgage
    )


def debt_to_income(application: Application, policy: Policy) -> float:
    """Existing debt service over credited income.

    The existing repayments, not the new loan. This is the ratio that
    says how much of the income is already committed.
    """
    credited = total_credited_income(application, policy)
    if credited <= 0:
        return NO_CREDITED_INCOME_RATIO
    return total_debt_service(application) / credited


def loan_to_income(application: Application, policy: Policy) -> float:
    """The new loan over credited annual income.

    This is the "how much is this person asking for" ratio.
    """
    credited_annual = total_credited_income(application, policy) * 12
    if credited_annual <= 0:
        return NO_CREDITED_INCOME_RATIO
    return application.requested_amount / credited_annual


def total_debt_to_income(application: Application, policy: Policy) -> float:
    """Existing debt service plus the new payment, over credited income.

    This is the ratio that actually decides whether the borrower can
    service the new loan. The existing debt service is already in
    there; this is the same ratio including the new commitment.
    """
    credited = total_credited_income(application, policy)
    if credited <= 0:
        return NO_CREDITED_INCOME_RATIO
    new_payment = monthly_payment(
        application.requested_amount, application.annual_rate, application.term_months
    )
    return (total_debt_service(application) + new_payment) / credited


#: The debt service ceiling for each product.
#:
#: These are caps. They say how much debt service a product can carry,
#: and they can only tighten the lender's own limit -- never loosen it.
#:
#: A personal loan lender works to a tighter limit than a mortgage
#: lender, because the mortgage lender has a property behind the
#: second loan and the borrower is committing for twenty-five years
#: rather than five.
PRODUCT_DTI_CEILINGS: dict[ProductType, float] = {
    ProductType.MORTGAGE: 0.45,
    ProductType.PERSONAL: 0.36,
    ProductType.AUTO: 0.36,
    ProductType.BUSINESS: 0.40,
    ProductType.BRIDGE: 0.30,
}


def dti_ceiling_for(
    application: Application,
    policy: Policy,
    product: ProductType | None = None,
) -> float:
    """The debt service ceiling that applies to this application.

    The product can be overridden, because the ceiling is a property
    of the product and not of the application. A borrower being shown
    what they could borrow on a bridge has to be measured against the
    bridge's ceiling, not the one for the loan they applied for.

    Two ceilings apply and the tighter one binds: the lender's limit
    and the product's own ceiling. A product ceiling is a *cap* -- it
    can only tighten what the lender will do, never loosen it.

    The lender's limit is ``policy.max_dti``, except for a mortgage,
    which uses ``policy.max_mortgage_dti`` when the lender has set it.
    A mortgage is normally judged to a looser ratio than an unsecured
    loan, because the property stands behind the debt, and that
    difference is expressed as a separate, visible setting rather
    than as a special case buried in the maths.

    The mortgage used to return its product ceiling outright, so
    ``policy.max_dti`` was read by nothing at all for a mortgage. A
    lender whose policy said 30% was still approving mortgages at 45%
    -- and a mortgage is the product with the longest commitment and
    the most money at stake, so it is the last place a policy should
    be quietly dropped.

    The other way round is just as wrong. If the product ceiling simply
    replaced the lender's limit, then a lender who set ``max_dti`` to
    36% would find their mortgages judged to 45% without their ever
    asking for it. A limit the lender cannot see is not a limit. So
    the rule is: the product ceiling tightens the lender's limit, and
    a mortgage may be judged more loosely only where the lender has
    explicitly said so.
    """
    product = product if product is not None else application.product

    if product is ProductType.MORTGAGE and policy.max_mortgage_dti is not None:
        lender_limit = policy.max_mortgage_dti
    else:
        lender_limit = policy.max_dti

    return min(lender_limit, PRODUCT_DTI_CEILINGS[product])


def security_band_for(
    application: Application,
    policy: Policy,
    product: ProductType | None = None,
) -> float:
    """The band the security of the loan allows.

    The debt-to-income rule measures the total debt service against the
    lender's limit, capped by the product. This is a second, separate
    question: how much of the income may be committed when there is
    nothing to fall back on?

    A secured loan can be recovered from the asset, so it may use the
    whole product band. An unsecured loan cannot, so it is judged to a
    share of that band.

    The two rules measure the same ratio against different numbers,
    which is why they can disagree. Before this, the security rule
    measured it against the same ceiling as the debt-to-income rule,
    so it could never fail when that one passed. It repeated the
    answer in different words and told the reader that the lender had
    no asset to fall back on, as though it were a separate
    consideration.
    """
    product = product if product is not None else application.product
    band = PRODUCT_DTI_CEILINGS[product]
    if unsecured_or_secured(application) == "unsecured":
        band *= policy.unsecured_share
    return band


def maximum_affordable_amount(
    application: Application,
    policy: Policy,
    product: ProductType | None = None,
    term_months: int | None = None,
) -> float:
    """The most the lender could advance.

    Worked backwards from the disposable income: whatever is left
    after everything else is the most that can be spent on the new
    loan, and the annuity that produces that payment is the most
    that can be borrowed.

    The disposable income is not the only ceiling. The policy's DTI
    limit can bind first -- a borrower with a high existing mortgage
    has little disposable income but a hard ratio limit as well, and
    the answer is the smaller of the two. Taking only the disposable
    income overstated what could be advanced.

    The product and the term change the answer, so they can be
    overridden. A 24-month loan and a 300-month loan on the same
    income are not the same amount of money: the longer term spreads
    the same payment over more months, so less of it is principal
    each month and more can be borrowed. Offering one number for
    every product on the shelf says the term makes no difference, and
    it does.
    """
    disposable = disposable_income(application, policy)
    if disposable <= 0:
        return 0.0

    rate = application.annual_rate
    n = term_months if term_months is not None else application.term_months
    if n <= 0:
        return 0.0
    product = product if product is not None else application.product
    is_mortgage = product is ProductType.MORTGAGE

    def _principal_from_payment(payment: float) -> float:
        """The loan whose monthly payment is `payment`."""
        if rate == 0:
            return payment * n
        r = rate / 12
        # payment = P * r / (1 - (1 + r)^-n)
        # P = payment * (1 - (1 + r)^-n) / r
        return payment * (1 - (1 + r) ** (-n)) / r

    candidates = [_principal_from_payment(disposable)]

    # The DTI ceiling allows the new payment to be at most this much
    # of credited income, once the existing debt service is taken off.
    credited = total_credited_income(application, policy)
    if credited > 0:
        ceiling = dti_ceiling_for(application, policy, product)
        headroom = credited * ceiling - total_debt_service(application)
        if headroom <= 0:
            # The existing commitments already use up the whole DTI
            # allowance, so no new loan is affordable at all. The old
            # code skipped a negative headroom, which let the
            # disposable-income candidate stand and reported a loan
            # the borrower could not service.
            return 0.0
        candidates.append(_principal_from_payment(headroom))

    # The income multiple caps the principal directly.
    if credited > 0:
        multiple_cap = credited * 12 * policy.max_income_multiple
        candidates.append(multiple_cap)

    if is_mortgage:
        # A mortgage is capped against the property, not the income.
        # The loan-to-income ceiling does not apply to a house.
        if application.property_value > 0:
            candidates.append(application.property_value * 0.95)
    elif credited > 0:
        # The LTI ceiling caps the principal directly too.
        lti_cap = credited * 12 * policy.max_lti
        candidates.append(lti_cap)

    return max(0.0, min(candidates))


def savings_in_months(application: Application, policy: Policy) -> float:
    """How many months of essential costs the savings cover.

    A borrower with no savings is one bad month from default.
    """
    monthly_essentials = (
        essential_expenses(application) + application.monthly_rent_or_mortgage
    )
    if monthly_essentials <= 0:
        return float("inf")
    return application.savings / monthly_essentials


def repayment_to_income(application: Application, policy: Policy) -> float:
    """The new payment over credited income.

    Sometimes called the "repayment to income" ratio. A mortgage
    lender will not go much above a third.
    """
    credited = total_credited_income(application, policy)
    if credited <= 0:
        return NO_CREDITED_INCOME_RATIO
    new_payment = monthly_payment(
        application.requested_amount, application.annual_rate, application.term_months
    )
    return new_payment / credited


#: The longest term each product allows.
PRODUCT_MAX_TERMS: dict[ProductType, int] = {
    ProductType.MORTGAGE: 300,
    ProductType.PERSONAL: 120,
    ProductType.AUTO: 96,
    ProductType.BUSINESS: 84,
    ProductType.BRIDGE: 24,
}


def product_max_term(product: ProductType) -> int:
    """The longest term the product supports."""
    return PRODUCT_MAX_TERMS[product]


def unsecured_or_secured(application: Application) -> str:
    """Whether the loan is secured against something.

    A secured loan can fall back on the asset, so the lender can
    accept a higher ratio.
    """
    if application.product == ProductType.MORTGAGE:
        return "secured"
    if application.product == ProductType.AUTO:
        return "secured"
    if application.product == ProductType.BUSINESS:
        return "secured"
    return "unsecured"
