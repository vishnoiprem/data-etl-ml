"""The judgement: what managing a category of spend would be worth.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *priced* rather than assumed:

- a gap on spend that is already under an agreement is not a gap,
  because the price has already been negotiated;
- a benchmark of a different thing is not a gap the business can take,
  because buying something else is a different purchase;
- a gap with nowhere to go is not addressable, because there is no
  supplier to go to;
- the business will not get the whole difference between what it pays
  and the benchmark, and the tool says so rather than assuming the
  whole of it;
- the remediation is a one-off cost and the saving is a run rate, so
  they are compared over the horizon and never against each other.
"""

from __future__ import annotations

from .model import (
    Benchmark,
    Category,
    CategoryVerdict,
    Gap,
    Plan,
    Policy,
    Verdict,
)

#: The benchmark qualities that are strong enough to act on. A
#: benchmark of a different product is a comparison, not an
#: alternative, and the difference between two different products is
#: not money the business can bank.
_USABLE_QUALITIES = {"same_product", "same_category"}


def _gap_per_unit(category: Category) -> float:
    """What one unit costs above the benchmark.

    Negative when the business is already paying less than the
    benchmark, which happens: the benchmark may be an old price, or a
    price from a supplier that does not do what this one does.
    """
    return category.actual_price - category.benchmark.price


def _blocked_reason(category: Category) -> str:
    """Why the gap cannot be closed, when it cannot.

    The reasons are different in kind and the reader has to be told
    which one applies, because they lead to different actions:

    - nothing is off contract, so there is nothing to manage;
    - the benchmark is not of the same thing, so the difference is not
      a saving at all;
    - there is no other supplier, so there is nowhere for the price to
      go;
    - the business is already paying less than the benchmark, so there
      is no gap;
    - the spend is a lump sum and the business has not said what share
      of it is addressable, so there is nothing to work from.

    An empty string means the gap can be closed.
    """
    if category.off_contract_share <= 0:
        return "the spend is already under an agreement, so the price has been negotiated"
    if category.lump_sum:
        if category.benchmark.addressable_share is None:
            return (
                "this is a lump sum, and the business has not said what"
                " share of it is addressable, so there is nothing to work from"
            )
        return ""
    if category.benchmark.quality not in _USABLE_QUALITIES:
        return (
            f"the {category.benchmark.quality.replace('_', ' ')}"
            f" is not the same thing, so the difference is not a saving"
        )
    if category.benchmark.alternatives < 1:
        return "there is no other supplier, so there is nowhere for the price to go"
    if _gap_per_unit(category) <= 0:
        return "the business is already paying less than the benchmark, so there is no gap"
    return ""


def analyse(category: Category, policy: Policy) -> CategoryVerdict:
    """Work out what managing one category of spend would be worth.

    The figures are all **a period**, unless the name says otherwise.
    The saving is over the horizon, because the remediation is a
    one-off and has to be compared against a run rate.
    """
    blocked = _blocked_reason(category)
    addressable = not blocked

    if addressable:
        if category.lump_sum:
            # A lump sum has no unit price, so there is no price gap.
            # The business has said what share of it it believes is
            # addressable, and that share is the gap. The capture rate
            # applies on top, because the business will not get all of
            # what it says is there either.
            price_gap = (
                category.off_contract_spend
                * (category.benchmark.addressable_share or 0.0)
            )
        else:
            # The gap is the money spent above the benchmark, on the
            # spend that happened without an agreement. Spend that is
            # already under an agreement has been priced deliberately,
            # and calling the difference between that price and a
            # benchmark a "gap" would report a saving on money the
            # business has already negotiated down.
            price_gap = (
                _gap_per_unit(category)
                * category.units
                * category.off_contract_share
            )
            if price_gap < 0:
                price_gap = 0.0

        # The business will not get the whole difference. The
        # benchmark is a reference point, not a promise, and a tool
        # that books the whole of it is a tool that overstates.
        addressable_saving = price_gap * policy.capture_rate
    else:
        # A gap that cannot be closed has no price. Showing the
        # difference anyway and then saying "but it would save
        # nothing" underneath puts a number in the reader's head and
        # then takes it away, and the number is the part that sticks.
        price_gap = 0.0
        addressable_saving = 0.0

    # The saving over the horizon, after what it costs to do it. The
    # remediation is a one-off, and the saving is a run rate, so they
    # are never compared against each other directly.
    #
    # A gap that cannot be closed has no saving, so there is nothing
    # for the remediation to be weighed against. Netting it anyway
    # reports a negative saving on a category the business was never
    # going to touch, and that number then flows into the total for
    # the whole book and makes the book look worse than it is. The
    # remediation for a category nobody is going to remediate is not
    # a cost the business is contemplating, so it is not counted.
    gross_saving = addressable_saving * policy.horizon_months
    saving = gross_saving - category.remediation_cost if addressable else 0.0
    pays_back = saving > 0

    reason_text = _reason_text(category, policy, price_gap, addressable, saving, pays_back)

    return CategoryVerdict(
        category=category,
        policy=policy,
        price_gap=price_gap,
        addressable_saving=addressable_saving,
        addressable=addressable,
        blocked_reason=blocked,
        remediation_cost=category.remediation_cost,
        saving=saving,
        pays_back=pays_back,
        reason_text=reason_text,
    )


def _reason_text(
    category: Category,
    policy: Policy,
    price_gap: float,
    addressable: bool,
    saving: float,
    pays_back: bool,
) -> str:
    """Why the verdict is what it is, in a sentence.

    The reasons are different in kind, and a single sentence would
    flatten them: a gap with nowhere to go is not the same as a
    remediation that costs too much, and the reader needs to know
    which one they are looking at.
    """
    if not addressable:
        return f"nothing is worth doing: {_blocked_reason(category)}"

    if pays_back and saving >= policy.material_amount:
        return (
            f"bringing it under management would save"
            f" {saving:,.2f} over {policy.horizon_months} periods"
        )
    if pays_back:
        return (
            f"bringing it under management would save {saving:,.2f} over"
            f" {policy.horizon_months} periods, which is less than the"
            f" {policy.material_amount:,.2f} the business says is worth"
            f" acting on"
        )
    return (
        f"bringing it under management would cost"
        f" {category.remediation_cost:,.2f} and save"
        f" {price_gap * policy.capture_rate * policy.horizon_months:,.2f}"
        f" over {policy.horizon_months} periods, so it does not pay for"
        f" itself"
    )


def plan(categories: tuple[Category, ...], policy: Policy) -> Plan:
    """Cost every category in the book, dearest gap first."""
    verdicts = tuple(
        sorted(
            (analyse(c, policy) for c in categories),
            key=lambda v: v.addressable_saving,
            reverse=True,
        )
    )
    return Plan(verdicts=verdicts, policy=policy)
