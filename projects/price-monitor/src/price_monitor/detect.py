"""
detect.py -- find what changed between two snapshots.

The core of a price monitor is the comparison. The rules:

- A price that moved by less than the noise threshold is not a
  change. Prices get adjusted by a dollar or two on billing systems
  that round, and reporting those as price changes trains people to
  ignore the monitor.
- A new plan is a change. A plan that disappears is a change. Both
  are usually more interesting than a price move.
- A plan that is *renamed* is not a new plan. "Starter" becoming
  "Starter (new)" with the same price is the same plan.
"""

from __future__ import annotations

import datetime as dt

from .model import ChangeType, PriceChange, PricePoint

#: Price moves smaller than this are treated as noise. A $5 move on
#: a $50 plan is 10%, which is a real change; a $0.50 move is not.
NOISE_THRESHOLD = 1.0

#: A price change is meaningful at this fraction of the old price.
#: Below it, the change is not worth waking anyone for.
NOTABLE_PCT = 0.05


def _normalise_name(name: str) -> str:
    """A looser name, for spotting a renamed plan."""
    cleaned = "".join(c for c in name.lower() if c.isalnum() or c.isspace())
    return " ".join(cleaned.split())


#: The noise threshold used when matching a renamed plan. A rename
#: does not change the price, so a move above this means it is a new
#: plan rather than a rename.
noise_threshold = NOISE_THRESHOLD


def _match_removed(
    old: PricePoint, current: list[PricePoint]
) -> PricePoint | None:
    """Find the current point that is the same plan as an old one.

    A plan that has been renamed still belongs to the same
    competitor, still has most of the same words in its name, and
    still costs the same. The price is what tells a rename apart
    from a genuinely new plan: "Pro" becoming "Pro (new)" at $899 is
    the same plan, and "Pro (new)" appearing at $179 alongside the
    existing "Pro" is a new plan.

    Matching on the name alone was wrong in both directions. It
    missed the new plan, and it would have matched a competitor who
    launched a cheaper version of their own plan.
    """
    target = _normalise_name(old.plan_name)
    for point in current:
        if point.competitor != old.competitor:
            continue
        if point.key == old.key:
            return point
        name = _normalise_name(point.plan_name)
        if name != target and target not in name and name not in target:
            continue
        # The name matches. It is the same plan only if the price
        # did not move.
        if abs(point.price - old.price) < noise_threshold:
            return point
    return None


def detect_changes(
    previous: list[PricePoint],
    current: list[PricePoint],
    observed_on: dt.date | None = None,
    noise_threshold: float = NOISE_THRESHOLD,
) -> list[PriceChange]:
    """Compare two snapshots and return what changed."""
    changes: list[PriceChange] = []
    current_by_key = {p.key: p for p in current}
    previous_by_key = {p.key: p for p in previous}

    for old in previous:
        new = current_by_key.get(old.key)
        if new is None:
            # The plan may have been renamed.
            new = _match_removed(old, current)

        if new is None:
            changes.append(
                PriceChange(
                    competitor=old.competitor,
                    plan_name=old.plan_name,
                    segment=old.segment,
                    change_type=ChangeType.REMOVED,
                    old_price=old.price,
                    new_price=None,
                    delta=-old.price,
                    pct_change=-1.0 if old.price else 0.0,
                    observed_on=observed_on or new.observed_on if new else observed_on,
                    old_features=old.features,
                    new_features=frozenset(),
                )
            )
            continue

        delta = new.price - old.price
        pct = delta / old.price if old.price else 0.0

        if abs(delta) < noise_threshold:
            change_type = ChangeType.UNCHANGED
        elif delta > 0:
            change_type = ChangeType.INCREASE
        else:
            change_type = ChangeType.DECREASE

        changes.append(
            PriceChange(
                competitor=old.competitor,
                plan_name=new.plan_name,
                segment=new.segment,
                change_type=change_type,
                old_price=old.price,
                new_price=new.price,
                delta=delta,
                pct_change=pct,
                observed_on=observed_on or new.observed_on,
                old_features=old.features,
                # If the new observation carries no feature list at
                # all, the features were not removed -- they were
                # simply not recorded. Treating that as a removal
                # made every un-recorded snapshot look like a
                # competitor stripped their plan.
                new_features=new.features if new.features else old.features,
            )
        )

    # The plans that were matched to an old plan. A plan in here has
    # already been reported, as a rename or as a change.
    matched_new = {
        (c.competitor, c.plan_name)
        for c in changes
        if c.plan_name in {p.plan_name for p in current if p.key[0] == c.competitor}
        and c.change_type != ChangeType.NEW
        and c.old_price is not None
    }

    for new in current:
        if new.key in previous_by_key:
            continue
        if (new.competitor, new.plan_name) in matched_new:
            # This is the renamed version of a plan that was already
            # matched up. Reporting it as new as well would
            # double-count it.
            continue
        changes.append(
            PriceChange(
                competitor=new.competitor,
                plan_name=new.plan_name,
                segment=new.segment,
                change_type=ChangeType.NEW,
                old_price=None,
                new_price=new.price,
                delta=new.price,
                pct_change=1.0,
                observed_on=observed_on or new.observed_on,
                old_features=frozenset(),
                new_features=new.features,
            )
        )

    return changes


def is_notable(change: PriceChange, notable_pct: float = NOTABLE_PCT) -> bool:
    """Whether a change is worth acting on.

    A price move counts when it is big enough to matter, or when it
    removes features -- losing a feature at the same price is a
    downgrade, and it matters even though the number did not move.
    """
    if change.change_type in {ChangeType.NEW, ChangeType.REMOVED}:
        return True

    # A downgrade is checked before the "unchanged" test, because a
    # feature removal at the same price is exactly the case where
    # nothing about the price changed and something important did.
    # Checking the price first reported every downgrade as
    # uninteresting.
    if change.features_removed:
        return True

    if change.change_type == ChangeType.UNCHANGED:
        return False
    return abs(change.pct_change) >= notable_pct
