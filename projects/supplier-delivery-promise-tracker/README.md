# supplier-delivery-promise-tracker

**Who keeps their promises, what the late ones cost, and which relationships
are worth fixing.**

A supplier promises twenty days. The delivery is a date. The gap between them
is a service failure, and it is measured every time. This tool works out
which suppliers keep their promises, what the lateness actually costs, and
which two or three are worth a phone call.

---

## A late delivery is a one-off event. Unreliability is a permanent condition.

That distinction is the whole of this tool, and it is easy to get wrong.

One delivery fifteen days late is an incident: the business waits, it might
run out, the cost is what happens on that occasion. But a supplier that is
*frequently* late is something else entirely, because the business cannot
plan against a promise it knows is unreliable. It does two things: it orders
earlier than it needs to, and it carries more stock than it needs, so that a
late delivery does not stop the works.

**That extra stock is insurance, and it is the real cost.** The business
holds it, pays for it, and gets no use out of it. It is money tied up in the
warehouse purely because the supplier cannot be trusted to do what it said.

So the tool reports two different numbers and never mixes them:

- **What the late days cost.** The cash held over, the bill for what
  happened on the days that went wrong.
- **What the unreliability costs a year.** The insurance stock the business
  carries because of it, priced at the cost of money and the cost of holding
  stock, every year, for as long as the supplier behaves this way.

The first is a bill for something that happened. The second is a standing
cost, and the second is the one that decides whether a supplier is worth a
conversation.

---

## The three costs, and why they must never be in one column

| figure | what it is |
|---|---|
| **The stoppages** | what the deliveries that halted the business cost |
| **The late days** | the bill for what happened on the days that went wrong |
| **The insurance stock** | the standing cost of carrying stock nobody needs |

They are different kinds of number. A stock is a balance-sheet quantity and a
cost is a flow; a stoppage is a production halt and a late day is a few days
of interest. Printing them in one column invites the reader to add them up,
and their sum is the figure the business actually decides on — but only
because the engine adds them deliberately, with each one priced the right
way.

---

## The part that is easy to get wrong: the payment is not late

The business pays on the due date whether or not the goods have arrived.
That is how purchase orders work, and it means **lateness does not make the
payment late**.

The tempting measure is therefore the days the cash is held over past the
due date. Measured on the worked example below, that figure is **0.00** —
every late delivery arrived comfortably before its invoice fell due. A tool
built on it would report a cost of nothing while eleven deliveries were late.

The honest measure is the money that was tied up in goods the business could
not use, sell or put to work, for the days the goods were late. That is the
cost of money on the amount paid, for the days late — and it is what the tool
prices.

There is a second figure the tool reports and does **not** price: the days
the cash was held over past the due date. It is worth knowing, because it is
the case where the business is out of pocket on both counts, but it is the
minority of cases and it is not the common one.

---

## The insurance stock covers the worst lateness, not the average

Insurance is bought for the case the business cannot survive. If a delivery
came forty days late and the business held fifteen days of extra stock, the
line stopped anyway and the insurance was worthless.

Measured over four shapes of lateness:

| shape | average over the late | worst | the average under-covers |
|---|---|---|---|
| all late by about ten, every time | 10.4 | 12 | yes |
| one in five 40 days late | 40.0 | 40 | no |
| uneven: 2, 3, 40 days | 15.0 | 40 | yes |
| one in three 30 days late | 30.0 | 30 | no |

The average of the late deliveries is below the worst in every uneven case,
and uneven is exactly the case where the insurance matters most. So the cover
is the worst lateness, and the frequency is reported alongside it so the
reader can see a forty-day cover bought for a once-a-five event and decide
whether a penalty clause would serve them better.

---

## A stoppage has to be priced, and only the business can price it

A delivery that stops the business is a production halt: the line waits, the
shift is paid for and produces nothing, and the customer waits too. It is
worth far more than a few days of interest.

The business knows what a halt costs and the tool cannot work it out — a
day's lost output depends on what the business makes, which is not derivable
from a list of delivery dates. So the business is asked for it, the same way
it is asked for its cost of money.

Without that figure the book ranks the supplier that halted the works
*below* one that was merely slow, and the report tells the business to go
and talk to the wrong supplier. When the business has not said, the
stoppages are counted and reported but not priced, and the report says so
rather than pretending the cost was zero.

---

## Two rates, and the money one decides

A supplier that is on time for nine small orders and late for one large one
has a perfect record by count and a broken one by value. The business is
exposed to the broken one, so the rate that decides is the rate by money.

Both are reported. Neither is allowed to stand in for the other.

---

## The whole book

