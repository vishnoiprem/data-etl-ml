"""The judgement: what the plan pays, and what it rewards.

The obvious implementation of a commission plan is: add up the deals,
multiply by the rate, stop. It is short and it is wrong in six ways that
each cost money on their own.

**One. The rate is not the whole plan.** A plan with a draw has three
numbers in it, not one, and the one everybody quotes -- the percentage
-- is the one that tells you least. The draw is money already in the
seller's account that the business expects back, and it is not income
until it is earned.

**Two. A draw is a loan, and a loan is repaid before it is paid.** The
draw comes off the top of what the seller earns and only then is there
anything left. A payout that does not repay the draw is not a payout of
$2,000 -- it is $2,000 of which $2,000 was already yours.

**Three. The clawback is paid out of the next period, so it is a
liability of this one.** A deal that unwinds does not unmake the
commission the seller already banked; it makes the *next* payout
smaller. Reporting the payout and the clawback separately, both
positive, is how a business ends up owing more than it expected to.

**Four. Quota is measured on one number and the rate on another.** A
plan can measure quota on total contract value and pay commission on
first-year revenue. The rate then applies to a number that is not the
number that earned the band, and the seller's attainment is not the
attainment they think it is.

**Five. The rate applies to what was *booked*, but only what *closed*
counts against the quota that was already paid on.** A deal that
unwinds takes its commission with it. It does not take the rest of the
quarter's quota with it, because the quota was never met by a deal that
did not happen.

**Six. What the plan rewards is not what it pays.** A plan that pays
the same rate on the first dollar and the last rewards a seller who
lands one enormous deal over a seller who lands five. A plan with a
cliff pays nothing at all for the stretch between. Reading the plan
mechanically says what is owed; reading what it *rewards* says whether
it is the plan you meant to write.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from .model import (
    CENT,
    ClawbackType,
    CommissionPlan,
    Deal,
    DealStage,
    GuaranteeType,
    PlanType,
    RateBand,
    SellerCost,
)

#: The smallest share of the period's attainment at which a plan is
#: called to have moved the seller's behaviour. Below this, the plan
#: paid the same for the same work whatever the seller did.
BEHAVIOUR_FLOOR = Decimal("0.05")


def _money(amount: Decimal) -> Decimal:
    """Round an amount to the cent, away from zero.

    A rate multiplied by a value gives a number with an unbounded tail.
    That is not money, and carrying it into a share calculation
    compounds the error rather than rounding it.
    """
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _dollars(amount: Decimal) -> str:
    """An amount of money, for a sentence."""
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _percent(fraction: Decimal) -> str:
    """A fraction as a percentage, for a sentence."""
    return f"{fraction * 100:.1f}%"


@dataclass(frozen=True)
class BandApplication:
    """One band of a rate, and the money it produced.

    Attributes:
        threshold: The attainment at which the band starts.
        rate: The rate in the band.
        attainment: The attainment the band was reached at.
        value: The value the band was applied to.
        earned: The commission the band produced.
    """

    threshold: Decimal
    rate: Decimal
    attainment: Decimal
    value: Decimal
    earned: Decimal


@dataclass(frozen=True)
class SellerPosition:
    """What one seller is owed, and what they owe back.

    Attributes:
        seller: Who the position is for.
        booked_value: The value of the deals booked.
        basis_value: The value the rate was applied to.
        closed_value: The value of the deals that closed.
        attainment: The attainment against quota.
        quota_met: Whether the quota was met.
        gross_commission: The commission before the draw and the clawback.
        draw_repaid: How much of the draw was repaid this period.
        draw_outstanding: The draw still to be repaid.
        guarantee_top_up: The amount the payout was topped up by to reach
            a guaranteed floor.
        clawback_applied: The clawback taken out of this payout.
        payout: What is actually paid.
        bands: The bands applied, in order.
        effective_rate: The rate the payout really works out at.
        cost_of_time: What the seller's time cost the business.
        behaviour: How much the seller's behaviour moved the result.
        reasons: Why the position is what it is.
    """

    seller: str
    booked_value: Decimal
    basis_value: Decimal
    closed_value: Decimal
    attainment: Decimal
    quota_met: bool
    gross_commission: Decimal
    draw_repaid: Decimal
    draw_outstanding: Decimal
    guarantee_top_up: Decimal
    clawback_applied: Decimal
    payout: Decimal
    bands: tuple[BandApplication, ...] = ()
    effective_rate: Decimal = Decimal("0")
    cost_of_time: Decimal = Decimal("0")
    behaviour: Decimal = Decimal("0")
    reasons: list[str] = field(default_factory=list)

    @property
    def net_position(self) -> Decimal:
        """The payout after the clawback."""
        return self.payout


@dataclass(frozen=True)
class PlanPosition:
    """The whole plan, for one period.

    Attributes:
        plan: The plan the positions were computed against.
        positions: One position per seller.
        total_payout: What the business pays out.
        total_draw_outstanding: The draw the business is owed back.
        total_clawback: The clawback taken out of payouts.
        total_cost_of_time: What the sellers' time cost the business.
        total_guarantee_cost: What the guarantee top-ups cost the business.
        reasons: Why the position is what it is.
    """

    plan: CommissionPlan
    positions: tuple[SellerPosition, ...] = ()
    total_payout: Decimal = Decimal("0")
    total_draw_outstanding: Decimal = Decimal("0")
    total_clawback: Decimal = Decimal("0")
    total_cost_of_time: Decimal = Decimal("0")
    total_guarantee_cost: Decimal = Decimal("0")
    reasons: list[str] = field(default_factory=list)


def _won_deals(deals: list[Deal], seller: str | None = None) -> list[Deal]:
    """The deals that were won, whether or not they have held up."""
    out = []
    for deal in deals:
        if deal.stage != DealStage.WON:
            continue
        if seller is not None and deal.salesperson != seller:
            continue
        out.append(deal)
    return out


def _attainment(booked: Decimal, quota: Decimal) -> Decimal:
    """How far through quota the seller is.

    A quota of zero is met at anything, and there is nothing to divide
    by. A seller with no quota is at zero attainment, because there is
    no attainment to measure -- and the plan has to say so rather than
    divide by nothing.
    """
    if quota <= 0:
        return Decimal("0")
    return booked / quota


def _band_for(attainment: Decimal, bands: tuple[RateBand, ...]) -> RateBand | None:
    """The band the seller's attainment falls into."""
    chosen = None
    for band in bands:
        if attainment >= band.threshold:
            chosen = band
    return chosen


