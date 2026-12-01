# Vendor consolidation analyser

**Work out whether buying a category from fewer suppliers is cheaper,
and what stands in the way.**

A business buys the same thing from more than one supplier. Office
supplies from three, logistics from two, cloud hosting from four. Each
supplier has its own price per unit, and each supplier offers a lower
price once the business buys enough volume to reach the next tier.

The instinct is "put it all with one and get the tier price". That is
not free, and it is not always right.

- **The tier price is a cliff.** Buying 100 units at the tier price when
  99 units would have cost less at the old price is a *loss*, and the
  business has paid it without noticing, because the tier price is
  cheaper *per unit*.
- **The saving is not the whole difference.** Moving volume onto a
  supplier usually costs money to move: onboarding, contract, a one-off
  setup fee, and the time the business spends on it.
- **The service levels differ.** The cheapest tier price may come with
  the worst delivery, and the consolidation has to say so.
- **The contract may not allow it.** A minimum spend, a notice period, a
  committed volume.
- **And the supplier being consolidated away may have been cheaper at
  low volume** and dearer at high volume, or the reverse. Which means
  the answer is not one number but a curve.

So the tool answers, for one category: **what does it cost each way, and
which is cheapest.**

## What it does

For each category it builds every way of buying it:

- the way it is bought today;
- **all of it with one supplier** -- the consolidation;
- **the volume from one supplier moved to another** -- the partial move,
  which is what a business that cannot put everything with one supplier
  actually does.

Each is costed the same way: the units actually bought from each
supplier, at that supplier's *effective* price for that quantity, plus
the one-off cost of the move, **compared over the horizon the business
states**.

Then it says one of three things:

| verdict | what it means |
|---|---|
| `consolidate` | one supplier is cheaper, and the way of doing it is open |
| `blocked` | one supplier would be cheaper, but the business is not allowed to do it |
| `keep` | no way of buying it is cheaper |

The `blocked` verdict is the one most tools do not have. It puts a
price on the business's *own* rules: "you would save 900 a period, and
your policy forbids it" is a far more useful thing to say than "keep it
as it is", because it tells the business what its rule is costing it.

## Running it

```bash
make demo      # the worked example
make test      # the test suite
make check     # the regression checker and the README checker
```

Or directly:

```bash
python3 scripts/run_demo.py
python3 -m pytest
```

## The worked example

Six categories of spending, and what happens if the business buys each
of them the cheapest way it can.

```
==========================================================================
  THE CATEGORIES
==========================================================================

  6 categories
  37,355.00 a period of spending on all of them
  compared over 12 periods
  3,220.00 would be saved by:
    packaging film -> Kirkby
  these would be cheaper, but are not allowed:
    copper fittings would save 900.00

==========================================================================
  EVERY CATEGORY
==========================================================================

    copper fittings
      BLOCKED - it would be cheaper, but the business is not allowed to do it, and it would save 900.00
      costs 1,275.00 a period today
    packaging film
      CONSOLIDATE - Kirkby saves 3,220.00
      costs 8,200.00 a period today
    sealed bearings
      KEEP AS IT IS - no way of buying it is cheaper
      costs 2,880.00 a period today
    contract cleaning
      KEEP AS IT IS - no way of buying it is cheaper
      costs 4,000.00 a period today
    pallets
      KEEP AS IT IS - no way of buying it is cheaper
      costs 3,000.00 a period today
    catalogue printing
      KEEP AS IT IS - no way of buying it is cheaper
      costs 18,000.00 a period today
```

Each category then gets the full treatment.

### A category that is blocked

Northgate reaches a band at 100 units and is the cheapest way to buy the
lot -- but the business's own policy allows no more than eighty per cent
with one supplier, so it cannot be done. The tool says so, and says what
it is worth.

