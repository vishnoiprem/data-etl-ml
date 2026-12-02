"""The judgement: which way of buying a category is cheapest.

The arithmetic in here is simple. What is not simple is deciding what
the arithmetic is *for*, and there are four places where the obvious
implementation gives the wrong answer:

1. **The tier cliff.** A supplier's price drops when the business
   crosses a threshold. Buying 99 units pays the old price; at 100
   units the new one applies. So the cheapest unit price on the sheet
   may be a price the business cannot have, and the difference between
   the two is a number the tool has to be able to say out loud.

2. **A threshold can be out of reach.** If the supplier's next tier
   starts at 200 units and the business buys 150, then consolidating
   buys the *expensive* price. The tool has to say that, and say how
   many more units it would take to reach the tier -- because that is
   the number the buyer can go and argue for.

3. **The commitment.** A supplier with a minimum spend is paid whether
   or not it receives the volume, and a supplier with committed volume
   cannot be removed at all. Both are cash the business carries either
   way, so neither may be counted as a saving.

4. **The move costs money.** Switching cost is real and is included in
   every option's total. A consolidation that saves 300 a month but
   costs 2,000 to make is not a saving for a year.

Every option is costed the same way: the units actually bought from
each supplier, at that supplier's *effective* price for that quantity,
plus the one-off cost of the move.
"""

from __future__ import annotations

from .model import (
    Category,
    Consolidation,
    Option,
    Outcome,
    Plan,
    Policy,
    Supplier,
    Tier,
    TierBasis,
)


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def effective_price(supplier: Supplier, quantity: float) -> float:
    """The unit price this supplier charges for `quantity` units.

    A supplier with no volume gets no discount: the price is the base
    price. This matters for a supplier the business is winding down,
    where the leftover volume is small and the base price is what it
    pays.
    """
    if quantity <= 0:
        return supplier.unit_price
    return supplier.price_at(quantity)


def supplier_cost(supplier: Supplier, quantity: float) -> float:
    """What this supplier charges for `quantity` units."""
    return effective_price(supplier, quantity) * quantity


def committed_units(supplier: Supplier, units: float) -> float:
    """The units this supplier must keep.

    A supplier with committed volume has already been paid for it, so
    the business has to keep buying it. A supplier with a minimum
    spend must be given enough units to justify the spend at its own
    price, or the spend is still owed with nothing bought against it.

    The two are different: the committed units are simply not movable,
    while the minimum spend is a cash floor the business carries
    either way.
    """
    committed = min(supplier.committed_volume, units)
    if supplier.minimum_spend <= 0:
        return committed
    price = supplier.unit_price or 0.0
    if price <= 0:
        return committed
    needed = supplier.minimum_spend / price
    floor = min(needed, max(0.0, units - committed))
    return committed + floor


def _floor_cost(supplier: Supplier, units: float) -> float:
    """What the business pays this supplier for `units` units.

    The unit cost, or the minimum spend if that is larger. The minimum
    spend is a **floor**, not an addition: a business that buys 100
    units at 10.00 against an 800 minimum spend pays 1,000, not 1,800.
    """
    cost = supplier_cost(supplier, units)
    if supplier.minimum_spend > 0:
        return max(cost, supplier.minimum_spend)
    return cost


def baseline_for(category: Category) -> Option:
    """The way the business buys the category today.

    Each supplier is priced on the units it actually receives, with the
    minimum spend acting as a floor rather than being added on top.
    """
    allocation = tuple((s, units) for s, units in category.suppliers if units > 0)
    period_cost = sum(_floor_cost(s, units) for s, units in allocation)
    return Option(
        label="the way it is bought today",
        period_cost=period_cost,
        switching_cost=0.0,
        allocation=allocation,
    )


def next_tier(supplier: Supplier) -> Tier | None:
    """The next band this supplier offers, above the one it is on.

    `None` when the supplier has no further band.
    """
    if not supplier.tiers:
        return None
    return max(
        (t for t in supplier.tiers if t.threshold is not None),
        key=lambda t: t.threshold or 0.0,
        default=None,
    )