def _split_at_bands(
    value: Decimal,
    attainment: Decimal,
    bands: tuple[RateBand, ...],
) -> tuple[Decimal, list[BandApplication]]:
    """Apply the plan's bands to the value.

    A tiered plan pays a *marginal* rate: the value above each threshold
    is paid at that threshold's rate, and the value below the first
    threshold is paid at the base rate. That is what a tier means. The
    naive implementation pays the *top* rate on the whole value once
    the top threshold is reached, which hands the seller a bonus for
    every dollar they sold below the tier.

    The thresholds are multiples of the *quota*, so the value at the 2x
    threshold is twice the quota -- not twice the value sold. A seller
    who is at 1.5x quota has not reached the 2x band, and the money
    above one quota is paid at the 1x band rate however close to 2x
    they got. A seller below the first band has reached nothing, and
    everything they sold is paid at the base rate.

    The value here is the measure the rate is applied to, which may not
    be the measure the quota is measured on. The quota's worth on this
    measure is the value over the attainment, because the attainment
    says what fraction of the quota the seller reached and the value
    says what that fraction is worth here.

    Returns the value below the first band -- the base slice -- and the
    bands above it.
    """
    applied: list[BandApplication] = []
    if not bands:
        return value, applied

    ordered = sorted(bands, key=lambda b: b.threshold)

    # The value one quota's worth, on the measure the rate applies to.
    quota_value = value / attainment if attainment > 0 else Decimal("0")

    # The value below the first band, at the base rate.
    base_value = min(ordered[0].threshold * quota_value, value)
    lower_value = base_value

    # The value above one quota, up to the next band. A band pays for
    # the value *above* its threshold: the 1x band pays for everything
    # from one quota up to two quotas, and the 2x band pays for
    # everything above two quotas. A seller who reaches only the 1x
    # band is paid the 1x rate on everything above one quota, however
    # close to two quotas they got.
    for index, band in enumerate(ordered):
        if index + 1 < len(ordered):
            upper_value = min(ordered[index + 1].threshold * quota_value, value)
        else:
            upper_value = value
        slice_value = upper_value - lower_value
        # A band that was not reached has a slice of no width, because
        # the quota's worth is scaled by the attainment: a seller at
        # 1.5x quota has 1.5 quotas' worth of value, so the 2x band
        # starts beyond anything they sold. The check below is what
        # makes that true.
        if slice_value > 0 and attainment >= band.threshold:
            applied.append(
                BandApplication(
                    threshold=band.threshold,
                    rate=band.rate,
                    attainment=attainment,
                    value=_money(slice_value),
                    earned=_money(slice_value * band.rate),
                )
            )
            lower_value = upper_value
        if lower_value >= value:
            return _money(base_value), applied

    # The value above the last band reached is paid at the rate of the
    # last band reached -- the seller earns more only by reaching the
    # next band, not by getting closer to it.
    reached = _band_for(attainment, ordered)
    if reached is None:
        return _money(value), applied
    remaining = value - lower_value
    if remaining > 0:
        applied.append(
            BandApplication(
                threshold=reached.threshold,
                rate=reached.rate,
                attainment=attainment,
                value=_money(remaining),
                earned=_money(remaining * reached.rate),
            )
        )
    return _money(base_value), applied


