# purchase-order-working-capital-planner

**When does the cash go out, how much of it is tied up, and what is worth moving?**

A book of purchase orders worth 125,500 does not look like a business
about to spend 125,500. It is not. The cash goes out on a *schedule* —
on each invoice's own due date, spread across the year — and the
schedule, not the total, is what tells the business whether it can
afford what it has ordered.

This tool works the schedule out day by day, measures how much cash the
book ties up while the invoices are outstanding, and says which
payments are worth moving: earlier to catch a discount, or later if the
supplier will wait.

---

## The book is a list of invoices, not a list of orders

This is the thing that is easy to get wrong, and getting it wrong is
expensive.

A business that buys 48,000 of tools **every month** is not a business
with one 48,000 order. It is a business with twelve invoices, twelve
due dates, and twelve payments leaving the bank. Price the book once
and every figure is out by a factor of twelve: the working capital
looks like 3,934 when it is really 48,000, and the year's spending
looks like 48,000 when it is really 576,000.

So the tool expands every order into its **occurrences** — every time
the purchase comes round — and everything else follows from that:
the schedule, the working capital, and the value of moving a payment.

```python
from purch import PurchaseOrder, Recurrence

order = PurchaseOrder(
    order_id="PO-1001",
    supplier_name="Gower Toolworks",
    amount=48_000.00,
    net_days=30,
    discount_rate=0.02,
    discount_days=10,
    recurrence=Recurrence(12),   # it comes round monthly
    interval_days=30,
)

len(order.occurrences())   # 12
```

---

## Two moves, and they are opposites

- **Pull forward.** Pay on the discount date instead of the due date.
  The business gets the discount and pays the cash early.
- **Push back.** Pay after the due date, if the supplier allows it.
  The business holds the cash longer and gets nothing for it.

Both are measured against the same thing: what the business's money is
worth over the days moved. The move that gains money is the one to
make, and the tool says which orders those are, by money.

Pulling an order forward twenty days to capture a 2% discount against
a business whose money earns 8% is worth `2% - 0.44%` — and pulling
one forward when the discount is smaller than the cost of the money is
worth **less than nothing**. The tool says so, and says why.

---

## The whole book

```
==============================================================================
  THE BOOK OF PURCHASE ORDERS
==============================================================================

  THE NUMBERS
  ----------------------------------------------------------------------------
  Orders in the book                                5
  The cash it sends out a year            1,055,500.00
  The most tied up at once                  125,500.00
  On                                      2026-01-01
  The average tied up                      105,594.26
  The heaviest single day                    84,000.00
  On                                      2026-03-02
  The cash the business has in hand         250,000.00
  The spare cash at the tightest point      124,500.00
  On                                      2026-01-01
  The business's own money costs                8.00%

  THE VERDICT
  ----------------------------------------------------------------------------
    The book ties up 125,500.00 at its peak, which the business can
    cover with 250,000.00 in hand. The heaviest day is 2026-03-02,
    when 84,000.00 goes out. Start with PO-1001: moving it is worth
    8,995.07 a year.

  WHAT TO MOVE
  ----------------------------------------------------------------------------
  ORDER           SUPPLIER               TERMS        WORTH A YEAR
  ----------------------------------------------------------------------
  PO-1001        Gower Toolworks       2/10 net 30       8,995.07
  PO-1003        Fenner Freight        net 60            1,656.99
  PO-1004        Halloway Print        1.5/20 net 45       342.74

    Ordered by what the move is worth a year, counting each purchase
    as many times as it comes round.

  EVERY ORDER
  ----------------------------------------------------------------------------
  ORDER           SUPPLIER               TERMS        A YEAR      WORTH A YEAR
  --------------------------------------------------------------------------
  PO-1001        Gower Toolworks       2/10 net 30   monthly        8,995.07
      pay early on 2026-01-11, worth 8,995.07 a year
  PO-1002        Cardew Software       0.5/7 net 30  monthly            0.00
      the discount costs more to capture than it pays
  PO-1003        Fenner Freight        net 60        monthly        1,656.99
      pay late on 2026-04-01, worth 1,656.99 a year
  PO-1004        Halloway Print        1.5/20 net 45 quarterly        342.74
      pay early on 2026-01-21, worth 342.74 a year
  PO-1005        Ardley Kitchen Supply net 15        once               0.00
      nothing to move: no discount, no room to pay late

    'Worth a year' is what moving the payment is worth once the purchase
    is counted as many times as it comes round.
```

Read the middle of that table carefully.

**PO-1002 offers a discount and the tool says do not take it.** Half a
percent off for paying seven days early is a 7.9% annual return — but
the business's own money earns 8%, and the cash it would spend early
is worth more than the rebate it would get. Capturing that discount
would make the business worse off.

**PO-1005 has nothing to move at all.** It is a one-off, on net 15, with
no discount and no room to pay late. The tool says that rather than
printing a row of zeroes with no explanation.

---

## One order, on the page

