"""Turning a borrower into a score, a grade and a decision.

The scorecard says how many points each fact is worth. This says
which band each fact falls into, adds the points up, maps the total
onto a grade, and applies the policy.

The mapping from score to grade is where a lot of the value is, so it
is worth being explicit about. The scale is calibrated so that the
reference population sits in the middle. A grade is not a ranking
within the current book -- it is a statement about the risk, and a
bank's book can drift without the grades drifting with it. That is
exactly what the PSI monitoring exists to catch.
"""

from __future__ import annotations

import math

from .model import (
    Borrower,
    FactorResult,
    Financials,
    Industry,
    Policy,
    RiskBand,
    RiskGrade,
    Scorecard,
    ScorecardBand,
    ScoreResult,
    SectorRisk,
    YearsTrading,
)
from .scorecard import DEFAULT_SCORECARD


#: How risky the bank thinks each sector is.
SECTOR_RISK: dict[Industry, SectorRisk] = {
    Industry.TECHNOLOGY: SectorRisk.LOW,
    Industry.HEALTHCARE: SectorRisk.LOW,
    Industry.PROFESSIONAL_SERVICES: SectorRisk.LOW,
    Industry.RETAIL: SectorRisk.MEDIUM,
    Industry.RESTAURANTS: SectorRisk.MEDIUM,
    Industry.MANUFACTURING: SectorRisk.MEDIUM,
    Industry.WHOLESALE: SectorRisk.MEDIUM,
    Industry.PROFESSIONAL_SERVICES: SectorRisk.MEDIUM,
    Industry.AGRICULTURE: SectorRisk.MEDIUM,
    Industry.TRANSPORT: SectorRisk.MEDIUM,
    Industry.CONSTRUCTION: SectorRisk.HIGH,
    Industry.REAL_ESTATE: SectorRisk.HIGH,
}


#: The score at which each grade starts.
#:
#: A is the best, F the worst. The bounds are inclusive at the top
#: of each grade, so a score of exactly 400 is a B.
GRADE_BOUNDS: tuple[tuple[int, RiskGrade], ...] = (
    (480, RiskGrade.A),
    (400, RiskGrade.B),
    (320, RiskGrade.C),
    (250, RiskGrade.D),
    (180, RiskGrade.E),
    (0, RiskGrade.F),
)


def _band_for(bands: tuple[ScorecardBand, ...], value: float) -> ScorecardBand:
    """The band a value falls into.

    The bands are looked up in order and the first one that contains
    the value wins. The last band has to be open ended, or a value
    above every band would have nowhere to go.

    A value that lands exactly on a boundary belongs to the band
    *below* it, except where the boundary is zero and the band below
    it is the "not making a profit" band. A margin of exactly zero is
    not a small margin; it is no margin at all, and the scorecard
    says that case is worth nothing. With a plain half-open lookup
    that band could never be reached, which would leave the most
    important judgement in the scorecard as dead code.
    """
    # A band that is worth nothing and ends at zero takes a value of
    # exactly zero. It has to be checked first, or the band above it
    # would swallow the value and the zero band would never be
    # reached.
    for band in bands:
        if band.points == 0 and band.high == 0.0 and value == 0.0:
            return band

    for band in bands:
        if band.low <= value < band.high:
            return band
    return bands[-1]


def _category_for(
    categories: tuple, key: str
):
    """The band a named value falls into."""
    for band in categories:
        if band.key == key:
            return band
    return categories[-1]


def _documentation_count(borrower: Borrower) -> int:
    """How many pieces of supporting evidence the bank has."""
    count = 0
    if borrower.has_audited_accounts:
        count += 1
    if borrower.has_cash_flow_statements:
        count += 1
    if borrower.has_management_accounts:
        count += 1
    if borrower.has_trade_references:
        count += 1
    return count