```
==========================================================================
copper fittings
  VERDICT      BLOCKED - it would be cheaper, but the business is not allowed to do it, and it would save 900.00
  WHY          all of it with Northgate would be 900.00 cheaper over 12 periods, but the policy allows 80% of the volume with one supplier, and this puts 100% with Northgate

  THE CATEGORY
    units a period             150
    Northgate for 100 units   at 8.0
    Pellworth for 50 units   at 9.5

  THE WAYS
    the way it is bought today  1,275.00 a period, 15,300.00 over 12
      all of it with Northgate
        Northgate for 150 units   at 8.0 = 1,200.00
        12 periods at 1,200.00   14,400.00
        in total                   14,400.00
        NOT ALLOWED: the policy allows 80% of the volume with one supplier, and this puts 100% with Northgate
      20 units moved from Pellworth to Northgate
        Northgate for 120 units   at 8.0 = 960.00
        Pellworth for 30 units   at 9.5 = 285.00
        12 periods at 1,245.00   14,940.00
        in total                   14,940.00
      all of it with Pellworth
        Pellworth for 150 units   at 9.5 = 1,425.00
        12 periods at 1,425.00   17,100.00
        in total                   17,100.00
        NOT ALLOWED: the policy allows 80% of the volume with one supplier, and this puts 100% with Pellworth
      70 units moved from Northgate to Pellworth
        Northgate for 30 units   at 10.0 = 300.00
        Pellworth for 120 units   at 9.5 = 1,140.00
        12 periods at 1,440.00   17,280.00
        in total                   17,280.00

  WHAT IS IN THE WAY
    the policy allows 80% of the volume with one supplier, and this puts 100% with Northgate
    the policy allows 80% of the volume with one supplier, and this puts 100% with Pellworth

  WHAT TO DO
    all of it with Northgate would be 900.00 cheaper over 12 periods, but the policy allows 80% of the volume with one supplier, and this puts 100% with Northgate
    Northgate scores 72 on service against 82 today, so the money and the service point opposite ways
    so the decision is whether the saving is worth the service
```

### A category that should be consolidated

Packaging film: Ashby is dearer per unit but has no band, so moving
Ashby's volume to Kirkby is cheaper -- but the concentration rule stops
it going all the way.

```
==========================================================================
packaging film
  VERDICT      CONSOLIDATE - Kirkby saves 3,220.00
  WHY          700 units moved from Ashby to Kirkby is 3,220.00 cheaper over 12 periods

  THE CATEGORY
    units a period             4,000
    Kirkby for 2,500 units   at 1.9
    Ashby for 1,500 units   at 2.3

  THE WAYS
    the way it is bought today  8,200.00 a period, 98,400.00 over 12
      all of it with Kirkby
        Kirkby for 4,000 units   at 1.9 = 7,600.00
        12 periods at 7,600.00   91,200.00
        moving it                  300.00
        in total                   91,500.00
        NOT ALLOWED: the policy allows 80% of the volume with one supplier, and this puts 100% with Kirkby
      700 units moved from Ashby to Kirkby
        Kirkby for 3,200 units   at 1.9 = 6,080.00
        Ashby for 800 units   at 2.3 = 1,840.00
        12 periods at 7,920.00   95,040.00
        moving it                  140.00
        in total                   95,180.00
      all of it with Ashby
        Ashby for 4,000 units   at 2.3 = 9,200.00
        12 periods at 9,200.00   110,400.00
        moving it                  500.00
        in total                   110,900.00
        NOT ALLOWED: the policy allows 80% of the volume with one supplier, and this puts 100% with Ashby
      1,700 units moved from Kirkby to Ashby
        Kirkby for 800 units   at 2.4 = 1,920.00
        Ashby for 3,200 units   at 2.3 = 7,360.00
        12 periods at 9,280.00   111,360.00
        moving it                  340.00
        in total                   111,700.00

  THE PAYBACK
    it saves 280.00 a period and costs 140.00 to make, so it pays back in 0.5 periods

  WHAT IS IN THE WAY
    the policy allows 80% of the volume with one supplier, and this puts 100% with Kirkby
    the policy allows 80% of the volume with one supplier, and this puts 100% with Ashby

  WHAT TO DO
    700 units moved from Ashby to Kirkby is 3,220.00 cheaper over 12 periods
```