def _value_at(threshold: Decimal, quota: Decimal, value: Decimal) -> Decimal:
    """The value of the work that sits at or below a threshold."""
    if quota <= 0:
        return Decimal("0")
    return min(threshold * quota, value)


def _gross_commission(
    plan: CommissionPlan,
    basis_value: Decimal,
    attainment: Decimal,
) -> tuple[Decimal, list[BandApplication]]:
    """The commission before the draw and the clawback.

    The rate that applies is the rate the seller's *attainment* earns,
    not the rate of the deal they happened to close. A seller who is
    over quota has earned the over-quota rate on everything they sold,
    because that is what the plan says.
    """
    if plan.plan_type == PlanType.FLAT:
        return _money(basis_value * plan.base_rate), []

    if plan.plan_type == PlanType.ON_TARGET:
        rate = plan.base_rate
        if plan.quota > 0 and attainment >= 1:
            rate = plan.on_target_rate
        return _money(basis_value * rate), []

    if plan.plan_type == PlanType.TIERED:
        base = plan.base_rate
        bands = plan.accelerator_bands
        if plan.quota <= 0:
            return _money(basis_value * base), []
        base_value, applied = _split_at_bands(
            basis_value, attainment, bands
        )
        base_earned = _money(base_value * base)
        total = base_earned
        for band in applied:
            total += band.earned
        # The base slice is shown as a band too, so the seller can see
        # the whole of their commission and not only the part that was
        # in a tier.
        applied.insert(
            0,
            BandApplication(
                threshold=Decimal("0"),
                rate=base,
                attainment=attainment,
                value=base_value,
                earned=base_earned,
            ),
        )
        return _money(total), applied

    # An accelerator plan: one rate for the whole value, set by the
    # band the attainment reaches. The point of an accelerator is that
    # it pays *more* on everything once you are over the line, which is
    # what makes a seller push past the line.
    band = _band_for(attainment, plan.accelerator_bands)
    if band is None:
        return _money(basis_value * plan.base_rate), []
    earned = _money(basis_value * band.rate)
    return earned, [
        BandApplication(
            threshold=band.threshold,
            rate=band.rate,
            attainment=attainment,
            value=_money(basis_value),
            earned=earned,
        )
    ]