def _option_for(
    category: Category, supplier: Supplier, units: float
) -> Option:
    """The option of putting `units` with one supplier.

    A move costs two things: bringing the volume in at the new
    supplier, and letting it go at the old ones. Both are charged, and
    both are spread across the volume that moves, because a business
    that already buys most of its volume from this supplier is making
    a smaller change than one that is starting from scratch.

    A supplier the business buys nothing from has everything to move,
    so it pays the whole cost.
    """
    moving = _units_that_move(category, supplier)
    total = category.total_units()
    share = moving / total if total > 0 else 0.0
    incoming = supplier.switching_cost * share
    outgoing = 0.0
    for other, other_units in category.suppliers:
        if other.name == supplier.name or other_units <= 0:
            continue
        other_share = other_units / total if total > 0 else 0.0
        outgoing += other.switching_cost * other_share
    switching_cost = round(incoming + outgoing, 2)
    return Option(
        label=f"all of it with {supplier.name}",
        period_cost=_floor_cost(supplier, units),
        switching_cost=switching_cost,
        allocation=((supplier, units),),
        target_supplier=supplier.name,
    )


def options_for(category: Category, policy: Policy) -> tuple[Option, ...]:
    """The ways of buying the category, cheapest first.

    There are three kinds of option:

    - the way it is bought today;
    - **all of it with one supplier** -- the consolidation;
    - **the volume from one supplier moved to another** -- the partial
      move, which is what a business that cannot put everything with
      one supplier actually does.

    The partial move is not a consolation prize. It is often the right
    answer: a business with a rule that no supplier may hold more than
    eighty per cent of a category can still put the other twenty per
    cent somewhere better, and a business that wants to reach a volume
    band can do it by moving part of the volume rather than all of it.

    A supplier the business is bound to -- committed volume, or a
    minimum spend it cannot meet by moving the volume -- cannot have
    its volume moved away, so it is never the one that is moved.
    """
    baseline = baseline_for(category)
    total = category.total_units()
    options: list[Option] = [baseline]

    for supplier, units in category.suppliers:
        if units <= 0:
            continue
        option = _option_for(category, supplier, total)
        blocked = _consolidation_block(category, supplier)
        if blocked is None:
            blocked = _share_block(policy, option, total, baseline)
        if blocked is None:
            blocked = _gap_block(category, supplier, policy)
        if blocked is not None:
            option = Option(
                label=option.label,
                period_cost=option.period_cost,
                switching_cost=option.switching_cost,
                allocation=option.allocation,
                blocked_reason=blocked,
                target_supplier=option.target_supplier,
            )
        options.append(option)

    options.extend(_partial_options(category, policy))

    return tuple(
        sorted(options, key=lambda o: (o.cost_over(policy.horizon_months), o.label))
    )


