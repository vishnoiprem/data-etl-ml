"""The judgement: where a quota stands, and what it is worth to the
business.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *checked* rather than assumed:

- the **forecast is measured against the headroom**, which is what is
  left *for this business*, not the quota limit and not what
  everybody has used;
- the **burn rate is measured against the days elapsed**, not the days
  in the period, because a business that used 60% of a quota in the
  first month of a year is on a very different pace from one that used
  60% over the year;
- a **quota that is breached is a block**, not a cost. There is no
  higher price for a quota that is used up;
- a **tariff-rate quota is not the same as an absolute quota**: goods
  over it can still be imported, at the ordinary rate, so it costs
  money rather than stopping trade; and
- a quota whose **period has ended** cannot be drawn on whatever the
  forecast says.
"""

from __future__ import annotations

from datetime import date

from .model import (
    Book,
    Policy,
    QuotaKind,
    QuotaLine,
    QuotaVerdict,
    Severity,
    Status,
    blocks_trade,
)

#: How close two quantities have to be before they are the same. A
#: quota is measured in units or in money and neither is a
#: measurement, so a difference of a ten-thousandth did not happen.
QUOTA_EPSILON = 1e-9


def _describe_quantity(line: QuotaLine, quantity: float) -> str:
    """A quantity, with its unit, the way a reader would write it."""
    return f"{quantity:,.2f} {line.quota.measure.value}"


def _expected_quantity(line: QuotaLine) -> float:
    """How much the business expects to draw.

    The forecast is in the quota's own measure. When the quota is
    measured in value it is the forecast's value that counts, and when
    it is measured in units it is the forecast's quantity. Getting
    this wrong would compare a forecast of 40,000 units against a
    headroom of 2,000,000 dollars.
    """
    if line.quota.measure.value == "value":
        return line.forecast.value if line.forecast else 0.0
    return line.forecast.quantity if line.forecast else 0.0


def _status_for(line: QuotaLine, policy: Policy) -> Status:
    """Where the quota stands.

    The order matters. A quota that has been breached is breached
    whatever the forecast says, and a quota whose period has ended is
    over whatever the forecast says.
    """
    quota = line.quota

    if line.consumed > quota.limit + QUOTA_EPSILON:
        return Status.BREACHED

    if quota.remaining_for_all <= QUOTA_EPSILON:
        return Status.EXHAUSTED

    if line.days_left <= 0:
        # The period is over. Nothing can be drawn on it, whatever
        # the forecast says.
        return Status.EXHAUSTED

    if line.available_to_business <= QUOTA_EPSILON:
        return Status.EXHAUSTED

    expected = _expected_quantity(line)
    if expected > line.available_to_business + QUOTA_EPSILON:
        # The forecast does not fit in what is left. How nearly the
        # quota is out decides how bad that is.
        shortfall = expected - line.available_to_business
        if line.available_to_business <= 0:
            return Status.EXHAUSTED
        # The share of the headroom that will still be there once the
        # forecast has been drawn against it.
        share_left = line.available_to_business / expected
        if share_left <= policy.tight_threshold:
            return Status.TIGHT
        return Status.WATCH

    # The forecast fits. The question is whether there is enough of the
    # quota left to matter, and whether there is enough time to use
    # it.
    if quota.remaining_for_all > 0:
        # The share of what is left for everyone that this business
        # can still draw on.
        share_of_remaining = line.available_to_business / quota.remaining_for_all
        if share_of_remaining <= 1.0 - policy.tight_threshold:
            return Status.TIGHT

    if line.days_left <= policy.notice_days:
        # The period is nearly over and there is still quota left, but
        # the business needs longer than that to find another source.
        return Status.WATCH

    # The forecast fits, but the forecast is not the only thing that
    # matters. A business that has been drawing at 28 units a day
    # with 100 units of headroom is three days from the wall, and a
    # report that calls that clear because the forecast happens to fit
    # is telling the reader the opposite of the truth.
    if line.daily_burn > 0:
        days_of_headroom = line.available_to_business / line.daily_burn
        if days_of_headroom <= policy.notice_days:
            # The quota runs out inside the notice period.
            return Status.TIGHT

    return Status.CLEAR