def score_factors(
    borrower: Borrower, scorecard: Scorecard | None = None
) -> tuple[FactorResult, ...]:
    """What each factor contributed, and why."""
    if scorecard is None:
        scorecard = DEFAULT_SCORECARD

    financials = borrower.financials
    factors: list[FactorResult] = []

    leverage_value = financials.debt_to_assets
    band = _band_for(scorecard.bands["leverage"], leverage_value)
    factors.append(
        FactorResult(
            factor="leverage",
            band=band.name,
            points=band.points,
            value=leverage_value,
            description=band.description,
        )
    )

    cover_value = financials.interest_cover
    band = _band_for(scorecard.bands["coverage"], cover_value)
    factors.append(
        FactorResult(
            factor="coverage",
            band=band.name,
            points=band.points,
            value=cover_value,
            description=band.description,
        )
    )

    margin_value = financials.gross_margin
    band = _band_for(scorecard.bands["margin"], margin_value)
    factors.append(
        FactorResult(
            factor="margin",
            band=band.name,
            points=band.points,
            value=margin_value,
            description=band.description,
        )
    )

    history_value = borrower.years_trading_numeric
    band = _band_for(scorecard.bands["trading_history"], history_value)
    factors.append(
        FactorResult(
            factor="trading_history",
            band=band.name,
            points=band.points,
            value=history_value,
            description=band.description,
        )
    )

    documentation_value = float(_documentation_count(borrower))
    band = _band_for(scorecard.bands["documentation"], documentation_value)
    factors.append(
        FactorResult(
            factor="documentation",
            band=band.name,
            points=band.points,
            value=documentation_value,
            description=band.description,
        )
    )

    sector_risk = SECTOR_RISK.get(borrower.industry, SectorRisk.MEDIUM)
    band = _category_for(scorecard.categories["sector"], sector_risk.value)
    factors.append(
        FactorResult(
            factor="sector",
            band=sector_risk.value,
            points=band.points,
            value=float(sector_risk.rank),
            description=band.description,
        )
    )

    return tuple(factors)


def score_of(factors: tuple[FactorResult, ...]) -> int:
    """The total score."""
    return sum(f.points for f in factors)


def grade_for(score: int) -> RiskGrade:
    """Where the score lands on the grading scale."""
    for threshold, grade in GRADE_BOUNDS:
        if score >= threshold:
            return grade
    return RiskGrade.F


#: The score the probability curve is centred on.
#:
#: This is the score at which the calibration population sits, which
#: is the point where the curve puts a 5% probability of default --
#: roughly the through-the-cycle default rate of a well-run SME book.
PD_MIDPOINT_SCORE = 400

#: The probability of default at the calibration score.
PD_AT_MIDPOINT = 0.05

#: How sharply the curve turns around the midpoint.
#:
#: Calibrated against the grade boundaries rather than picked. A D
#: grade should read as a genuinely weak business, around 18% chance
#: of default; an E as poor, around 45%; an F as very high risk,
#: around 80%. Fitting a straight line through the log-odds of those
#: three points and the 5% midpoint gives this slope.
PD_SLOPE = 1.55


def probability_of_default(score: int) -> float:
    """The probability the borrower defaults, given the score.

    A logistic curve centred on the calibration score. At 400 the
    probability is 5%, which is roughly what a well-run SME book
    looks like. At the top of the scale it is under 1% and at the
    bottom it is above 90%.

    The curve is not a claim about the world; it is a way of
    translating a score into something a committee can talk about.
    The score is the model's output, and this is a reading of it.
    """
    # The log-odds of the calibration point, so the midpoint of the
    # curve sits at the midpoint probability rather than at 50%.
    midpoint_log_odds = math.log(PD_AT_MIDPOINT / (1.0 - PD_AT_MIDPOINT))

    # A high score means a low probability of default, so the score
    # enters the log-odds with a negative sign.
    scaled = (score - PD_MIDPOINT_SCORE) / 100.0
    log_odds = midpoint_log_odds - PD_SLOPE * scaled

    probability = 1.0 / (1.0 + math.exp(-log_odds))
    return round(min(0.99, max(0.001, probability)), 6)