def _partial_options(category: Category, policy: Policy) -> list[Option]:
    """The options that move one supplier's volume to another.

    For each supplier that can give up its volume, and each supplier
    that can take it, the volume is moved in full -- unless the
    concentration rule stops it, in which case as much as the rule
    allows is moved.

    Moving the volume in full is right because the unit price depends
    on the quantity: moving half the volume to a supplier that needs
    the whole lot to reach a band leaves both suppliers on their
    expensive price.
    """
    total = category.total_units()
    options: list[Option] = []
    givers = [
        (s, units)
        for s, units in category.suppliers
        if units > 0 and _removal_block(s, units) is None
    ]
    if len(givers) < 1:
        return options

    for giver, giver_units in givers:
        for taker, taker_units in category.suppliers:
            if taker.name == giver.name:
                continue
            moving = giver_units
            if policy.max_single_supplier_share is not None and total > 0:
                allowed = policy.max_single_supplier_share * total
                headroom = allowed - taker_units
                if headroom < moving:
                    moving = max(0.0, headroom)
            if moving <= 0:
                continue
            # A supplier sells in whole orders. If the move would leave
            # the giver with a fraction of an order it cannot place,
            # the move is not one anybody can make, so it is not
            # offered.
            if 0 < giver_units - moving < giver.minimum_order_units:
                moving = giver_units
            # And the taker will not take a fraction of an order
            # either.
            if 0 < moving < taker.minimum_order_units:
                continue
            # The allocation is built from **every** supplier the
            # business could buy from, not only the ones it buys from
            # today. The taker may hold nothing today -- that is the
            # whole point of moving to it -- so filtering it out first
            # would lose the volume that moves.
            allocation = []
            for supplier, units in category.suppliers:
                if supplier.name == giver.name:
                    held = units - moving
                elif supplier.name == taker.name:
                    held = units + moving
                else:
                    held = units
                if held > 0:
                    allocation.append((supplier, held))
            allocation = tuple(allocation)
            period_cost = sum(_floor_cost(s, u) for s, u in allocation)
            share = moving / total if total > 0 else 0.0
            # A move costs two things: bringing the volume in at the
            # new supplier, and letting it go at the old one. The old
            # supplier's cost is the contract to be wound down, and it
            # is spent whether or not the new supplier charges
            # anything, so it is added rather than swapped.
            switching_cost = round(
                taker.switching_cost * share + giver.switching_cost * share, 2
            )
            option = Option(
                label=(
                    f"{moving:,.0f} units moved from {giver.name} to"
                    f" {taker.name}"
                ),
                period_cost=period_cost,
                switching_cost=switching_cost,
                allocation=allocation,
                target_supplier=taker.name,
            )
            blocked = _gap_block(category, taker, policy)
            if blocked is None:
                blocked = _share_block(policy, option, total, baseline_for(category))
            if blocked is not None:
                option = Option(
                    label=option.label,
                    period_cost=option.period_cost,
                    switching_cost=option.switching_cost,
                    allocation=option.allocation,
                    blocked_reason=blocked,
                )
            options.append(option)
    return options


def _share_block(
    policy: Policy,
    option: Option,
    category_total: float,
    baseline: Option,
) -> str | None:
    """Why an option breaks the business's concentration rule, if it does.

    The share is measured against the **whole category**, not against
    the option's own total. Measuring it against the option would make
    every consolidation look like 100% with one supplier, because that
    is what a consolidation is, and the rule would then forbid the very
    thing the business is considering.

    The rule is about how much of the business's buying sits with one
    supplier. The business's own position does not breach it -- the
    business is already there, and a rule that forbade the status quo
    would forbid everything. So the rule bites only where an option
    **raises** a supplier's share above the limit, and an option that
    leaves the shares where they are is never blocked by it.
    """
    limit = policy.max_single_supplier_share
    if limit is None or category_total <= 0:
        return None
    today = {s.name: units for s, units in baseline.allocation}
    for supplier, units in option.allocation:
        share = units / category_total
        was = today.get(supplier.name, 0.0) / category_total
        if share > limit and share > was:
            return (
                f"the policy allows {limit:.0%} of the volume with one"
                f" supplier, and this puts {share:.0%} with"
                f" {supplier.name}"
            )
    return None


def _gap_block(
    category: Category, supplier: Supplier, policy: Policy
) -> str | None:
    """Why a move leaves a gap in service, if it does.

    Moving the category to one supplier means the **other** suppliers
    stop. They keep supplying for their notice period. The new
    supplier cannot deliver until it has been stood up. If standing
    the new one up takes longer than the suppliers being dropped keep
    supplying, there is a stretch with nothing coming, and a gap is
    not a move.

    The suppliers being dropped are the ones the business is *not*
    moving to. When the business is already buying everything from the
    supplier it is considering, nothing moves and there is no gap.
    """
    if policy.move_lead_days <= 0:
        return None
    dropped = [
        s.notice_days
        for s, units in category.suppliers
        if units > 0 and s.name != supplier.name
    ]
    if not dropped:
        return None
    shortest_notice = min(dropped)
    if policy.move_lead_days <= shortest_notice:
        return None
    return (
        f"moving to {supplier.name} takes {policy.move_lead_days} days but"
        f" the suppliers being dropped keep supplying for"
        f" {shortest_notice} days, so there would be a gap"
    )