def _severity_for(status: Status, line: QuotaLine, policy: Policy) -> Severity:
    """How much the quota matters.

    The severity is about the *consequence*, and the consequence
    depends on what kind of quota it is. A tariff-rate quota that is
    nearly used up costs money on the goods that go over it. An
    absolute quota that is nearly used up stops the goods.
    """
    if status is Status.CLEAR:
        return Severity.NONE

    blocking = blocks_trade(line.quota.kind)

    if status is Status.EXHAUSTED:
        # A quota that is used up stops the goods if it is a hard cap.
        # A tariff-rate quota that is used up only means the goods
        # over the cap pay the ordinary rate, which is money and not
        # a stop, so it cannot be critical.
        return Severity.CRITICAL if blocking else Severity.HIGH

    if status is Status.BREACHED:
        # The business has already gone over. Whatever it imported
        # over the cap either cannot be released or has to be paid
        # for at the ordinary rate.
        return Severity.CRITICAL if blocking else Severity.HIGH

    if status is Status.TIGHT:
        return Severity.HIGH if blocking else Severity.MEDIUM

    if status is Status.WATCH:
        return Severity.MEDIUM if blocking else Severity.LOW

    return Severity.NONE


def _reason_for(
    status: Status,
    line: QuotaLine,
    policy: Policy,
    expected: float,
    shortfall: float,
) -> str:
    """Why the quota is what it is, in a sentence."""
    quota = line.quota

    if status is Status.BREACHED:
        over = line.consumed - quota.limit
        if not blocks_trade(quota.kind):
            return (
                f"the business has drawn {_describe_quantity(line, over)} more"
                f" than the quota of {_describe_quantity(line, quota.limit)}"
                f" allows, so that much is charged at the ordinary rate"
                f" rather than the preferential one"
            )
        return (
            f"the business has drawn {_describe_quantity(line, over)} more than"
            f" the quota of {_describe_quantity(line, quota.limit)} allows,"
            f" so it is already over the cap"
        )

    if status is Status.EXHAUSTED:
        if not blocks_trade(quota.kind):
            # A tariff-rate quota that is used up does not stop the
            # goods. Saying "there is nothing left" would be wrong,
            # because the goods are still importable.
            return (
                f"the preferential rate is no longer available:"
                f" {_describe_quantity(line, quota.remaining_for_all)} was"
                f" left after the other importers had drawn"
                f" {_describe_quantity(line, quota.used_by_all)}, and this"
                f" business has drawn {_describe_quantity(line, line.consumed)},"
                f" so anything over the cap is charged at the ordinary rate"
            )
        if quota.remaining_for_all <= QUOTA_EPSILON:
            # The quota is used up by the other importers. Saying
            # "used up by everyone" would be wrong twice over: the
            # number is only the other importers, and this business has
            # drawn its own share on top of it.
            return (
                f"the quota of {_describe_quantity(line, quota.limit)} has been"
                f" used up: the other importers have drawn"
                f" {_describe_quantity(line, quota.used_by_all)} and this"
                f" business {_describe_quantity(line, line.consumed)}, so there"
                f" is nothing left to draw on"
            )
        if line.days_left <= 0:
            return (
                f"the quota period ended on {quota.period_end.isoformat()},"
                f" so nothing more can be drawn on it"
            )
        return (
            f"there is nothing left for this business:"
            f" {_describe_quantity(line, quota.remaining_for_all)} was left"
            f" for the other importers and this business has drawn"
            f" {_describe_quantity(line, line.consumed)}"
        )

    if status is Status.TIGHT:
        days_of_headroom = (
            line.available_to_business / line.daily_burn if line.daily_burn > 0 else 0.0
        )
        if expected <= line.available_to_business and days_of_headroom > 0:
            # The forecast fits, but the pace does not. This is the
            # case the forecast alone would miss.
            return (
                f"only {_describe_quantity(line, line.available_to_business)} is"
                f" left for this business, and at the"
                f" {_describe_quantity(line, line.daily_burn)} a day the"
                f" business has been drawing, that runs out in"
                f" {days_of_headroom:,.0f} days"
            )
        # The forecast does not fit. The reason has to say how much of
        # it does not, because the reader is not going to do the
        # subtraction.
        if not blocks_trade(quota.kind):
            return (
                f"only {_describe_quantity(line, line.available_to_business)} is"
                f" left at the preferential rate and the forecast is"
                f" {_describe_quantity(line, expected)}, so"
                f" {_describe_quantity(line, shortfall)} of it is charged at"
                f" the ordinary rate"
            )
        return (
            f"only {_describe_quantity(line, line.available_to_business)} is"
            f" left for this business and the forecast is"
            f" {_describe_quantity(line, expected)}, so"
            f" {_describe_quantity(line, shortfall)} of it cannot be imported"
        )

    if status is Status.WATCH:
        if expected > 0 and shortfall > 0:
            return (
                f"the forecast of {_describe_quantity(line, expected)} does not"
                f" fit in the {_describe_quantity(line, line.available_to_business)}"
                f" left for this business --"
                f" {_describe_quantity(line, shortfall)} of it cannot be"
                f" imported"
            )
        return (
            f"the period ends in {line.days_left} days and the business needs"
            f" {policy.notice_days} days of notice to find another source"
        )

    return (
        f"{_describe_quantity(line, line.available_to_business)} is left for"
        f" this business and the forecast of {_describe_quantity(line, expected)}"
        f" fits inside it"
    )


