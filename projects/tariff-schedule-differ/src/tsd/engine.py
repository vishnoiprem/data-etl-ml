"""The judgement: what changed between two schedules, and what the
change is worth.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *checked* rather than assumed:

- a **change in the schedule is not a change in the money** until you
  know what the business imports under that line;
- a **rate change and a measure change are different things**. A
  measure is charged on top of the rate and a preference does not
  reduce it, so a line whose rate came down can still cost more;
- a **line that was removed** is not a saving of the duty that was
  paid on it -- it is a block, because nothing can be imported under
  it any more;
- a **line that was added** is not a cost, because nothing was
  imported under it before; and
- the **preferential rate only applies to shipments that qualify**,
  so a change to it is worth nothing on trade that does not
  qualify.
"""

from __future__ import annotations

from .model import (
    Book,
    ChangeKind,
    Impact,
    LineChange,
    LineImpact,
    Policy,
    Schedule,
    ScheduleLine,
    TradeLine,
)

#: How close two rates have to be before they are the same. A rate
#: is a share and a share is not a measurement, so a rate that moved
#: by a ten-thousandth did not move.
RATE_EPSILON = 1e-9


def _rate_changed(old: ScheduleLine, new: ScheduleLine) -> bool:
    """Whether the ordinary rate moved."""
    return abs(old.rate - new.rate) > RATE_EPSILON


def _preference_changed(old: ScheduleLine, new: ScheduleLine) -> bool:
    """Whether the preferential rate moved.

    A line that had no preferential rate and now has one is a change,
    and so is the other way round.
    """
    old_rate = old.preferential_rate
    new_rate = new.preferential_rate
    if old_rate is None and new_rate is None:
        return False
    if old_rate is None or new_rate is None:
        return True
    return abs(old_rate - new_rate) > RATE_EPSILON


def _measure_changed(old: ScheduleLine, new: ScheduleLine) -> bool:
    """Whether the additional measure moved."""
    return abs(old.additional_measure - new.additional_measure) > RATE_EPSILON


def _describe_change(
    kind: ChangeKind,
    old: ScheduleLine | None,
    new: ScheduleLine | None,
    rate_change: float,
    preference_change: float,
    measure_change: float,
) -> str:
    """Why the change is what it is, in a sentence.

    The order here is the order the kinds are decided in, so the
    sentence and the kind cannot disagree.
    """
    if kind is ChangeKind.ADDED:
        return (
            f"{new.code} is new to the schedule, carrying"
            f" {new.rate * 100:g}%"
        )

    if kind is ChangeKind.REMOVED:
        return (
            f"{old.code} has been removed from the schedule, so nothing can"
            f" be imported under it any more"
        )

    if kind is ChangeKind.RESTRICTED:
        return (
            f"{new.code} is now on the restricted list, so it cannot be"
            f" imported without a licence whatever the rate"
        )

    if kind is ChangeKind.UNRESTRICTED:
        return (
            f"{new.code} has come off the restricted list, so it can be"
            f" imported without a licence again"
        )

    if kind is ChangeKind.MEASURE_ADDED:
        return (
            f"{new.code} now carries an additional measure of"
            f" {new.additional_measure * 100:g}%, which a preference does"
            f" not reduce"
            + _rate_movement(old, new, rate_change)
        )

    if kind is ChangeKind.MEASURE_REMOVED:
        return (
            f"{new.code} no longer carries the additional measure of"
            f" {old.additional_measure * 100:g}%"
            + _rate_movement(old, new, rate_change)
        )

    if kind is ChangeKind.MEASURE_CHANGED:
        return (
            f"the additional measure on {new.code} has changed from"
            f" {old.additional_measure * 100:g}% to"
            f" {new.additional_measure * 100:g}%"
            + _rate_movement(old, new, rate_change)
        )

    if kind is ChangeKind.RATE_UP:
        return (
            f"the rate on {new.code} has gone from {old.rate * 100:g}% to"
            f" {new.rate * 100:g}%"
        )

    if kind is ChangeKind.RATE_DOWN:
        return (
            f"the rate on {new.code} has come down from {old.rate * 100:g}% to"
            f" {new.rate * 100:g}%"
        )

    if kind is ChangeKind.PREFERENCE_CHANGED:
        return (
            f"the preferential rate on {new.code} has changed from"
            f" {old.preferential_rate * 100:g}% to"
            f" {new.preferential_rate * 100:g}%"
        )

    if kind is ChangeKind.DESCRIPTION_CHANGED:
        return (
            f"{new.code} is now described as {new.description}, where it"
            f" used to be {old.description}"
        )

    return f"{new.code if new else old.code} has not changed"


