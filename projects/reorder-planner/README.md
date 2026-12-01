# Inventory Reorder Planner

Decide what to reorder, how much, and when — based on what actually sold,
what it costs to hold, and what happens when you get it wrong.

## The problem this solves

Reorder planning fails in one of two directions, and both are expensive:

**You run out.** The plan was built on last quarter's numbers, the
demand moved, and the product has been unavailable for a fortnight. The
sales that were lost are not in the data, so the forecast drops, so the
plan orders less, so it runs out again. The spiral is quiet and it never
stops on its own.

**You drown in stock.** The plan is cautious, so it holds twice what it
needs. The cash is tied up, the shelf space is gone, and the units
that do not sell get written off. A plan that chases zero stockouts is
usually the wrong plan, and the tool that recommends it is measuring the
wrong thing.

This plans from the demand that actually existed, prices the risk of
running out, charges the cost of holding stock, and refuses to
recommend an order that cannot be placed.

## The core idea

```
demand        = sold + lost            (a stockout is not zero demand)
target        = demand over the lead time + one more period + safety stock
safety stock  = service level × variation in demand over the lead time
order         = target − stock on hand − stock on the way
```

Five judgements do the work, and each of them is a place where the
obvious implementation is wrong:

**The average demand includes the sales that were lost.** This is the
single most expensive bug in inventory planning, and it is invisible,
because the numbers keep going down smoothly. A stockout is not a
period with no demand; it is a period where demand was turned away.

**Safety stock covers the lead time, not the whole period.** The stock
has to survive the time between ordering and receiving, plus the
variation in demand during that time.

**A stockout costs the lost margin, not the lost revenue.** The
customer still buys the product somewhere else, or not at all. Either
way the business has lost the margin it would have made, not the whole
sale price. Counting the full price makes a stockout look two thirds
more expensive than it is.

**A lumpy product is planned against its peak, not its average.** A
product that sells almost nothing all year and a great deal in one
month cannot be planned on an average, because the average describes
neither the quiet months nor the busy one.

**An order has to be executable.** If units come in packs of 20 and the
minimum order is 10, the plan says 40 or it says 20 — never 45. A plan
nobody can place is not a plan.

The cost that decides everything is the **total relevant cost**: the
holding cost of the stock left on the shelf, plus the cost of placing
the order, plus what a stockout is expected to lose. The purchase cost
of the units is *not* in it — those units will be sold, so buying them
is not a cost of the decision, it is the thing the decision enables.

## The output

```
REORDER LIST

product            sku        on hand   target   order    spend         cost        
------------------------------------------------------------------------------------------
Mechanical Keyboa… KB-MECH-87 25        51       30       $1,140.00     $133.12     
Espresso Machine … ESP-PRO-01 4         16       12       $3,720.00     $1,056.90   
Thermal Printer 8… PRN-THERM… 9         18       20       $1,920.00     $116.98    
USB-C Cable 2m     CBL-USB-C… 140       28       -        -             $16.72      
A4 Paper Ream      PPR-A4-RE… 400       75       -        -             $28.74      

on hand is what is available now, including stock on the way
cost is holding plus ordering plus the expected stockout
```

Read that list and three things jump out.

**The Mechanical Keyboard ran out of stock four times in six months.**
Its demand is 22.67 a month but it only sold 17. The plan is built on
22.67, so it orders for the demand that was turned away as well as the
demand that was met.

**The Thermal Printer gets an order of 20 units** when the target is 18
and only 9 are on hand. 9 more would reach 18. The supplier sells in
packs of 20, so 9 is not a thing that can be ordered — 20 is.

**The A4 Paper Ream has 400 units on the shelf against a target of 75.**
The plan says hold, and does not order. That is the quiet win: it stops
the business buying more of something it already cannot shift.

## Why the keyboard is ordered 30

```
DECISION: Mechanical Keyboard 87 (KB-MECH-87)
============================================================

  action        ORDER
  order         30 units
  reorder point 28 units
  target        51 units

DEMAND
  average demand   22.67 per period
  average sold     17.00 per period
  demand used      22.67 per period
  biggest period   25 units
  lost to stockout 34 units

COST
  holding        $34.20
  ordering       $40.00
  expected stockout $58.92
  purchase       $1,140.00
  total          $133.12

WHY
  - 4 of 6 periods ran out of stock, so the plan is built on demand that includes the sales that were lost
  - a stockout is expected to cost 58.92 in lost margin
```

**Average demand 22.67 and average sold 17.00.** That gap is the whole
project. The plan is working from 22.67, not 17, because 17 is what
the product managed to sell while it was out of stock.

The total cost of the decision is **$133.12**: $34.20 of holding, $40
to place the order, and $58.92 of expected stockouts. The $1,140 of
stock being bought is not part of it, because that stock gets sold.

## When the plan cannot cover the busiest month

```
PLAN SUMMARY
============================================================

  products considered   5
  orders to place       3
  units to order        62
  spend on stock        $6,780.00

COST OF THE PLAN
  holding              $170.10
  ordering             $135.00
  expected stockout     $1,047.36
  total                $1,352.46

  NOTE: some products were cut back to stay within a limit.
    - Espresso Machine Pro

  WARNING: the plan does not cover the busiest period for:
    - Espresso Machine Pro: target 16 units against a peak of 28
```

The Espresso Machine sells 28 units in December and almost nothing the
rest of the year. Its average is under 5 a month, so a plan built on
the average would order for a quiet year and miss the one month that
mattered.

This plan does not make that mistake — it sets the target from the
peak. But the target it wants is 64 units, which is $19,840 of stock,
and the $5,000 limit says no. So the target is cut to 16.

**And the plan says so, loudly.** The warning is not decoration. It is
the most important line on the page: this plan will run out in December
unless somebody raises the stock limit or expedites the order. A buyer
who reads only the reorder list would order 12 units and find out in
December.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Use

```bash
make demo      # five products, each a different trap
make test      # the test suite
make regressions  # break the code on purpose, check the tests notice
make readme    # check this README quotes the demo's own output
```

## The five demo products

| product | what it is | what it shows |
|---|---|---|
| `USB-C Cable 2m` | steady demand, healthy stock | the plain case |
| `Mechanical Keyboard` | ran out four times in six months | the stockout spiral |
| `Espresso Machine Pro` | sells 28 in December, 1 in July | the lumpy product |
| `Thermal Printer 80mm` | the plan wants 9, the supplier sells in 20s | the pack-size trap |
| `A4 Paper Ream` | 400 on the shelf against a target of 75 | too much stock |

## How it is checked

`make regressions` breaks each of the twenty-three defects that were
found while building this, one at a time, and checks the test suite
fails every time. A defect the suite still passes is not guarded by
anything.

Three of those defects are worth naming here, because each one produced
a number that looked right and meant something else:

- The stockout risk was **only charged for products that had already
  run out**, which made a new product look risk-free and a proven one
  look dangerous.
- The **on hand** column showed the post-order level, which meant a
  product with plenty of stock showed a negative number.
- A product that needed no order was **listed first**, because the
  sort was by how short it was and the most stock is the least short.
