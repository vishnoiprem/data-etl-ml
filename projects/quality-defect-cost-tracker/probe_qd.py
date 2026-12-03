"""Probe the domain arithmetic before writing the model.

The question this tool answers: a business buys goods. Some of them
arrive defective. What does that cost, and whose fault is it?

The arithmetic that has to be right:

1. **What a defect costs.** Not "some of the goods were bad" -- money.
   A defective part is reworked, scrapped, or shipped and paid for in
   warranty claims. Each has a different price.

2. **What the defective goods would have been worth.** A shipment
   where 30% of the units are defective is not a shipment that cost
   30% too much. It is a shipment of goods the business cannot use,
   which is a working-capital fact, not a cost fact.

3. **What the cost of poor quality is against the supplier.** The
   defects are found on the supplier's goods. The question is what the
   supplier should be held to, and what the business should do.

Let me work the arithmetic out by hand first, so the engine has
something to be checked against.

Run it with: python3 probe_qd.py
"""

from __future__ import annotations

D = None

from datetime import date

DAY = date(2026, 1, 1)


def show(title: str) -> None:
    print()
    print("=" * 72)
    print(f"  {title}")
    print("=" * 72)


show("THE COST OF A DEFECT IS NOT ONE NUMBER")

# A shipment of 1,000 units at 12 each = 12,000 of goods.
units = 1_000
unit_cost = 12.0
value = units * unit_cost
print(f"  {units:,} units at {unit_cost} each = {value:,.2f} of goods")
print()

# 60 of them come out defective.
defective = 60
print(f"  {defective} of them are defective")
print()
print("  What happens to each defective unit depends on what the defect IS:")
print()
print("    SCRAP    the unit is thrown away. The business paid for it and")
print("             gets nothing. The customer waits.")
print("    REWORK   the unit is fixed and sold. The business paid for the")
print("             unit AND for the fixing, and the fixing is time and")
print("             labour, so the unit eats margin it will never see.")
print("    RETURN   the unit goes back to the supplier. The business gets")
print("             its money back -- eventually -- and the freight goes")
print("             both ways and nobody buys the space it took.")
print("    CLAIM    the unit is shipped and fails at the customer. The")
print("             business pays for the replacement AND the call-out AND")
print("             the customer's goodwill.")
print()

show("SCRAP: THE BUSINESS PAID FOR NOTHING")
scrap_cost = defective * unit_cost
print(f"  the {defective} defective units cost {scrap_cost:,.2f} in goods")
print(f"  that cannot be sold")
print()
# But the business also tied up working capital in those units.
print(f"  and it tied up {scrap_cost:,.2f} of money in goods that cannot")
print(f"  be sold, at a cost of money, until they are written off")
rate = 0.08
print(f"  at {rate:.0%}: {scrap_cost:,.2f} * {rate} = {scrap_cost * rate:,.2f}")
print()
print("  The scrap cost is a one-off. The working capital is a cost of")
print("  holding stock that cannot be sold.")
print()

show("REWORK: THE BUSINESS PAYS TWICE")
rework_rate = 25.0
rework_cost = defective * rework_rate
print(f"  the {defective} units are reworked at {rework_rate} each")
print(f"  that costs {rework_cost:,.2f}")
print()
# But the unit can then be sold for the same money.
print(f"  and then they can be sold for {value - defective * unit_cost:,.2f}")
print(f"  against the {value:,.2f} the business paid for the whole shipment")
print()
print("  So the rework cost is not {rework_cost:,.2f}. It is the rework")
print(f"  cost PLUS the margin the business will never see, because the")
print("  defective units did not earn their keep:")
lost_margin = defective * unit_cost * 0.25
print(f"    the {defective} units sold for {value - defective * unit_cost:,.2f}")
print(f"    they cost {value:,.2f} plus {rework_cost:,.2f} of rework")
print(f"    they should have earned {defective * unit_cost * 0.25:,.2f} of margin")
print(f"    they earned nothing")
print(f"    so the loss is {rework_cost + lost_margin:,.2f}")
print()

show("THE QUESTION OF WHERE THE DEFECTS ARE FOUND")
print("  A defect found on the incoming inspection is cheap.")
print("  A defect found at the customer is expensive: freight both ways,")
print("  a call-out, a replacement, and the customer's patience.")
print()
print("  So the same defect rate is not the same cost depending on WHERE")
print("  it is caught. The tool has to say where each defect was found,")
print("  because that is the thing that differs.")
print()

show("THE SUPPLIER'S SHARE")
# Not every defect is the supplier's fault.
print("  Some defects are the supplier's: the goods did not meet the")
print("  specification. Some are nobody's: they were damaged in transit,")
print("  or the specification itself was wrong, or the business stored")
print("  them badly.")
print()
print("  So each defect needs a CAUSE, and the tool prices the defects")
print("  that are the supplier's against the supplier.")
print()

show("WHAT THE SUPPLIER SHOULD BE HELD TO")
# A supplier's defect rate, measured against the units bought.
print("  Two rates again:")
print("    by units: what share of the units were defective")
print("    by value: what share of the money was defective")
print()
book = [
    ("A", 1_000, 12.0, 60),
    ("B", 400, 25.0, 8),
]
print("  supplier   units   value      defects   by units   by value")
for name, u, c, d in book:
    v = u * c
    print(f"  {name:<10}{u:>6}{v:>10,.0f}{d:>10}{d / u:>12.1%}{d * c / v:>12.1%}")
print()
print("  Row B has a worse rate by units but a much better rate by value,")
print("  because its units are worth more. Which one is the better supplier")
print("  depends on what the business cares about, and a tool that picks")
print("  one silently is making the choice for the reader.")

show("THE INSPECTION COST")
# Inspecting goods costs money too.
print("  If the business inspects 100% of incoming goods, that is a")
print("  cost that exists only because quality might be bad.")
print("  And it scales with the volume inspected.")
print()
sample_rate = 0.2
units_per_shipment = 1_000
cost_per_inspection = 3.0
inspections = units_per_shipment * sample_rate
print(f"  inspecting {sample_rate:.0%} of {units_per_shipment:,} units")
print(f"  at {cost_per_inspection} each = {inspections * cost_per_inspection:,.2f}")
print()
print("  This is a standing cost, like the insurance stock in the")
print("  delivery tool. It is paid every time, to find out whether the")
print("  quality is any good.")
