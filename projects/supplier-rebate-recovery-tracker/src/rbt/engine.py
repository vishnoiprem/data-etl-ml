"""The judgement: what the business has earned from a supplier, and
whether it can still have it.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *priced* rather than assumed:

- a rebate is earned on qualifying spend, and spend the supplier does
  not pay a rebate on contributes nothing, to neither the tier nor the
  money;
- a rebate that was earned but never claimed is recoverable cash, and
  that is the money the tool exists to find;
- a rebate whose window has closed is not recoverable. It is money the
  business has already lost, and reporting it as money to claim sends
  somebody to chase something that cannot be chased;
- a rebate the business will probably not be paid in full is not worth
  its face value, and the tool says so rather than assuming the whole
  of it;
- a tier the business is close to reaching is worth naming, because
  spending a little more to reach it can be worth more than the rebate
  it unlocks;
- and a rebate too small to be worth an email is not worth claiming.
"""

from __future__ import annotations

from .model import (
    Agreement,
    Band,
    Book,
    Period,
    PeriodVerdict,
    Policy,
    Tier,
    Verdict,
)


def _reached_band(agreement: Agreement, qualifying_spend: float) -> Band | None:
    """The highest band the qualifying spend reached, if any.

    The bands are not assumed to be in order, and a band at the same
    threshold as another is not something the business gets to choose
    between: the highest rate wins, because that is what the agreement
    means.
    """
    reached = [b for b in agreement.bands if qualifying_spend >= b.threshold]
    if not reached:
        return None
    return max(reached, key=lambda b: (b.threshold, b.rate))


def _next_band(agreement: Agreement, qualifying_spend: float) -> Band | None:
    """The next band above where the business is, if there is one."""
    above = [b for b in agreement.bands if qualifying_spend < b.threshold]
    if not above:
        return None
    return min(above, key=lambda b: b.threshold)


def analyse(period: Period, agreement: Agreement, policy: Policy) -> PeriodVerdict:
    """Work out what one period of spending with a supplier is worth.

    The figures are all **a period**, unless the name says otherwise.
    """
    # Only the qualifying spend counts. Counting spend the supplier
    # pays no rebate on would inflate the tier and the rebate, and it
    # would do both in the same direction: the business would be told
    # it had reached a band it had not reached, and that the money was
    # bigger than it is.
    qualifying_spend = period.spend * agreement.qualifying_share

    band = _reached_band(agreement, qualifying_spend)
    earned = band.rate * qualifying_spend if band is not None else 0.0

    # The window to claim. It is open when there are days left. A
    # period with a negative number of days is a period whose window
    # closed.
    claimable = period.days_to_claim > 0

    # The money that can still be claimed is the money that was earned
    # and has not been lost to a closed window. A rebate past its
    # deadline is not recoverable: it is money the business has already
    # lost, and a tool that reports it as recoverable sends somebody to
    # chase something that cannot be chased.
    recoverable = 0.0
    if band is not None and claimable:
        recoverable = earned * policy.collection_rate

    if band is None:
        tier = Tier.NONE
    elif not claimable:
        tier = Tier.LAPSED
    else:
        tier = Tier.REACHED

    # Whether it is worth spending more to reach the next band. The
    # extra spend costs the business the spend itself, and buys the
    # rebate at the next band. The chase rate is the share of that
    # rebate the business believes it will collect.
    chase_spend: float | None = None
    chase_worth: float | None = None
    next_band = _next_band(agreement, qualifying_spend)
    if next_band is not None:
        # The extra *qualifying* spend needed. The business's own
        # spend includes the part that does not qualify, so the extra
        # total spend is larger than the extra qualifying spend.
        extra_qualifying = next_band.threshold - qualifying_spend
        if agreement.qualifying_share > 0:
            chase_spend = extra_qualifying / agreement.qualifying_share
        else:
            chase_spend = 0.0
        # What reaching the band is worth: the rebate at the new band,
        # less the rebate already earned at the old one, because the
        # business would have had the lower rebate anyway. Without
        # this the tool would claim that spending more earns the whole
        # rebate on all the spend, which it does not.
        already = band.rate * qualifying_spend if band is not None else 0.0
        gain = (next_band.rate * next_band.threshold - already) * policy.chase_rate
        # The extra spend is worth the gain only if the gain beats what
        # the business would have had from not chasing at all. The
        # business keeps the money it does not spend.
        chase_worth = gain - chase_spend

    reason_text = _reason_text(
        period, agreement, policy, band, earned, recoverable, tier,
        chase_spend, chase_worth,
    )

    return PeriodVerdict(
        period=period,
        agreement=agreement,
        policy=policy,
        qualifying_spend=qualifying_spend,
        reached_band=band,
        earned=earned,
        recoverable=recoverable,
        claimable=claimable,
        already_claimed=False,
        tier=tier,
        chase_spend=chase_spend,
        chase_worth=chase_worth,
        reason_text=reason_text,
    )


def _reason_text(
    period: Period,
    agreement: Agreement,
    policy: Policy,
    band: Band | None,
    earned: float,
    recoverable: float,
    tier: Tier,
    chase_spend: float | None,
    chase_worth: float | None,
) -> str:
    """Why the verdict is what it is, in a sentence.

    The reasons are different in kind, and a single sentence would
    flatten them: money that is owed and claimable is not the same as
    money that was lost to a deadline, and the reader needs to know
    which one they are looking at.

    The order here is the order the verdict uses, so the sentence and
    the verdict cannot disagree. A reason that contradicts the verdict
    it is printed under is worse than no reason at all.
    """
    if tier is Tier.LAPSED:
        return (
            f"the business earned {earned:,.2f} and did not claim it, and the"
            f" window closed {abs(period.days_to_claim)} days ago, so the money"
            f" is gone"
        )

    # A claim worth making comes first, because it is money.
    if recoverable >= policy.material_amount:
        return (
            f"the business earned {earned:,.2f} and has not claimed it, and"
            f" there are {period.days_to_claim} days left to claim it"
        )

    # Then the chase, which is worth more than the small claim it
    # would otherwise sit alongside.
    if chase_worth is not None and chase_worth > 0:
        return (
            f"spending {chase_spend:,.2f} more would reach the next tier and"
            f" be worth {chase_worth:,.2f}"
        )

    # Then a claim too small to chase on its own.
    if recoverable > 0:
        return (
            f"the business earned {earned:,.2f} and has not claimed it, but"
            f" that is less than the {policy.material_amount:,.2f} the business"
            f" says is worth chasing"
        )

    if chase_spend is not None:
        return (
            f"the business has not reached a tier, and spending"
            f" {chase_spend:,.2f} more would be worth less than it costs"
        )
    return "the business has not reached a tier and there is no higher one to reach"


def book(
    periods: tuple[tuple[Period, Agreement], ...],
    policy: Policy,
) -> Book:
    """Cost every period in the book, biggest recoverable amount first."""
    verdicts = tuple(
        sorted(
            (analyse(p, a, policy) for p, a in periods),
            key=lambda v: v.recoverable,
            reverse=True,
        )
    )
    return Book(verdicts=verdicts, policy=policy)
