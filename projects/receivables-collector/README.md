# Receivables Collection Prioritiser

A merchant's receivables book is a list of overdue invoices and one
person whose whole job is to chase them. There are always more
invoices than there are hours in the day, so something has to decide
which ones get chased.

The obvious answer — chase the biggest debts first — is wrong, and
wrong in a way that costs money. The biggest debt is often owed by
the customer least likely to pay it. Chasing in order of size sends
the credit controller after money that will not arrive, and the
money that will arrive goes uncollected while they are on the phone.

This tool works out which debts are worth chasing, in what order, and
for how much.

## What it does

- **Works out the odds of each debt being paid.** From the
  customer's history: a customer who has defaulted before is a
  different proposition from one who has never been late, and each
  chase already sent lowers the odds further.
- **Ranks the customers by the money expected to come in.** Not by
  the size of the debt, and not by the net value. The money expected
  is what comes in, so it is what decides the order.
- **Charges the cost of a chase once per customer.** One call covers
  every invoice that customer owes, so the cost is one call's cost,
  spread across the invoices it covers.
- **Decides what to chase about the customer, not the invoice.** If
  the customer is worth ringing, they are rung, and every invoice
  they owe is raised on that call.
- **Says what is not being chased, and why.** Every debt is either
  chased or skipped with a reason. There is no third state.
- **Counts the calls.** The merchant's day is made of customers, not
  invoices, so the plan says how many calls it needs.

## The rules it follows

**The order is on the money expected to come in.** A 5,000 debt at 25
per cent is worth 1,250. A 900 debt at 90 per cent is worth 810, and
the 900 is the better chase. Ranking by the size of the debt puts
the 5,000 first, and the merchant chases it, gets nothing, and never
reaches the 900.

**The cost decides whether to chase; the money decides what order.**
Net value is expected money less the cost of the chase. The cost does
not vary with the size of the debt, so subtracting it barely changes
the order, and it throws away the most useful number in the report.
The cost answers "is this worth doing at all". The money answers
"which one first". Those are different questions.

**One call per customer.** A merchant chasing a customer who owes
4,200 across three invoices makes one call, not three. Charging the
cost three times over says the customer is not worth chasing, when in
fact one call covers the lot.

**The decision is about the customer.** A customer worth 500 against
a call that costs 5 is rung, and every invoice they owe is raised on
that call — including the one worth 3 on its own, which costs nothing
extra to ask about because the call is being made regardless.

**A query is not a dispute.** A query is a question, and the customer
might pay once it is answered. A dispute is a refusal, and chasing a
customer who has disputed the invoice does not make them pay it.

**Every debt is accounted for.** A debt that is not chased is
skipped with a reason. A decision the merchant cannot see is a
decision they cannot check.

## Install and run

```bash
pip install -r requirements.txt
make test
make demo
```

The demo builds a building supplies merchant's overdue book: nineteen
invoices across eleven customers, with every case that matters in it.

## What the demo shows