```
==============================================================================
  THE BOOK OF SUPPLIERS
==============================================================================

  THE NUMBERS
  ----------------------------------------------------------------------------
  Suppliers in the book                              6
  What the book spends                       552,500.00
  What unreliability costs a year            68,419.53
  The stoppages, what they cost             36,000.00
  The late days, as a bill for what happened       835.53
  The insurance stock, a year                31,584.00
  The deliveries that stopped the business            2
  The money in goods that have not arrived    30,000.00
  The money paid for, and not yet received    323,300.00
  The business's own money costs                  8.0%

  THE VERDICT
  ----------------------------------------------------------------------------
    The book costs 68,419.53 a year in unreliability across 4 judged
    suppliers, and 2 deliveries stopped the business. Start with
    Ardley Kitchen Supply, Gower Toolworks, Fenner Freight.

  WORTH A CONVERSATION
  ----------------------------------------------------------------------------
  SUPPLIER               ON TIME BY MONEY      WORTH A YEAR
  ----------------------------------------------------------------------
  Ardley Kitchen Supply             0.0%        36,572.05
  Gower Toolworks                  16.8%        30,208.55
  Fenner Freight                   68.0%           679.69

    Ordered by what the unreliability costs a year: the stoppages,
    the late days and the insurance stock, together.

  NOT WORTH A CONVERSATION YET
  ----------------------------------------------------------------------------
  Halloway Print                   80.9%           225.67

    These suppliers are unreliable, but not unreliable enough to
    cost more than 500 a year to fix.

  EVERY SUPPLIER
  ----------------------------------------------------------------------------
  SUPPLIER               ON TIME      WORTH A YEAR          VERDICT
  --------------------------------------------------------------------------
  Ardley Kitchen Supply      0.0%        36,572.05  REPLACE
      2 stoppages and 5 late of 5, nothing to negotiate
  Gower Toolworks           16.8%        30,208.55  FIX
      5 late of 6, average 15.0 days, worth 30,208.55 a year
  Fenner Freight            68.0%           679.69  FIX
      2 late of 6, average 1.5 days, worth 679.69 a year
  Bracken Steel             75.9%           564.27  NOT ENOUGH TO SAY
      only 4 deliveries on the record, too few to judge
  Halloway Print            80.9%           225.67  FIX
      1 late of 5, average 1.0 days, worth 225.67 a year
  Caldon Packaging          50.4%           169.29  NOT ENOUGH TO SAY
      only 2 deliveries on the record, too few to judge

    'On time' is the share of the money that arrived on the day it
    was promised. 'Worth a year' is the stoppages, the late days
    and the insurance stock the business carries to cover them.
```

Read that table carefully, because three things in it are the point of the
tool.

**Ardley comes first, and it is not the most expensive supplier by
accident.** It is first because it *stopped the business twice*. The rule is
explicit: a supplier that halted the works outranks one that merely cost
money, whatever the money says. There is no point negotiating a lead time
with a supplier that has already cost the business a shift.

**Halloway Print is `FIX` and is not on the list.** That is not a
contradiction. The verdict says how bad a supplier is; the list says what is
worth a conversation. Halloway is unreliable — 80.9% by money — but it costs
225.67 a year to fix, which does not clear the bar of 500. The tool says so
rather than dropping it silently or, worse, calling it reliable.

**Bracken Steel costs more than Fenner Freight and says less.** Four
deliveries is not a record. The tool says "not enough to say" rather than
producing a confident verdict from four data points.

---

## One supplier, on the page

```
==============================================================================
  REPLACE -- Ardley Kitchen Supply
==============================================================================

  THE NUMBERS
  ----------------------------------------------------------------------------
  Deliveries that have arrived                        5
  Deliveries still to come                             0
  On time, by count                                 0.0%
  On time, by money                                 0.0%
  Arrived late                                         5
  On average, days late                              2.8
  The worst, days late                                 5
  The deliveries that stopped the business             2
  What the stoppages cost                     36,000.00

  The lead time promised                               7 days
  The lead time the record supports                   10 days
  The gap between them                                 3 days

  THE THREE COSTS
  ----------------------------------------------------------------------------
  The stoppages, what they cost                36,000.00
  The late days, a bill for what happened          12.05
  The extra stock carried as insurance          2,000.00
  What that stock costs a year                    560.00
  What it all costs a year                     36,572.05

  THE VERDICT
  ----------------------------------------------------------------------------
    0.0% of the money arrived on time, 5 deliveries were late, and 2
    of them stopped the business. The unreliability costs 36,572.05 a
    year, of which 36,000.00 is the stoppages themselves. There is
    nothing to negotiate.
```

Read the costs block against the numbers above it. The insurance stock is
2,000 — which is 400 a day of demand times the **five** days of worst
lateness, not the 2.8-day average. The average is reported because it is
what the lateness usually is; the cover is the worst because that is what
the insurance has to survive.