```
==============================================================================
  PAY EARLY -- PO-1001 Gower Toolworks
==============================================================================

  2/10 net 30 on 48,000.00, monthly

  THE NUMBERS
  ----------------------------------------------------------------------------
  The order is worth                        48,000.00
  It comes round                              monthly
  The cash goes out on                     2026-01-31
  If it is moved, the cash goes out on      2026-01-11
  The days the cash moves                  20 earlier
  What one move is worth                       749.59
  What it is worth a year                    8,995.07

  THE VERDICT
  ----------------------------------------------------------------------------
    Paying on 2026-01-11 instead of 2026-01-31 takes the discount of
    960.00 and costs the business 210.41 of the money it holds. That
    is worth 8,995.07 a year, counting it monthly.
```

Two numbers, and they are not the same number: **749.59** is what one
payment moved is worth, **8,995.07** is what it is worth once the
purchase is counted as the twelve times a year it comes round. A
decision is made on the second one.

---

## The part that is easy to get wrong: this is not the bank balance

A trading business buys goods and sells them. The cash it pays out
comes back in. Subtracting a year's purchases from an opening balance
would report a perfectly healthy business as 805,500 short — a number
that is both alarming and meaningless.

What the book actually ties up is the **working capital**: cash
committed to invoices that have been raised and not yet paid. So the
tool's "spare cash" is what the business holds *less* what the book
has committed, and the business is short on a day when the book
commits more than the business can stand behind.

The question the tool answers is not "does the business end the year
broke". It is **"on which days does the book commit more than the
business can stand behind"** — and, when the answer is never, it says
so plainly.

---

## The figures, and what each one is

| figure | what it is |
|---|---|
| **The cash it sends out a year** | every payment in the horizon, counted with the repeats |
| **The most tied up at once** | the peak of the working capital: the day the business is most committed |
| **The average tied up** | the working capital averaged over the year — the number a balance sheet carries |
| **The heaviest single day** | the most money that goes out on one day |
| **The spare cash at the tightest point** | cash in hand less what the book has committed, at its worst |

The peak and the average are not the same number and must never be
printed in the same column: a book that runs smoothly has a high
average and a low peak, and a book that swings has a high peak and a
low average.

---

## How to use it

```python
from purch import Funding, PurchaseOrder, Recurrence, plan

funding = Funding(
    available_cash=250_000.00,
    cash_yield=0.08,
    borrowing_rate=0.12,
    standard_net_days=30,
)

orders = [
    PurchaseOrder(
        order_id="PO-1001",
        supplier_name="Gower Toolworks",
        amount=48_000.00,
        invoice_date=date(2026, 1, 1),
        net_days=30,
        discount_rate=0.02,
        discount_days=10,
        recurrence=Recurrence(12),
        interval_days=30,
    ),
]

result = plan(orders, funding)
print(result.reason)                # why, in words
print(result.total_annual_value)    # 8995.07
```

**`available_cash` is the cash the business can stand behind**, not the
bank balance at the start of the year. It is compared against the
working capital the book ties up, which is the only comparison that
means anything.

---

## What is in the box

```
src/purch/
  model.py     the inputs: PurchaseOrder, Occurrence, Recurrence, Funding, Pull, Plan
  engine.py    the judgement: the schedule, the working capital, the moves
  report.py    what the reader sees: render_plan, render_order, ...
scripts/
  run_demo.py  a worked example on a book of five orders
tests/
  test_pw_engine.py   the schedule, the working capital, the moves
  test_pw_report.py   what the report says
check_pw_regressions.py  breaks each defect on purpose and checks the tests notice
check_pw_readme.py       checks this README quotes the demo's real output
```

`model.py` holds what the business knows; `engine.py` decides;
`report.py` says it in words. Nothing in `engine.py` formats anything.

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
python3 check_pw_regressions.py
python3 check_pw_readme.py
```

There are no third-party dependencies beyond `pytest`. The tool is
standard library only.

---

## The tests, and what they are for

A passing suite does not prove the tool works. A test that cannot fail
on the broken code is not guarding anything. So every defect found
while building this is listed in `check_pw_regressions.py`, put back
into the source one at a time, and the suite is run: if the suite still
passes, the defect is not guarded and the guard has to be written
before the project is finished.

```
24 of 24 defects are guarded by a test
every defect found while building this is guarded by a test
```

The defects include the purchase coming round as many times as the
horizon allows rather than as many times as it comes round, the
schedule counting the order once instead of once per repeat, the value
of a move not being multiplied by the recurrence, the threshold being
applied to one occurrence rather than to the year, the spare cash
being taken as the bank balance, and the shortfall being the balance
on the first bad day rather than the worst of it.

---

## What this tool does not do

- It does not decide *which* invoices to pay early on their own
  merits. That is `early-payment-discount-analyser`, which prices the
  invoices in front of it with the cash and the deadlines.
- It does not price the supplier's credit. That is
  `supplier-payment-terms-negotiator`, which prices credit per
  supplier against the business's own cycle.
- It does not model sales, revenue, or the bank balance. It models the
  purchase book and the cash that book commits.
- It does not compound. The daily rate is a simple rate, applied the
  same way on both sides of the comparison so the comparison is fair.