def _units_that_move(category: Category, supplier: Supplier) -> float:
    """The units that change hands when the category moves to `supplier`.

    Units the business already buys from `supplier` do not move. Only
    the units it buys from somebody else do.
    """
    already = sum(units for s, units in category.suppliers if s.name == supplier.name)
    return max(0.0, category.total_units() - already)


def _consolidation_block(category: Category, target: Supplier) -> str | None:
    """Why the category cannot be put with `target` in one go.

    Consolidating **removes** the other suppliers, so the commitments
    that matter are theirs, not the target's. A target the business
    cannot be removed from is perfectly fine to consolidate *onto* --
    the business is already there, and buying more from it removes
    nobody. A supplier the business has committed volume with, or
    cannot remove, or whose minimum spend the move cannot meet, is in
    the way.

    `None` when the consolidation is open.
    """
    for supplier, units in category.suppliers:
        if supplier.name == target.name or units <= 0:
            continue
        blocked = _removal_block(supplier, units)
        if blocked is not None:
            return blocked
    return None


def _removal_block(supplier: Supplier, units: float) -> str | None:
    """Why the business cannot put this supplier's volume elsewhere.

    `None` when it can.

    This is the **giver** test: it asks whether this supplier's volume
    may change hands. A supplier that cannot be removed is exactly the
    one whose volume must stay where it is, so it can still be the
    supplier the business buys *more* from -- consolidating onto a
    supplier it cannot leave is not a removal -- but its volume is
    never offered as something to move away.
    """
    if supplier.committed_volume > 0:
        return (
            f"{supplier.name} has {supplier.committed_volume:,.0f} units"
            f" already paid for, so it has to keep them"
        )
    if not supplier.can_be_removed:
        return f"{supplier.name} cannot be removed"
    if supplier.minimum_spend > 0:
        price = supplier.unit_price or 0.0
        if price > 0:
            needed = supplier.minimum_spend / price
            if needed > units:
                return (
                    f"{supplier.name} needs {needed:,.0f} units to meet its"
                    f" {supplier.minimum_spend:,.2f} minimum spend, and the"
                    f" business buys {units:,.0f}"
                )
    if supplier.minimum_order_units > 0 and units < supplier.minimum_order_units:
        return (
            f"{supplier.name} sells in lots of"
            f" {supplier.minimum_order_units:,.0f} and the business buys"
            f" {units:,.0f}, so there is not a whole lot to move"
        )
    return None


def _tier_notes(category: Category) -> list[str]:
    """What the thresholds say, for every supplier in the category.

    The note covers **every** supplier, not only the one the tool
    picked. A buyer who learns that the supplier they are *not*
    choosing would give a better price for 50 more units can go and
    argue for those units -- which is often the better outcome than
    switching at all.

    The volume the note is measured against is the **whole category**,
    because the question the buyer is asking is "what would it take to
    reach this price?". Measured against what the business happens to
    buy from this supplier today, the answer would be wrong: a
    supplier the business buys 100 units from, in a category of 150,
    is 50 units short of a 200-unit tier once the category is
    consolidated.

    The note speaks in the supplier's own terms. A supplier whose
    bands are measured in **spend** has a threshold in money, not in
    units, and saying "1,500 units up" for a supplier that has never
    heard of units would be nonsense.

    The note says:

    - the next tier the supplier offers and what it charges;
    - how much more the business would have to buy to reach it;
    - and what that would cost, against what it costs now.
    """
    notes: list[str] = []
    total = category.total_units()
    for supplier, units in category.suppliers:
        if units <= 0:
            continue
        tier = next_tier(supplier)
        if tier is None or tier.threshold is None:
            continue
        now = _floor_cost(supplier, total)
        if supplier.tier_basis is TierBasis.SPEND:
            spend_now = total * supplier.unit_price
            if spend_now >= tier.threshold:
                # The business already reaches this tier. Nothing to
                # say.
                continue
            short = tier.threshold - spend_now
            notes.append(
                f"{supplier.name} charges {tier.unit_price:,.2f} a unit from"
                f" {money(tier.threshold)} of spend up, and the business"
                f" spends {money(spend_now)} -- {money(short)} more would"
                f" reach it, at {money(total * tier.unit_price)} for the"
                f" category against {money(now)} now"
            )
            continue
        if total >= tier.threshold:
            # The business can reach this tier by consolidating. The
            # tool has priced that as an option already, so there is
            # nothing to say here.
            continue
        short = tier.threshold - total
        notes.append(
            f"{supplier.name} charges {tier.unit_price:,.2f} a unit from"
            f" {tier.threshold:,.0f} units up, and the business buys"
            f" {total:,.0f} -- {short:,.0f} more units would reach it,"
            f" at {money(total * tier.unit_price)} for the category"
            f" against {money(now)} now"
        )
    return notes


