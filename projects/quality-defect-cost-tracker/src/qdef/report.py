"""What a quality report says.

The report is where the arithmetic becomes readable. Three rules:

- The costs are kept apart, because they are different kinds of
  number. A bill for what happened is not the same as a standing
  cost of looking for it.
- Every figure that is not known is reported as not known, not as
  zero. Zero says "this cost nothing", which is a different claim.
- The report says which number decided the verdict, so a reader can
  check the working rather than trust it.
"""

from __future__ import annotations

from .model import Outcome, Plan, Quality


def _money(value: float) -> str:
    """A figure of money, as a report writes it."""
    return f"{value:,.2f}"


def _percent(value: float) -> str:
    """A share, as a report writes it."""
    return f"{value:.1%}"


def render_quality(quality: Quality) -> str:
    """One supplier's record, the way a quality report writes it."""
    lines: list[str] = []
    name = quality.supplier.supplier_name

    lines.append(f"{name}")
    lines.append(f"  VERDICT      {quality.outcome.value.upper()}")
    lines.append(f"  WHY          {quality.reason}")
    lines.append("")

    lines.append("  THE GOODS")
    lines.append(
        f"    {quality.shipment_count} shipments, "
        f"{quality.supplier.units_received:,} units, "
        f"{_money(quality.supplier.goods_value)} bought"
    )
    lines.append(
        f"    {_percent(quality.defect_rate)} of the units were defective, "
        f"{_percent(quality.defect_value_rate)} of the money was"
    )
    lines.append(
        f"    {_percent(quality.supplier_fault_value_rate)} of the money was "
        f"defective AND the supplier's fault, and that is what decided it"
    )
    lines.append(
        f"    {_percent(quality.supplier_fault_rate)} of the units were defective "
        f"and the supplier's fault"
    )
    lines.append("")

    lines.append("  THE COSTS")
    lines.append(f"    the defects the business found    {_money(quality.defect_cost)}")
    lines.append(f"    the defects that reached customers {_money(quality.escape_cost)}")
    lines.append(f"    looking for the defects           {_money(quality.inspection_cost)}")
    lines.append(f"    the cost of money on unsold goods {_money(quality.holding_cost)}")
    lines.append(f"    the whole thing                   {_money(quality.total_cost)}")
    if not quality.policy.knows_margin:
        lines.append("")
        lines.append("    THE MARGIN IS NOT KNOWN, so this figure is understated:")
        lines.append("    a reworked unit also loses the margin it will never see.")
    lines.append("")

    lines.append("  WHOSE FAULT")
    lines.append(f"    the supplier should be held to    {_money(quality.supplier_fault_cost)}")
    lines.append(f"    the business's own doing          {_money(quality.own_fault_cost)}")
    lines.append(f"    nobody's: the cost of looking    {_money(quality.unattributed_cost)}")
    lines.append(
        f"    {_percent(quality.supplier_fault_share)} of the blame is the "
        f"supplier's"
    )
    lines.append("")

    lines.append("  THE ESCAPES")
    if quality.escapes > 0:
        lines.append(
            f"    {quality.escapes} units reached a customer, and they cost "
            f"{_money(quality.escape_cost)}"
        )
    else:
        lines.append("    none: every defect was caught before the customer saw it")
    lines.append(
        f"    defects took {_money(quality.average_days_to_detect)} days on average "
        f"to be found"
    )
    lines.append("")

    lines.append("  THE MONEY TIED UP")
    lines.append(f"    unsellable goods worth            {_money(quality.unsellable_value)}")
    lines.append("")

    return "\n".join(lines)