def _rate_movement(
    old: ScheduleLine,
    new: ScheduleLine,
    rate_change: float,
) -> str:
    """A note about the ordinary rate, when it moved too.

    A measure change and a rate change can happen together, and when
    they do the measure change is the one that gets said. The rate
    movement has to be said as well, because a line whose rate came
    down and a measure went on top of it can cost more than before.
    """
    if abs(rate_change) <= RATE_EPSILON:
        return ""
    direction = "up" if rate_change > 0 else "down"
    return (
        f" -- and the rate itself has come {direction} from"
        f" {old.rate * 100:g}% to {new.rate * 100:g}%"
    )


def classify(old: ScheduleLine | None, new: ScheduleLine | None) -> LineChange:
    """Work out what happened to one line."""
    if old is None and new is None:
        raise ValueError("a line has to be in at least one schedule")

    if old is None:
        return LineChange(
            code=new.code,
            new_description=new.description,
            new_line=new,
            kind=ChangeKind.ADDED,
            reason_text=_describe_change(ChangeKind.ADDED, old, new, 0.0, 0.0, 0.0),
        )

    if new is None:
        return LineChange(
            code=old.code,
            old_description=old.description,
            old_line=old,
            kind=ChangeKind.REMOVED,
            reason_text=_describe_change(ChangeKind.REMOVED, old, new, 0.0, 0.0, 0.0),
        )

    rate_change = new.rate - old.rate
    old_pref = old.preferential_rate or 0.0
    new_pref = new.preferential_rate or 0.0
    preference_change = new_pref - old_pref
    measure_change = new.additional_measure - old.additional_measure

    if old.restricted and not new.restricted:
        kind = ChangeKind.UNRESTRICTED
    elif new.restricted and not old.restricted:
        kind = ChangeKind.RESTRICTED
    elif _measure_changed(old, new):
        if old.additional_measure == 0.0:
            kind = ChangeKind.MEASURE_ADDED
        elif new.additional_measure == 0.0:
            kind = ChangeKind.MEASURE_REMOVED
        else:
            kind = ChangeKind.MEASURE_CHANGED
    elif _rate_changed(old, new):
        kind = ChangeKind.RATE_UP if rate_change > 0 else ChangeKind.RATE_DOWN
    elif _preference_changed(old, new):
        kind = ChangeKind.PREFERENCE_CHANGED
    elif old.description != new.description:
        kind = ChangeKind.DESCRIPTION_CHANGED
    else:
        kind = ChangeKind.UNCHANGED

    return LineChange(
        code=new.code,
        old_description=old.description,
        new_description=new.description,
        old_line=old,
        new_line=new,
        kind=kind,
        rate_change=rate_change,
        preference_change=preference_change,
        measure_change=measure_change,
        reason_text=_describe_change(
            kind, old, new, rate_change, preference_change, measure_change
        ),
    )


def _duty_for(line: ScheduleLine, trade: TradeLine) -> float:
    """The duty on a trade line under one schedule.

    The preferential rate applies only to trade that qualifies for
    it. The additional measure is charged on top of whichever rate
    applies, because a preference does not reduce it.
    """
    if trade.qualifies and line.preferential_rate is not None:
        rate = line.preferential_rate
    else:
        rate = line.rate
    return trade.value * (rate + line.additional_measure)