### A category that should be left alone

Sealed bearings: the band is measured in **spend**, not units, and the
business is not close to reaching it. The tool says how much more spend
it would take -- because that is the number the buyer can go and argue
for.

```
==========================================================================
sealed bearings
  VERDICT      KEEP AS IT IS - no way of buying it is cheaper
  WHY          the closest alternative, all of it with Haverford, costs the same as buying it the way it is bought today

  THE CATEGORY
    units a period             60
    Haverford for 60 units   at 48.0

  THE WAYS
    the way it is bought today  2,880.00 a period, 34,560.00 over 12
      all of it with Haverford
        Haverford for 60 units   at 48.0 = 2,880.00
        12 periods at 2,880.00   34,560.00
        in total                   34,560.00
      48 units moved from Haverford to Brackley
        Haverford for 12 units   at 48.0 = 576.00
        Brackley for 48 units   at 50.0 = 2,400.00
        12 periods at 2,976.00   35,712.00
        moving it                  960.00
        in total                   36,672.00

  WHAT IS IN THE WAY
    Haverford charges 41.00 a unit from 4,000.00 of spend up, and the business spends 2,880.00 -- 1,120.00 more would reach it, at 2,460.00 for the category against 2,880.00 now
    the nearest alternative, 48 units moved from Haverford to Brackley, costs 96.00 a period more than buying it the way it is bought today, and 960.00 to move it

  WHAT TO DO
    the closest alternative, all of it with Haverford, costs the same as buying it the way it is bought today
```

### A category where the move costs too much

Catalogue printing: consolidating saves a little a period but costs
forty thousand to make, so it does not pay back inside the year. The
tool does not just say "keep it as it is" -- it says what the move
would have cost.

```
==========================================================================
catalogue printing
  VERDICT      KEEP AS IT IS - no way of buying it is cheaper
  WHY          the closest alternative, all of it with Marchwood, costs the same as buying it the way it is bought today

  THE CATEGORY
    units a period             40
    Marchwood for 40 units   at 450.0

  THE WAYS
    the way it is bought today  18,000.00 a period, 216,000.00 over 12
      all of it with Marchwood
        Marchwood for 40 units   at 450.0 = 18,000.00
        12 periods at 18,000.00   216,000.00
        in total                   216,000.00
      40 units moved from Marchwood to Elmtree
        Elmtree for 40 units   at 487.5 = 19,500.00
        12 periods at 19,500.00   234,000.00
        moving it                  40,000.00
        in total                   274,000.00
        NOT ALLOWED: the policy allows 80% of the volume with one supplier, and this puts 100% with Elmtree

  WHAT IS IN THE WAY
    the policy allows 80% of the volume with one supplier, and this puts 100% with Elmtree
    the nearest alternative, 40 units moved from Marchwood to Elmtree, costs 1,500.00 a period more than buying it the way it is bought today, and 40,000.00 to move it

  WHAT TO DO
    the closest alternative, all of it with Marchwood, costs the same as buying it the way it is bought today
```

## The rules it applies

These are the rules that make the tool worth more than a spreadsheet.
Each one was a mistake that had to be found, measured and fixed.

**The tier cliff is priced, not assumed.** Each supplier's price is the
band the purchase actually falls into, and the band that applies is the
last one whose threshold the purchase has reached. A spend-based band
is measured at the supplier's **base** price -- measuring it at the
discounted price would make the band self-fulfilling, because a deeper
discount would pull the purchase into a band it did not reach.

**A minimum spend is a floor, not an addition.** A business that buys
100 units at 10.00 against an 800 minimum spend pays 1,000, not 1,800.

**A one-off is never compared against a per-period number.** Everything
is compared over the horizon the business states, and the payback
period is reported so the reader can see the shape of the deal. A
consolidation that saves 75 a period but costs 5,000 to make takes
sixty-seven months to pay back, and a business that changes supplier
every year is not better off.