And note that the late days cost 12.05 against stoppages of 36,000. The
headline cost of a bad supplier is almost never the interest on the money.
It is the halts, and the stock, and the interest.

---

## The verdicts, and what they do not mean

| verdict | what it says |
|---|---|
| `RELIABLE` | the supplier keeps its promises and has never stopped the business |
| `WATCH` | usually on time, occasionally not |
| `FIX` | unreliable, and there is something to do about it |
| `REPLACE` | unreliable, and nothing can be done about it |
| `NOT ENOUGH_TO_SAY` | the record is too short to judge |

**The verdict says how bad the supplier is, and nothing about what it
costs.** Mixing the two is a trap: a supplier that is 68% on time is
unreliable whether its lateness costs fifty pounds a year or fifty
thousand, and a verdict that says "watch" because the problem is cheap
tells the reader the supplier is reliable when it is not. What it costs
decides whether the supplier appears on the list worth a conversation, and
that is a separate question with a separate answer.

---

## How to use it

```python
from datetime import date
from deliv import Delivery, Funding, Supplier, plan

funding = Funding(
    available_cash=250_000.00,
    cash_yield=0.08,
    borrowing_rate=0.12,
    carrying_cost=0.20,
    stoppage_cost=18_000.00,
)

supplier = Supplier(
    supplier_name="Gower Toolworks",
    daily_demand=5_000.0,
    required_lead_days=20,
    deliveries=(
        Delivery(
            delivery_id="D-01",
            supplier_name="Gower Toolworks",
            amount=50_000.00,
            order_date=date(2026, 1, 1),
            promised_date=date(2026, 1, 21),
            delivered_date=date(2026, 1, 21),
        ),
    ),
)

result = plan([supplier], funding)
print(result.reason)
print(result.worth_fixing)
```

**`daily_demand` is what makes the insurance stock computable.** A supplier
that is late forces the business to hold extra stock to cover the days it
might be let down, and the size of that stock is the supplier's own daily
demand times the days of lateness the business has to cover. Without it the
tool can say a supplier is unreliable but not what that unreliability costs,
and the cost is the whole point.

**`stoppage_cost` is what the business knows and the tool cannot work out.**
Leave it at zero and the stoppages are counted and reported but not priced,
and the report says so.

---

## What is in the box

```
src/deliv/
  model.py     the inputs and the policy: Delivery, Funding, Supplier, Service, Plan
  engine.py    the judgement: the rates, the costs, the verdicts
  report.py    what the reader sees: render_plan, render_service
scripts/
  run_demo.py  a worked example on a book of six suppliers
tests/
  test_dp_engine.py   the rates, the costs, the verdicts, the ranking
  test_dp_report.py   what the report says
check_dp_regressions.py  breaks each defect on purpose and checks the tests notice
check_dp_readme.py       checks this README quotes the demo's real output
```

`model.py` holds what the business knows; `engine.py` decides; `report.py`
says it in words. Nothing in `engine.py` formats anything.

---

## Running it

```bash
make test         # the test suite
make demo         # the worked example
make regressions  # break each defect on purpose, check the tests notice
make readme       # check this README quotes the demo's real output
```

or, without `make`:

```bash
python3 -m pytest
python3 scripts/run_demo.py
python3 check_dp_regressions.py
python3 check_dp_readme.py
```

There are no third-party dependencies beyond `pytest`. The tool is standard
library only.

---

## The tests, and what they are for

A passing suite does not prove the tool works. A test that cannot fail on
the broken code is not guarding anything. So every defect found while
building this is listed in `check_dp_regressions.py`, put back into the
source one at a time, and the suite is run: if the suite still passes, the
defect is not guarded and the guard has to be written before the project is
finished.

```
18 of 18 defects are guarded by a test
every defect found while building this is guarded by a test
```

The defects include the late days being priced on the days past the due date
instead of the days late, the insurance stock being sized on the average of
the late deliveries instead of the worst, a stoppage being counted but never
priced, the stoppages not being part of the annual cost, the verdict
depending on what the supplier costs, a supplier that halted the works not
being ranked first, a pending delivery being counted as late, and the
"money paid for and not received" being a cost rather than a tie-up.

---

## What this tool does not do

- It does not decide what a supplier should be paid, or when to pay.
  That is `supplier-payment-terms-negotiator` (credit per supplier) and
  `purchase-order-working-capital-planner` (the cash schedule of the book).
- It does not model sales, revenue, or the bank balance. It models the
  deliveries and what the business has to carry because of them.
- It does not compound. The daily rate is a simple rate, applied the same
  way on both sides of the comparison so the comparison is fair.
- It does not guess. Where the business has to supply a fact — its cost of
  money, its carrying cost, what a stoppage costs, a supplier's daily
  demand — the tool asks for it rather than inventing one.