def band_for(score: int, grade: RiskGrade, policy: Policy) -> RiskBand:
    """The decision the score leads to.

    The score decides, and the grade only breaks the tie between
    accepting and accepting with conditions. A grade at or worse than
    the policy's security threshold needs security whatever the score
    says, because the score is a summary and the grade is the
    committee's shorthand for the same judgement.

    The grade is checked before the referral threshold, and that
    ordering matters. The D grade starts at a score of 250 and the
    referral threshold is 320, so a borrower who scores 300 is a D.
    If the referral check came first, every D grade would be referred
    and the accept-with-conditions outcome could never happen at all.
    """
    if score < policy.decline_score:
        return RiskBand.DECLINE

    if score < policy.minimum_score:
        return RiskBand.DECLINE

    if grade.requires_security_above(policy.security_required_above):
        return RiskBand.ACCEPT_WITH_CONDITIONS

    if score < policy.refer_score:
        return RiskBand.REFER

    return RiskBand.ACCEPT


def maximum_facility(
    borrower: Borrower,
    grade: RiskGrade,
    policy: Policy,
    band: RiskBand | None = None,
) -> float:
    """The largest facility the policy allows this borrower.

    Four ceilings apply and the lowest one wins: what the turnover
    supports, what the exposure multiple allows, what the advance rate
    allows on the assets, and what the business can service.

    A declined borrower gets nothing. Reporting a facility limit for
    an application that is not going ahead invites someone to offer it
    anyway.
    """
    if band is RiskBand.DECLINE:
        return 0.0

    financials = borrower.financials

    turnover_ceiling = financials.revenue * policy.max_advance_rate

    # The exposure ceiling is on the bank's *total* exposure, not
    # just the new facility. A business the bank is already owed a
    # quarter of its turnover by cannot be given another quarter of it
    # without breaching the cap.
    #
    # It is the bank's own lending that counts. The borrower's other
    # debt -- suppliers, landlords, a factoring company -- is not this
    # bank's exposure, and treating it as such would refuse lending
    # to almost every business with working capital facilities.
    exposure_headroom = max(
        0.0,
        financials.revenue * policy.max_exposure_multiple
        - borrower.existing_bank_exposure,
    )

    asset_ceiling = financials.total_assets * policy.max_advance_rate

    # A weak grade needs security, and secured lending is a smaller
    # share of the balance sheet.
    if grade.requires_security_above(policy.security_required_above):
        secured_rate = policy.max_advance_rate * 0.6
        asset_ceiling = financials.total_assets * secured_rate

    # The servicing ceiling. A facility is repaid out of the business's
    # turnover, so the annual repayments on it have to be a fraction
    # of the turnover the business earns. A facility of F repaid over
    # T months costs F x 12 / T a year, and the policy says that may
    # be at most ``max_repayment_ratio`` of the turnover.
    #
    # The term is what makes this a real constraint. The same facility
    # is a light commitment over sixty months and a heavy one over
    # twelve, and a ceiling that ignored the term would wave through
    # the twelve-month version.
    repayment_ceiling = _repayment_ceiling(borrower, policy)

    return max(
        0.0,
        min(
            turnover_ceiling,
            exposure_headroom,
            asset_ceiling,
            repayment_ceiling,
        ),
    )


def _repayment_ceiling(borrower: Borrower, policy: Policy) -> float:
    """The largest facility the business can service.

    The annual repayments on the facility have to be within the
    policy's share of the turnover, and the annual repayments depend
    on the term the borrower asked for.
    """
    financials = borrower.financials
    if financials.revenue <= 0:
        return 0.0
    years = borrower.requested_term_months / 12.0
    if years <= 0:
        return 0.0
    annual_repayments_allowed = financials.revenue * policy.max_repayment_ratio
    return annual_repayments_allowed * years


def _reasons(
    factors: tuple[FactorResult, ...], grade: RiskGrade | None = None
) -> tuple[str, ...]:
    """What drove the score, worst first.

    The sector is not a reason. Every manufacturer and every
    consultancy is in a sector, and telling the best borrower in the
    book that the problem is that it is in a sector says nothing about
    whether it should be lent to. The sector affects the score; it is
    not a finding about this borrower.
    """
    weak = [f for f in factors if f.points <= 45 and f.factor != "sector"]
    weak.sort(key=lambda f: f.points)
    return tuple(f.description for f in weak)