```
==============================================================================
  THE COLLECTION PLAN
==============================================================================

  As at 30 Nov 2026

  THE NUMBERS
----------------------------------------------------------------------------
  Outstanding                              73,041.00
  Expected to come in                      29,007.20
  Cost of chasing                              40.00
  NET VALUE OF THE PLAN                    28,967.20

  Invoices worth chasing                          13
  Customers to ring                                8
  Not worth chasing                                6

  THE VERDICT
----------------------------------------------------------------------------
    Chasing these brings in 29,007.20, which is 40% of what is owed, for 40.00
    of effort.


==============================================================================
  THE WORKING ORDER
==============================================================================

  CUSTOMER                     INVOICES         OWED    EXPECTED   NET WORTH
  ----------------------------------------------------------------------------
  Redfern Hardware             4           13,700.00   10,960.00   10,955.00
      INV-2005      9 days overdue, 80% likely to pay, 5,840.00 expected
      INV-2101      15 days overdue, 80% likely to pay, 2,720.00 expected
      INV-2102      15 days overdue, 80% likely to pay, 1,680.00 expected
      INV-2103      15 days overdue, 80% likely to pay, 720.00 expected
  Whitlock & Sons              1           12,450.00    9,960.00    9,955.00
      INV-1974      19 days overdue, 80% likely to pay, 9,960.00 expected
  Northgate Trading            1            4,250.00    3,400.00    3,395.00
      INV-2001      12 days overdue, 80% likely to pay, 3,400.00 expected
  Corrigan Engineering         2            7,700.00    1,745.00    1,740.00
      INV-1962      41 days overdue, 25% likely to pay, 1,700.00 expected
      INV-1968      52 days overdue, 5% likely to pay, 45.00 expected
  Kestrel Logistics            1            1,640.25    1,312.20    1,307.20
      INV-2016      31 days overdue, 80% likely to pay, 1,312.20 expected
  Harbour Foods                1            1,180.50      944.40      939.40
      INV-2010      24 days overdue, 80% likely to pay, 944.40 expected
  Elm Street Cafe              1              640.75      512.60      507.60
      INV-1990      33 days overdue, 80% likely to pay, 512.60 expected
  Pelham Textiles              2            3,460.00      173.00      168.00
      INV-1930      110 days overdue, 5% likely to pay, 170.00 expected
      INV-1945      95 days overdue, 5% likely to pay, 3.00 expected

  ----------------------------------------------------------------------------
  EXPECTED TO COME IN                            29,007.20
  COST OF CHASING                                    40.00
  NET WORTH OF THE PLAN                          28,967.20


==============================================================================
  WHO TO RING
==============================================================================

  CUSTOMER                INVOICES          OWED     EXPECTED    NET WORTH
  ----------------------------------------------------------------------------
  Redfern Hardware        4            13,700.00    10,960.00    10,955.00
  Whitlock & Sons         1            12,450.00     9,960.00     9,955.00
  Northgate Trading       1             4,250.00     3,400.00     3,395.00
  Corrigan Engineering    2             7,700.00     1,745.00     1,740.00
  Kestrel Logistics       1             1,640.25     1,312.20     1,307.20
  Harbour Foods           1             1,180.50       944.40       939.40
  Elm Street Cafe         1               640.75       512.60       507.60
  Pelham Textiles         2             3,460.00       173.00       168.00

  ----------------------------------------------------------------------------
  TOTAL EXPECTED                       29,007.20
  CALLS TO MAKE                                8


==============================================================================
  WHAT IS NOT BEING CHASED
==============================================================================

  INVOICE       CUSTOMER                REASON                        AMOUNT
  ----------------------------------------------------------------------------
  INV-1980      Marchmont Schools       disputed                    3,200.00
  INV-2020      Dunmore Vets            not yet due to chase          855.00
  INV-2025      Dunmore Vets            too small to chase              4.50
  INV-1900      Pelham Textiles         too old to chase           22,000.00
  INV-1940      Pelham Textiles         chased three times al…      1,900.00
  INV-1946      Bexley Foundry          not worth the cost of…         60.00

  ----------------------------------------------------------------------------
  NOT CHASED                                             28,019.50
```

### What to read in it

**Corrigan Engineering owes 7,700 across two invoices, and comes
fourth.** They have defaulted before, so the odds on INV-1962 are 25
per cent, and 25 per cent of 6,800 is 1,700. That is worth less than
Kestrel Logistics' 1,640.25 at 80 per cent, which is 1,312. So
Kestrel is chased before Corrigan, and the merchant never chases the
bigger debt first.

**Redfern Hardware is one row, not four.** They owe money on four
invoices, worth 13,700 between them, and one call gets all of it. The
plan says eight calls, not thirteen, and the cost of the whole effort
is 40 pounds rather than 65.

**Pelham Textiles' INV-1945 is worth 3.00 and is chased anyway.**
Five per cent of 60 is 3. It is not worth a call of its own, but
Pelham is being rung for INV-1930, so asking about it costs nothing
extra.

**Bexley Foundry is not chased at all.** Their only debt is worth 3
against a call that costs 5, so chasing them throws money away. The
report says so rather than dropping the invoice silently.

**The two lists agree.** The working order and the call list are two
views of the same thing and they are in the same order. When they
disagree, one of them is wrong, and a report you cannot trust is
worse than no report.

## How it works

The model is in `src/collect/model.py`, the working in
`src/collect/engine.py`, and the reports in `src/collect/report.py`.

```python
from datetime import date
from collect import CollectionPolicy, Customer, Debt, build_plan, render_plan

as_of = date(2026, 11, 30)

northgate = Customer(
    name="Northgate Trading",
    annual_value=180_000.0,
    typical_payment_days=21,
    behaviour=PaymentBehaviour.PROMPT,
    cost_to_chase=5.0,
)

debts = [
    Debt("INV-2001", northgate, 4_250.00, date(2026, 11, 18)),
    # ... the rest of the book
]

plan = build_plan(debts, policy=CollectionPolicy(), as_of=as_of)
print(render_plan(plan))
```

`CollectionPolicy` holds the merchant's own rules: the write-off
window, the smallest debt worth a call, the odds of recovery from a
customer who pays and one who does not, how much each chase lowers
the odds, and what a call costs.

## Tests

```bash
make test
```

63 tests. The interesting ones are not about the arithmetic — they
are about which population each rule fires on:

- every debt is either chased or skipped, with no debt in neither list
  and none in both
- the cost of the plan and the net value of the plan are measured the
  same way
- the two reports are in the same order
- the order is on the money expected, and not on the net
- a worthless invoice is raised on a call that is being made anyway
- no report is wider than the page

Every defect found while building this is guarded by a test. The
checker that proves it reverts each defect in turn and confirms the
suite fails on the broken code; a defect whose revert changes
nothing is a defect nobody is guarding, and the checker finds those
too.