def _service_tradeoff(
    category: Category, baseline: Option, best: Option | None
) -> str | None:
    """What the move does to the service scores, when it says something.

    The prices and the service scores are two different facts and they
    do not move together. A supplier can be the cheapest and the worst
    to deal with. The tool reports the difference rather than netting
    it off, because the business knows how much a delivery failure
    costs and the tool does not.
    """
    if best is None or best.target_supplier is None:
        return None
    new_supplier = next(
        (s for s, _ in best.allocation if s.name == best.target_supplier), None
    )
    if new_supplier is None:
        return None
    new_score = new_supplier.service_score
    if new_score is None:
        return None
    today = [
        s.service_score
        for s, units in baseline.allocation
        if units > 0 and s.service_score is not None
    ]
    if not today:
        return None
    was = sum(today) / len(today)
    if new_score >= was:
        return None
    return (
        f"{new_supplier.name} scores {new_score:.0f} on service against"
        f" {was:.0f} today, so the money and the service point opposite ways"
    )


def consolidate(category: Category, policy: Policy) -> Consolidation:
    """The verdict for one category.

    The options are compared **over the horizon the business states**,
    not over a single period. A move that saves 75 a period but costs
    5,000 to make is not cheaper; it is a business that has spent
    5,000 to save 900 a year and has tied up capital it could have
    used elsewhere. Comparing a one-off against a per-period number is
    the single easiest way to get this wrong, and the payback period
    is reported so the reader can see the shape of the deal.

    There are three answers, not two. When the cheapest way of buying
    the category is one the business is **not allowed** to take -- its
    own concentration rule, a committed volume, a gap in service -- the
    saving is reported anyway. "You would save 900 a period, and your
    policy forbids it" is a far more useful thing to say than "keep it
    as it is", because it puts a price on the rule.
    """
    baseline = baseline_for(category)
    options = options_for(category, policy)
    horizon = policy.horizon_months

    best: Option | None = None
    blocked_best: Option | None = None
    for option in options:
        if option.label == baseline.label:
            continue
        if not option.is_allowed:
            if blocked_best is None or (
                option.cost_over(horizon) < blocked_best.cost_over(horizon)
            ):
                blocked_best = option
            continue
        if best is None or option.cost_over(horizon) < best.cost_over(horizon):
            best = option

    saving: float | None = None
    saving_per_period: float | None = None
    payback: float | None = None
    recommended: str | None = None
    outcome = Outcome.KEEP
    if best is not None:
        over_horizon = best.saving_over(baseline, horizon)
        if over_horizon > policy.material_amount:
            outcome = Outcome.CONSOLIDATE
            saving = over_horizon
            saving_per_period = round(
                baseline.period_cost - best.period_cost, 2
            )
            payback = best.payback_months(baseline)
            recommended = best.target_supplier

    if outcome is Outcome.KEEP and blocked_best is not None:
        blocked_saving = blocked_best.saving_over(baseline, horizon)
        if blocked_saving > policy.material_amount:
            outcome = Outcome.BLOCKED

    caveats: list[str] = []
    caveats.extend(_tier_notes(category))
    caveats.extend(_blocked_notes(category, options))
    caveats.extend(_nearest_miss_notes(baseline, options, horizon, outcome))

    return Consolidation(
        category=category,
        baseline=baseline,
        options=options,
        best=best if saving is not None else None,
        blocked_best=blocked_best if outcome is Outcome.BLOCKED else None,
        outcome=outcome,
        saving=saving,
        saving_per_period=saving_per_period,
        payback_months=payback,
        recommended_supplier=recommended,
        service_tradeoff=_service_tradeoff(category, baseline, best),
        caveats=tuple(caveats),
        horizon_months=horizon,
    )