def _draw_taken(
    plan: CommissionPlan,
    gross: Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    """How much of the draw is repaid, what is left, and the top-up.

    A *salary draw* is a loan. It is repaid out of what the seller
    earns, before anything is paid: a seller who earns $2,000 against a
    $3,000 outstanding draw is paid nothing and the draw falls to
    $1,000. A seller who earns $5,000 repays the $3,000 and is paid
    $2,000.

    A *draw guarantee* is a floor. The business promises the seller a
    minimum and tops the payout up to it. The money does not come back
    next period -- the business eats the shortfall -- so it is a cost,
    not a loan.

    These are different things and the naive implementation treats them
    the same way, which is how a guarantee ends up *subtracting* from
    the payout and leaving the seller to pay the business.
    """
    guarantee = plan.guarantee
    if guarantee.kind == GuaranteeType.NONE:
        return Decimal("0"), guarantee.outstanding, Decimal("0")
    if guarantee.outstanding <= 0:
        return Decimal("0"), Decimal("0"), Decimal("0")

    if guarantee.kind == GuaranteeType.DRAW:
        # A guaranteed floor: the payout is topped up to the draw and
        # the draw is settled. Nothing comes back next period.
        top_up = guarantee.outstanding - gross
        if top_up > 0:
            return Decimal("0"), Decimal("0"), _money(top_up)
        return Decimal("0"), Decimal("0"), Decimal("0")

    # A salary draw: the money is repaid out of the commission.
    repaid = min(gross, guarantee.outstanding)
    return _money(repaid), _money(guarantee.outstanding - repaid), Decimal("0")


def judge_seller(
    plan: CommissionPlan,
    deals: list[Deal],
    seller: str,
    cost: SellerCost | None = None,
) -> SellerPosition:
    """Work out what one seller is owed for the period."""
    reasons: list[str] = []

    won = _won_deals(deals, seller)
    booked_value = sum((d.booked_value for d in won), Decimal("0"))
    closed = [d for d in won if d.closed]
    # The commission is paid on what closed. The quota is measured on
    # what was booked, because that is the work the seller did and the
    # quota they were chasing. A deal that unwound takes its
    # commission with it -- that is the clawback -- but it does not
    # take the rest of the quarter's quota with it, because the quota
    # was never met by a deal that did not happen.
    basis_value = sum((d.basis_value for d in closed), Decimal("0"))
    closed_value = sum((d.booked_value for d in closed), Decimal("0"))
    unwound_value = booked_value - closed_value

    attainment = _attainment(booked_value, plan.quota)
    quota_met = plan.quota > 0 and booked_value >= plan.quota

    gross, bands = _gross_commission(plan, basis_value, attainment)

    draw_repaid, draw_outstanding, top_up = _draw_taken(plan, gross)

    clawback = plan.clawback.payable
    payout = _money(gross - draw_repaid + top_up - clawback)

    effective_rate = Decimal("0")
    if basis_value > 0:
        effective_rate = payout / basis_value

    cost_of_time = cost.period_cost if cost is not None else Decimal("0")

    behaviour = _behaviour(plan, basis_value, gross, payout)

    if plan.quota <= 0:
        reasons.append(
            "the plan has no quota, so there is no attainment to measure and "
            "no band to earn"
        )
    else:
        if quota_met:
            reasons.append(
                f"the seller is at {attainment:.1f}x quota, so the quota is met"
            )
        else:
            reasons.append(
                f"the seller is at {attainment:.1f}x quota, short of the "
                f"{_dollars(plan.quota)} quota, so the under-quota rate applies"
            )

    if unwound_value > 0:
        reasons.append(
            f"{_dollars(unwound_value)} of bookings did not hold up, so no "
            f"commission is paid on them and the quota is measured on what "
            f"was booked"
        )
    elif basis_value != booked_value:
        reasons.append(
            f"the quota is measured on {_dollars(booked_value)} of bookings but "
            f"the rate is applied to {_dollars(basis_value)}, so the seller can "
            f"meet the quota and still be paid on much less than they sold"
        )

    if plan.guarantee.kind == GuaranteeType.SALARY_DRAW:
        if draw_repaid > 0:
            reasons.append(
                f"{_dollars(draw_repaid)} of the draw is repaid out of this "
                f"payout, before the seller is paid anything"
            )
        if draw_outstanding > 0:
            reasons.append(
                f"{_dollars(draw_outstanding)} of the draw is still owed back "
                f"and will come out of a later period"
            )
    if plan.guarantee.kind == GuaranteeType.DRAW and top_up > 0:
        reasons.append(
            f"the payout is topped up by {_dollars(top_up)} to reach the "
            f"{_dollars(plan.guarantee.outstanding)} guarantee, which costs "
            f"the business the difference and does not come back"
        )

    if clawback > 0:
        reasons.append(
            f"{_dollars(clawback)} is clawed back out of this payout because a "
            f"booked deal unwound"
        )

    if payout <= 0 and gross > 0:
        reasons.append(
            f"the seller earned {_dollars(gross)} but is paid nothing, because "
            f"the draw and the clawback took all of it"
        )
    if payout < 0:
        reasons.append(
            f"the clawback is larger than the commission, so the seller owes "
            f"{_dollars(-payout)} back to the business"
        )

    if cost_of_time > 0:
        if payout < cost_of_time:
            # With a draw or a guarantee the business is paying the
            # difference as salary anyway, so this is a decision about
            # the size of the draw and not about the plan's rate. The
            # reason says so, because "the plan pays too little" is a
            # different conversation from "the draw is too big".
            if plan.guarantee.kind != GuaranteeType.NONE:
                reasons.append(
                    f"the payout of {_dollars(payout)} is less than the "
                    f"{_dollars(cost_of_time)} the seller's time cost the "
                    f"business, and the difference is carried by the "
                    f"{plan.guarantee.kind.value}, not by the commission rate"
                )
            else:
                reasons.append(
                    f"the payout of {_dollars(payout)} is less than the "
                    f"{_dollars(cost_of_time)} the seller's time cost the "
                    f"business over the period, so the business is paying "
                    f"{_dollars(cost_of_time - payout)} for the selling"
                )

    if behaviour < BEHAVIOUR_FLOOR and gross > 0:
        reasons.append(
            f"the plan moves the seller's behaviour by {_percent(behaviour)}, "
            f"which is not much: it pays the same for the same work whatever "
            f"the seller does"
        )

    return SellerPosition(
        seller=seller,
        booked_value=_money(booked_value),
        basis_value=_money(basis_value),
        closed_value=_money(closed_value),
        attainment=attainment,
        quota_met=quota_met,
        gross_commission=_money(gross),
        draw_repaid=_money(draw_repaid),
        draw_outstanding=_money(draw_outstanding),
        guarantee_top_up=_money(top_up),
        clawback_applied=_money(clawback),
        payout=payout,
        bands=tuple(bands),
        effective_rate=effective_rate,
        cost_of_time=_money(cost_of_time),
        behaviour=behaviour,
        reasons=reasons,
    )


def _behaviour(
    plan: CommissionPlan,
    basis_value: Decimal,
    gross: Decimal,
    payout: Decimal,
) -> Decimal:
    """How much the seller's behaviour moved the result.

    The measure is the gap between what the seller would have earned at
    the base rate and what they actually earned. A plan that pays the
    same rate on the first dollar and the last has a gap of zero: the
    seller gets the same money for the same behaviour no matter how
    well they did.

    The gap is measured against the payout, not the gross, because the
    payout is what the seller experiences. A plan whose gap is large
    but whose payout is small does not move behaviour; nobody changes
    what they do for a percentage of nothing.
    """
    if payout <= 0 or basis_value <= 0:
        return Decimal("0")
    base = plan.base_rate
    if base <= 0:
        return Decimal("0")
    at_base = basis_value * base
    gap = gross - at_base
    if gap <= 0:
        return Decimal("0")
    return gap / payout


def judge_plan(
    plan: CommissionPlan,
    deals: list[Deal],
    cost: SellerCost | None = None,
) -> PlanPosition:
    """Work out the whole plan for the period.

    The seller's time is a cost of the *seller*, not of the plan, so it
    is counted once per seller. Two sellers on one plan cost the
    business two sellers' worth of time, and one seller on two plans
    costs the business one seller's worth of time -- not two.
    """
    sellers = sorted({deal.salesperson for deal in deals})
    positions = tuple(
        judge_seller(plan, deals, seller, cost) for seller in sellers
    )

    total_payout = sum((p.payout for p in positions), Decimal("0"))
    total_draw = sum((p.draw_outstanding for p in positions), Decimal("0"))
    total_clawback = sum((p.clawback_applied for p in positions), Decimal("0"))
    total_cost = sum((p.cost_of_time for p in positions), Decimal("0"))
    total_guarantee = sum(
        (p.guarantee_top_up for p in positions), Decimal("0")
    )

    reasons: list[str] = []
    if total_draw > 0:
        reasons.append(
            f"{_dollars(total_draw)} of the draw is still outstanding across "
            f"the team and will come out of a later period"
        )
    if total_guarantee > 0:
        reasons.append(
            f"{_dollars(total_guarantee)} of the payout is the guarantee "
            f"top-up, which is money the business paid out on a deal that "
            f"was not sold"
        )
    if total_clawback > 0:
        reasons.append(
            f"{_dollars(total_clawback)} is clawed back out of this period's "
            f"payouts because booked deals unwound"
        )
    if total_cost > 0 and total_payout < total_cost:
        reasons.append(
            f"the plan pays {_dollars(total_payout)} against "
            f"{_dollars(total_cost)} of seller time, so it is paying below "
            f"the cost of the selling"
        )
    if not reasons:
        reasons.append(
            f"the plan pays {_dollars(total_payout)} against "
            f"{_dollars(total_cost)} of seller time, and there is nothing "
            f"outstanding"
        )

    return PlanPosition(
        plan=plan,
        positions=positions,
        total_payout=_money(total_payout),
        total_draw_outstanding=_money(total_draw),
        total_clawback=_money(total_clawback),
        total_cost_of_time=_money(total_cost),
        total_guarantee_cost=_money(total_guarantee),
        reasons=reasons,
    )


def realised_cost_of_time(cost: SellerCost) -> Decimal:
    """What the seller's time cost the business over the period."""
    return _money(cost.period_cost)