**The rule does not forbid the position the business is already in.** A
business that does not want all its eggs in one basket says so in the
policy, and the tool prices the option and then says it is not allowed.
The rule bites only where an option **raises** a supplier's share above
the limit.

**A gap in service is a gap, not a move.** Moving the category to one
supplier means the others stop, and they keep supplying for their
notice period. If standing the new one up takes longer than the
suppliers being dropped keep supplying, there is a stretch with nothing
coming -- and it is the **shortest** notice among the dropped suppliers
that has to be covered, because that is the first one to run out.

**The cost of the move is spread across the volume that moves.** A
business that already buys two thirds of its volume from a supplier is
making a smaller change than one starting from scratch, and it pays a
smaller share of the cost of the change. Both ends are charged: the cost
of bringing the volume in, and the cost of letting it go.

**A supplier that sells in whole lots is not offered a fraction.** A
move that would leave the giver with half a lot it cannot place, or
give the taker less than a lot, is not a move anybody can make.

**An unreachable band is reported with the number that would reach it.**
A supplier advertising 8.00 a unit from 200 units, against a business
buying 150, must produce the sentence "50 more units would reach it" --
otherwise the buyer never learns the threshold was within reach. The
note is measured against the **whole category**, and it speaks in the
supplier's own terms: a supplier whose bands are measured in spend gets
a note in money, not in units.

**The money and the service are two facts and they do not move
together.** The tool prices the money and reports the scores. It does
not net them off, because the business knows how much a delivery
failure costs and the tool does not.

## Using it

```python
from vca import Category, Policy, Supplier, Tier, plan, render_report

POLICY = Policy(
    material_amount=500.0,       # the difference by which it is worth acting
    horizon_months=12,           # how far ahead the business is thinking
    max_single_supplier_share=0.80,  # no supplier may hold more than this
    move_lead_days=30,           # the days a move takes to stand up
)

COPPER = Category(
    name="copper fittings",
    monthly_units=150.0,
    suppliers=(
        (Supplier(
            name="Northgate",
            unit_price=10.00,
            tiers=(Tier(threshold=100.0, unit_price=8.00),),
            service_score=72.0,
            notice_days=60,
        ), 100.0),
        (Supplier(
            name="Pellworth",
            unit_price=9.50,
            service_score=91.0,
            notice_days=60,
        ), 50.0),
    ),
)

print(render_report(plan((COPPER,), POLICY)))
```

The exported names are the whole interface: `Category`, `Consolidation`,
`Option`, `Outcome`, `Plan`, `Policy`, `Supplier`, `Tier`, `TierBasis`,
`baseline_for`, `consolidate`, `effective_price`, `next_tier`,
`options_for`, `plan`, `render_consolidation`, `render_option`,
`render_plan`, `render_report`, `supplier_cost`.

## The layout

```
src/vca/
├── model.py     # the inputs and the policy: what the business has to tell the tool
├── engine.py    # the judgement: which way of buying a category is cheapest
└── report.py    # what the reader sees

tests/
├── test_vca_engine.py    # the arithmetic, and the rules about what may be compared
└── test_vca_report.py    # the sentences

check_vca_regressions.py  # break the code on purpose, check the tests notice
check_vca_readme.py       # check the README quotes the demo's own output
```

## The checks

**`make check`** runs both of these.

`check_vca_regressions.py` puts every defect that was found while
building the tool back into the source, one at a time, and checks that
the test suite fails each time. There are 31 of them. A defect the
suite still passes is not guarded by anything, and the guard has to be
written before the project is finished -- so the checker is part of the
build, not an afterthought.

`check_vca_readme.py` runs the demo and checks that every block of
output quoted in this README is something the demo actually prints,
character for character. A README that shows made-up output is worse
than one that shows nothing: it tells the reader the tool produces
numbers it does not produce.