def render_plan(plan: Plan) -> str:
    """The whole book: who to talk to, and what it is costing."""
    lines: list[str] = []

    lines.append("=" * 72)
    lines.append("  THE QUALITY OF THE BOOK")
    lines.append("=" * 72)
    lines.append("")

    if not plan.qualities:
        lines.append("  There is nothing in the book to judge.")
        lines.append("")
        return "\n".join(lines)

    lines.append(f"  {_money(plan.goods_received)} of goods bought from "
                 f"{len(plan.qualities)} suppliers")
    lines.append(f"  {_money(plan.unsellable_value)} of it could not be sold")
    lines.append(f"  {_money(plan.total_cost)} of quality cost across the book")
    lines.append(f"  {_money(plan.total_supplier_fault_cost)} of it is the suppliers' fault")
    lines.append(f"  {_money(plan.own_fault_cost)} of it is the business's own doing")
    lines.append(f"  {_money(plan.unattributed_cost)} of it belongs to nobody")
    lines.append(f"  {plan.total_escapes} units reached customers")
    lines.append(f"  {plan.reason}")
    lines.append("")

    worth = plan.worth_fixing
    lines.append("=" * 72)
    lines.append("  WORTH A CONVERSATION")
    lines.append("=" * 72)
    lines.append("")

    if worth:
        lines.append("  A supplier whose defects reached a customer comes first,")
        lines.append("  whatever the money says.")
        lines.append("")
        for quality in worth:
            lines.append(f"    {quality.supplier.supplier_name}")
            lines.append(f"      {quality.outcome.value.upper()} - {quality.reason}")
            lines.append(f"      {_money(quality.total_cost)} of quality cost")
            lines.append("")
    else:
        lines.append("  Nothing here costs enough to be worth anyone's time yet.")
        lines.append("")

    on_the_list = {id(q) for q in worth}
    others = [q for q in plan.qualities if id(q) not in on_the_list]
    if others:
        lines.append("=" * 72)
        lines.append("  NOT WORTH A CONVERSATION YET")
        lines.append("=" * 72)
        lines.append("")
        lines.append("  These suppliers are not on the list above. The quality is")
        lines.append("  good enough, the cost is too small to chase, or the defects")
        lines.append("  were the business's own doing and there is nobody to talk to.")
        lines.append("")
        for quality in others:
            lines.append(f"    {quality.supplier.supplier_name}")
            lines.append(f"      {quality.outcome.value.upper()} - {quality.reason}")
            lines.append("")

    own_fault = [q for q in plan.qualities if q.own_fault_cost > 0]
    if own_fault:
        lines.append("=" * 72)
        lines.append("  THE BUSINESS'S OWN DOING")
        lines.append("=" * 72)
        lines.append("")
        lines.append("  These defects were not the supplier's fault. They were the")
        lines.append("  business's own specification, or its own handling, and the")
        lines.append("  money is still gone. There is nobody to negotiate with.")
        lines.append("")
        for quality in own_fault:
            lines.append(f"    {quality.supplier.supplier_name}")
            lines.append(
                f"      {_money(quality.own_fault_cost)} of the "
                f"{_money(quality.total_cost)} is the business's own fault"
            )
        lines.append("")
        lines.append(f"    the whole book              {_money(plan.own_fault_cost)}")
        lines.append(
            f"    {_percent(plan.own_fault_share)} of the blame was the "
            f"business's own doing"
        )
        lines.append("")

    if plan.unattributed_cost > 0:
        lines.append("=" * 72)
        lines.append("  NOBODY'S FAULT")
        lines.append("=" * 72)
        lines.append("")
        lines.append("  The cost of looking for the defects. Not the supplier's")
        lines.append("  bill, and not the business's fault either: it is the")
        lines.append("  price of not knowing.")
        lines.append("")
        lines.append(f"    the whole book              {_money(plan.unattributed_cost)}")
        lines.append("")

    lines.append("=" * 72)
    lines.append("  EVERY SUPPLIER")
    lines.append("=" * 72)
    lines.append("")
    lines.append("  ranked by what the quality costs")
    lines.append("")
    for quality in _ranked(plan):
        lines.append(f"    {quality.supplier.supplier_name}")
        lines.append(
            f"      {quality.outcome.value.upper()} - "
            f"{_money(quality.total_cost)} of quality cost, "
            f"{_percent(quality.supplier_fault_value_rate)} of the money defective "
            f"and the supplier's fault, {quality.escapes} units escaped"
        )
        lines.append("")

    lines.append("=" * 72)
    lines.append("  WHAT THE NUMBERS ARE")
    lines.append("=" * 72)
    lines.append("")
    lines.append("  the defects the business found    a bill for what happened")
    lines.append("  the defects that reached customers a bigger bill for the same thing")
    lines.append("  looking for the defects           a standing cost, paid every time")
    lines.append("  the cost of money on unsold goods the cost of owning stock")
    lines.append("")
    lines.append(f"  the whole book's quality cost    {_money(plan.total_cost)}")
    lines.append(f"  the suppliers should be held to   {_money(plan.total_supplier_fault_cost)}")
    lines.append(f"  the business's own doing          {_money(plan.own_fault_cost)}")
    lines.append(f"  nobody's: the cost of looking    {_money(plan.unattributed_cost)}")
    lines.append("")

    return "\n".join(lines)


def _ranked(plan: Plan) -> list[Quality]:
    """The book in order of what the quality costs."""
    return sorted(
        plan.qualities,
        key=lambda q: (q.escapes > 0, q.total_cost),
        reverse=True,
    )


def render_outcome(outcome: Outcome) -> str:
    """One verdict, on its own."""
    return outcome.value