def _nearest_miss_notes(
    baseline: Option,
    options: tuple[Option, ...],
    horizon: int,
    outcome: Outcome,
) -> list[str]:
    """Why the nearest alternative was not taken, when there was one.

    "Keep as it is" is a verdict, not an explanation. A buyer who is
    told only that nothing is cheaper will go looking for the reason,
    and the reason is often the most useful thing in the report: the
    move would have saved 50 a period but cost 40,000 to make.

    The note names the **nearest miss** -- the option that came
    closest to being worth doing -- and says why it fell short. There
    are three ways to fall short:

    - the move costs more to make than it saves over the horizon;
    - the move saves less than the business's material amount;
    - the move is cheaper but is not allowed, which the blocked notes
      already say.

    Only the first two are reported here, and only when the option is
    genuinely the closest -- the point is to explain the verdict, not
    to list every option that was rejected.
    """
    if outcome is not Outcome.KEEP:
        # A consolidation or a block already says what it is.
        return []

    rivals = [
        o
        for o in options
        if o.label != baseline.label and o.switching_cost > 0
    ]
    if not rivals:
        return []
    nearest = min(rivals, key=lambda o: o.cost_over(horizon))
    over_horizon = nearest.saving_over(baseline, horizon)
    if over_horizon >= 0:
        # It does not cost more over the horizon; it is simply not
        # cheaper by enough. That is the material amount's job, and
        # the policy says how big that is.
        return []
    per_period = baseline.period_cost - nearest.period_cost
    if per_period <= 0:
        # The alternative is not cheaper per period at all -- it is
        # dearer, and the one-off cost of the move is on top of that.
        # There is no saving to weigh against the moving cost, so the
        # note says the plain thing: it would cost more, and moving it
        # would cost more again.
        return [
            f"the nearest alternative, {nearest.label}, costs"
            f" {money(nearest.period_cost - baseline.period_cost)} a period"
            f" more than buying it the way it is bought today, and"
            f" {money(nearest.switching_cost)} to move it"
        ]
    note = (
        f"the nearest alternative, {nearest.label}, saves"
        f" {money(per_period)} a period but costs"
        f" {money(nearest.switching_cost)} to make, so it is"
        f" {money(-over_horizon)} more over {horizon} periods"
    )
    if not nearest.is_allowed:
        # The move is not allowed either, and the reason is already
        # reported. Saying so stops the reader concluding that the
        # only thing stopping them is the cost.
        note += " -- and it is not allowed anyway"
    return [note]


def _blocked_notes(category: Category, options: tuple[Option, ...]) -> list[str]:
    """The options the business is not allowed to take, and why.

    The same rule often blocks several options -- a concentration rule
    blocks every option that puts everything with one supplier. The
    reason is reported once, because saying it four times is noise.
    """
    notes: list[str] = []
    for option in options:
        reason = option.blocked_reason
        if reason and reason not in notes:
            notes.append(reason)
    return notes


def plan(categories: tuple[Category, ...], policy: Policy) -> Plan:
    """Every category, costed."""
    return Plan(
        consolidations=tuple(consolidate(c, policy) for c in categories),
        horizon_months=policy.horizon_months,
    )