def _impact_for(change: LineChange, trade: TradeLine | None) -> LineImpact:
    """What one change is worth to the business.

    A change to a line the business does not import is worth nothing.
    That is not a neutral change -- it is a change that does not
    touch this business at all, and the report has to say which it
    is.
    """
    if change.kind is ChangeKind.UNCHANGED:
        return LineImpact(
            change=change,
            trade=trade,
            impact=Impact.NEUTRAL,
            money=0.0,
            reason_text="the line has not changed",
        )

    if trade is None or trade.value <= 0:
        return LineImpact(
            change=change,
            impact=Impact.NOTHING_DOES,
            money=0.0,
            reason_text=(
                f"nothing is imported under {change.code}, so the change"
                f" does not touch this business"
            ),
        )

    if change.kind is ChangeKind.REMOVED:
        return LineImpact(
            change=change,
            trade=trade,
            impact=Impact.BLOCKS,
            money=0.0,
            old_duty=_duty_for(change.old_line, trade),
            new_duty=0.0,
            reason_text=(
                f"{trade.value:,.2f} of trade under {change.code} cannot be"
                f" imported at all, because the line has been removed"
            ),
        )

    if change.kind is ChangeKind.RESTRICTED:
        return LineImpact(
            change=change,
            trade=trade,
            impact=Impact.BLOCKS,
            money=0.0,
            old_duty=_duty_for(change.old_line, trade),
            new_duty=_duty_for(change.new_line, trade),
            reason_text=(
                f"{trade.value:,.2f} of trade under {change.code} now needs a"
                f" licence to be imported"
            ),
        )

    if change.kind is ChangeKind.ADDED:
        # Nothing was imported under the line before, so there is no
        # old duty to compare against. The change costs nothing; it
        # only opens a door.
        return LineImpact(
            change=change,
            trade=trade,
            impact=Impact.NEUTRAL,
            money=0.0,
            old_duty=0.0,
            new_duty=_duty_for(change.new_line, trade),
            reason_text=(
                f"{change.code} is new to the schedule, so the"
                f" {trade.value:,.2f} of trade under it is not a change in"
                f" what the business owes"
            ),
        )

    old_duty = _duty_for(change.old_line, trade)
    new_duty = _duty_for(change.new_line, trade)
    money = new_duty - old_duty

    if abs(money) <= RATE_EPSILON:
        # The line moved but the money did not. That happens when the
        # change was to the rate a shipment that qualifies does not
        # pay, or to a description.
        return LineImpact(
            change=change,
            trade=trade,
            impact=Impact.NEUTRAL,
            money=0.0,
            old_duty=old_duty,
            new_duty=new_duty,
            reason_text=(
                f"the line has changed, but the duty on"
                f" {trade.value:,.2f} of trade under it is the same either way"
            ),
        )

    if money > 0:
        return LineImpact(
            change=change,
            trade=trade,
            impact=Impact.COSTS_MONEY,
            money=money,
            old_duty=old_duty,
            new_duty=new_duty,
            reason_text=(
                f"the change costs {money:,.2f} on {trade.value:,.2f} of trade"
                f" under {change.code}"
            ),
        )

    return LineImpact(
        change=change,
        trade=trade,
        impact=Impact.SAVES_MONEY,
        money=money,
        old_duty=old_duty,
        new_duty=new_duty,
        reason_text=(
            f"the change saves {-money:,.2f} on {trade.value:,.2f} of trade"
            f" under {change.code}"
        ),
    )


def diff(
    old_schedule: Schedule,
    new_schedule: Schedule,
    trade: tuple[TradeLine, ...],
    policy: Policy | None = None,
) -> Book:
    """Compare two schedules and say what the change is worth."""
    policy = policy or Policy()

    old_lines = old_schedule.by_code()
    new_lines = new_schedule.by_code()
    trade_by_code = {t.code: t for t in trade}

    codes = sorted(set(old_lines) | set(new_lines))

    impacts: list[LineImpact] = []
    for code in codes:
        change = classify(old_lines.get(code), new_lines.get(code))
        impacts.append(_impact_for(change, trade_by_code.get(code)))

    # The lines that matter come first: the ones that cost money, then
    # the ones that save money, then the ones that block.
    order = {
        Impact.BLOCKS: 0,
        Impact.COSTS_MONEY: 1,
        Impact.SAVES_MONEY: 2,
        Impact.NEUTRAL: 3,
        Impact.NOTHING_DOES: 4,
        Impact.UNKNOWN: 5,
    }
    impacts.sort(
        key=lambda i: (order[i.impact], -abs(i.money), i.change.code),
    )

    return Book(
        old_schedule=old_schedule,
        new_schedule=new_schedule,
        trade=trade,
        policy=policy,
        impacts=tuple(impacts),
    )