def _action_for(status: Status, line: QuotaLine, shortfall: float) -> str:
    """What to do about it."""
    quota = line.quota

    if status is Status.BREACHED:
        if quota.kind is QuotaKind.ABSOLUTE:
            return (
                "find a way to release the goods already over the cap, or"
                " cover the shortfall from another source -- the quota does"
                " not allow any more"
            )
        return (
            "the goods over the cap have to be released at the ordinary rate"
            " rather than the preferential one, so work out what that costs"
        )

    if status is Status.EXHAUSTED:
        if quota.kind is QuotaKind.ABSOLUTE:
            return (
                "the quota is closed -- find another source, another tariff"
                " line, or another origin, because these goods cannot be"
                " imported until the period resets"
            )
        return (
            "the preferential rate is no longer available -- the goods can"
            " still come in, but at the ordinary rate"
        )

    if status is Status.TIGHT:
        # A tight quota whose forecast does not fit needs both
        # messages: the space has to be booked, and the part that does
        # not fit has to go somewhere else. Saying only "book the space"
        # would leave the reader with a plan that cannot work.
        if shortfall > 0:
            if quota.kind is QuotaKind.ABSOLUTE:
                return (
                    f"book the space now, and find another source for the"
                    f" {_describe_quantity(line, shortfall)} that does not fit"
                    f" -- only"
                    f" {line.available_to_business:,.2f} {quota.measure.value}"
                    f" is left for this business"
                )
            return (
                f"book the space now, and expect the"
                f" {_describe_quantity(line, shortfall)} that does not fit to"
                f" be charged at the ordinary rate"
            )
        if quota.kind is QuotaKind.ABSOLUTE:
            return (
                f"book the space now or slow down -- only"
                f" {line.available_to_business:,.2f} {quota.measure.value}"
                f" is left for this business"
            )
        return (
            f"the preferential rate will run out -- only"
            f" {line.available_to_business:,.2f} {quota.measure.value}"
            f" is left for this business"
        )

    if status is Status.WATCH and shortfall > 0:
        if quota.kind is QuotaKind.ABSOLUTE:
            return (
                f"the forecast does not fit -- {_describe_quantity(line, shortfall)}"
                f" of it cannot be imported, so find another source or cut it"
            )
        return (
            f"the forecast does not fit -- {_describe_quantity(line, shortfall)}"
            f" of it will be at the ordinary rate rather than the preferential one"
        )

    if status is Status.WATCH:
        return (
            f"the period ends in {line.days_left} days -- decide now whether"
            f" to use the quota or let it lapse"
        )

    return "nothing to do"


def _verdict_for(line: QuotaLine, policy: Policy) -> QuotaVerdict:
    """Work out where one quota stands."""
    status = _status_for(line, policy)
    severity = _severity_for(status, line, policy)
    expected = _expected_quantity(line)
    headroom = line.available_to_business

    shortfall = 0.0
    if expected > headroom and headroom >= 0:
        shortfall = expected - headroom

    days_of_headroom = 0.0
    if line.daily_burn > 0 and headroom > 0:
        days_of_headroom = headroom / line.daily_burn

    return QuotaVerdict(
        line=line,
        status=status,
        severity=severity,
        headroom=headroom,
        overdrawn=line.overdrawn,
        oversubscribed=line.oversubscribed,
        expected=expected,
        shortfall=shortfall,
        days_of_headroom_left=days_of_headroom,
        reason_text=_reason_for(status, line, policy, expected, shortfall),
        action_text=_action_for(status, line, shortfall),
    )


def assess(
    lines: tuple[QuotaLine, ...],
    policy: Policy | None = None,
    as_of=None,
) -> Book:
    """Work out where every quota stands."""
    policy = policy or Policy()

    verdicts = [_verdict_for(line, policy) for line in lines]

    # The quotas that matter come first. Severity is the first key,
    # not the status: two quotas can both be exhausted, and one of
    # them can stop the goods while the other only costs money. The
    # one that stops the goods is the worse of the two and has to
    # come first, because the reader works down the list.
    severity_order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    verdicts.sort(
        key=lambda v: (
            severity_order[v.severity],
            -abs(v.shortfall),
            v.quota.quota_id,
        )
    )

    return Book(
        lines=tuple(lines),
        verdicts=tuple(verdicts),
        policy=policy,
        as_of=as_of or (lines[0].as_of if lines else date.today()),
    )