def _conditions(
    borrower: Borrower,
    grade: RiskGrade,
    policy: Policy,
    financials: Financials,
) -> tuple[str, ...]:
    """What has to be true of the facility."""
    conditions: list[str] = []

    if grade.requires_security_above(policy.security_required_above):
        if borrower.is_sole_trader:
            # A sole trader has no shares and no company assets to
            # charge. The security is the person.
            conditions.append(
                "The facility must be secured by a personal guarantee from "
                "the proprietor."
            )
        else:
            conditions.append(
                "The facility must be secured by a first charge over the "
                "business assets."
            )

    if financials.interest_cover < policy.minimum_interest_cover:
        conditions.append(
            "The facility must be covered by a personal guarantee or a "
            "debenture, because the interest cover is below "
            f"{policy.minimum_interest_cover:.1f} times."
        )

    if borrower.years_trading_numeric < 2:
        conditions.append(
            "A full set of management accounts must be provided monthly "
            "until the business has two years of trading history."
        )

    if not borrower.has_audited_accounts:
        conditions.append(
            "The accounts must be audited before the facility is drawn."
        )

    if borrower.previous_defaults:
        conditions.append(
            "A search must be run against the borrower before the "
            "facility is offered."
        )

    if not borrower.is_related_to_existing_lender:
        conditions.append(
            "The borrower is not a customer of the bank, so the facility "
            "must be reviewed at the first renewal."
        )

    return tuple(conditions)


def _decline_conditions(
    borrower: Borrower, score: int, policy: Policy, no_room: bool = False
) -> tuple[str, ...]:
    """What has to be true before this borrower can be looked at again.

    A declined borrower does not get a list of conditions attached to
    a facility that is not going ahead. What they get is the reason
    for the decline and, where it applies, the thing that would have
    to change.

    The reason has to be the real one. A borrower who scores well but
    has no exposure headroom has not been turned down because of the
    score, and saying so would send the credit officer looking in the
    wrong place.
    """
    if no_room:
        conditions = [
            f"The score of {score} is high enough to lend on, but the policy "
            f"leaves no room for another facility on top of what the bank "
            f"is already owed, so the application is declined."
        ]
    elif score < policy.decline_score:
        conditions = [
            f"The score of {score} is below the {policy.decline_score} the "
            f"policy treats as an outright decline, so the application is "
            f"declined."
        ]
    else:
        conditions = [
            f"The score of {score} is below the minimum the policy allows, so "
            f"the application is declined."
        ]

    if borrower.previous_defaults:
        conditions.append(
            "The previous defaults have to be explained before the business "
            "can be looked at again."
        )

    if borrower.financials.interest_cover < policy.minimum_interest_cover:
        conditions.append(
            "The interest cover has to improve before the business can carry "
            "a facility of this size."
        )

    if not borrower.has_audited_accounts:
        conditions.append(
            "The accounts have to be audited before the business can be "
            "assessed properly."
        )

    return tuple(conditions)


def score_borrower(
    borrower: Borrower,
    policy: Policy | None = None,
    scorecard: Scorecard | None = None,
) -> ScoreResult:
    """Run the model over one borrower."""
    if policy is None:
        policy = Policy()
    if scorecard is None:
        scorecard = DEFAULT_SCORECARD

    factors = score_factors(borrower, scorecard)
    score = score_of(factors)
    grade = grade_for(score)
    probability = probability_of_default(score)
    band = band_for(score, grade, policy)
    facility = maximum_facility(borrower, grade, policy, band)

    no_room = False
    if band is not RiskBand.DECLINE and facility <= 0.0:
        # The business passes on its score but there is no room left
        # to lend. Accepting it with conditions and then offering
        # nothing is a decline with extra steps, so it is called a
        # decline.
        band = RiskBand.DECLINE
        no_room = True

    if band is RiskBand.DECLINE:
        conditions = _decline_conditions(borrower, score, policy, no_room)
    else:
        conditions = _conditions(borrower, grade, policy, borrower.financials)

    return ScoreResult(
        company_id=borrower.company_id,
        score=score,
        grade=grade,
        band=band,
        probability_of_default=probability,
        factors=factors,
        max_facility=facility,
        reasons=_reasons(factors),
        conditions=conditions,
        requested_amount=borrower.requested_amount,
    )
