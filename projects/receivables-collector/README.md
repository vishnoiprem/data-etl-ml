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

## The recovery rate is measured against the money being chased

This is the number the tool used to get wrong, and it is worth being
precise about, because the wrong version looks like a plausible
collection rate and is not one.

The report said *"Chasing these brings in 29,007.20, which is 40% of
what is owed."* The 29,007.20 is the money the plan expects to
collect. The 73,041.00 is **everything the customer owes**, including
money the plan was never going to collect: a disputed invoice, a debt
too old to chase, one not yet old enough, one too small to be worth a
call.

Dividing one by the other compares two different populations. The
numerator is the chased subset; the denominator is the whole book. So
the number said the calls were landing **40%** of the time when they
were landing **64%**:

```
chased outstanding  45,021.50
expected recovery   29,007.20
29,007.20 / 45,021.50 = 64%
29,007.20 / 73,041.00 = 40%   <- the old answer
```

Most of the 24 points between the two is money that was never
collectable — a 22,000 debt written off as too old, a 3,200 disputed
invoice, a 1,900 invoice chased three times. Charging the plan with
that gap made a set of calls that land nearly two times in three look
like one that lands two times in five.

So the tool now reports **both**, and says which is which:

```
  Owed by customers being chased             47,871.50

    Chasing these brings in 31,287.20, which is 65% of the 47,871.50 owed by
    the customers being chased, for 70.00 of effort. That is 41% of the whole
    book.
```

They answer different questions, and a merchant needs both:

| figure | the question it answers |
|---|---|
| `recovery_rate_on_chased` | of the money I went after, how much came back? |
| `recovery_rate_on_book` | how much of the debt problem does this plan solve? |

A merchant with a lot of dead debt has a low book rate and a
perfectly good chase rate, and the two numbers have to be able to say
so. The book rate is also the ceiling on the whole effort, so it is
never the higher of the two.

## Whose cost of a call it is

The merchant sets what a call costs, in the policy. Some customers
cost more than that — a courier, a long distance, a difficult
address — so a customer can have a cost of their own, and theirs
wins.

```python
POLICY = CollectionPolicy(cost_per_chase=5.0)     # the standard call
ashcombe = Customer(name="Ashcombe Joinery", cost_to_chase=30.0)
```

This used to be a **dead policy**. The customer's own cost defaulted
to 5.00, so `policy.cost_per_chase` was never read: a merchant who
set the cost of a call to 20 and built the book with default customers
got a plan that charged 5 a call — wrong in the direction that makes
chasing look cheap, and it made the plan chase customers it should
have left alone. Now `cost_to_chase=None` means "use the merchant's
standard", and the policy is read.

## Install and run

```bash
pip install -r requirements.txt
make test
make demo
```

The demo builds a building supplies merchant's overdue book: twenty
invoices across twelve customers, with every case that matters in it.

## What the demo shows

```
==============================================================================
  THE COLLECTION PLAN
==============================================================================

  As at 30 Nov 2026

  THE NUMBERS
----------------------------------------------------------------------------
  Outstanding                              75,891.00
  Expected to come in                      31,287.20
  Cost of chasing                              70.00
  NET VALUE OF THE PLAN                    31,217.20

  Invoices worth chasing                          14
  Customers to ring                                9
  Not worth chasing                                6

  Owed by customers being chased             47,871.50

  THE VERDICT
----------------------------------------------------------------------------
    Chasing these brings in 31,287.20, which is 65% of the 47,871.50 owed by
    the customers being chased, for 70.00 of effort. That is 41% of the whole
    book.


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
  Ashcombe Joinery             1            2,850.00    2,280.00    2,250.00
      INV-2018      28 days overdue, 80% likely to pay, 2,280.00 expected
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
  EXPECTED TO COME IN                            31,287.20
  COST OF CHASING                                    70.00
  NET WORTH OF THE PLAN                          31,217.20


==============================================================================
  WHO TO RING
==============================================================================

  CUSTOMER                INVOICES          OWED     EXPECTED    NET WORTH
  ----------------------------------------------------------------------------
  Redfern Hardware        4            13,700.00    10,960.00    10,955.00
  Whitlock & Sons         1            12,450.00     9,960.00     9,955.00
  Northgate Trading       1             4,250.00     3,400.00     3,395.00
  Ashcombe Joinery        1             2,850.00     2,280.00     2,250.00
  Corrigan Engineering    2             7,700.00     1,745.00     1,740.00
  Kestrel Logistics       1             1,640.25     1,312.20     1,307.20
  Harbour Foods           1             1,180.50       944.40       939.40
  Elm Street Cafe         1               640.75       512.60       507.60
  Pelham Textiles         2             3,460.00       173.00       168.00

  ----------------------------------------------------------------------------
  TOTAL EXPECTED                       31,287.20
  CALLS TO MAKE                                9


==============================================================================
  WHAT IS NOT BEING CHASED
==============================================================================

  INVOICE       CUSTOMER                        AMOUNT
  ----------------------------------------------------------------------------
  INV-1980      Marchmont Schools             3,200.00
      disputed
  INV-2020      Dunmore Vets                    855.00
      not yet due to chase
  INV-2025      Dunmore Vets                      4.50
      too small to chase
  INV-1900      Pelham Textiles              22,000.00
      too old to chase
  INV-1940      Pelham Textiles               1,900.00
      chased three times
  INV-1946      Bexley Foundry                   60.00
      not worth the call

  ----------------------------------------------------------------------------
  NOT CHASED                                             28,019.50
```

### What to read in it

**Corrigan Engineering owes 7,700 across two invoices, and comes
fifth.** They have defaulted before, so the odds on INV-1962 are 25
per cent, and 25 per cent of 6,800 is 1,700. That is worth more than
Kestrel Logistics' 1,640.25 at 80 per cent, which is 1,312, but
less than Ashcombe Joinery's 2,850 at 80 per cent, which is 2,280. So
Ashcombe is chased before Corrigan, and the merchant never chases the
bigger debt first.

**Redfern Hardware is one row, not four.** They owe money on four
invoices, worth 13,700 between them, and one call gets all of it. The
plan says nine calls, not fourteen, and the cost of the whole effort
is 70 pounds rather than 95.

**Ashcombe Joinery is 2,850 and costs 30 to ring.** Every other call
in the book costs the merchant's standard 5. Ashcombe is a long way
away and the courier has to be paid, so their call costs six times
as much. The cost comes off the value of the chase: 2,280 expected
against 30 is 2,250 net, and the plan still chases them — but the
cost is the merchant's to set, and the policy's standard cost of 5
is not a floor that overrides a customer's own 30.

**Pelham Textiles' INV-1945 is worth 3.00 and is chased anyway.**
Five per cent of 60 is 3. It is not worth a call of its own, but
Pelham is being rung for INV-1930, so asking about it costs nothing
extra.

**Bexley Foundry is not chased at all.** Their only debt is worth 3
against a call that costs 5, so chasing them throws money away. The
report says so rather than dropping the invoice silently.

**Every reason is in full.** The skipped table puts the reason on its
own line under the invoice, because "chased three times al…" tells
the credit controller that the invoice has been chased and leaves
them guessing how many times — which is the one thing the reason
exists to say.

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
the odds, and what a call costs. The plan carries the policy it was
built under, so anything working from the plan works from the same
rules.

The two recovery rates are on the plan:

```python
plan.recovery_rate_on_chased   # of the money I went after, how much came back
plan.recovery_rate_on_book     # how much of the debt problem this plan solves
plan.chased_outstanding        # the money being chased
plan.total_outstanding         # everything that is owed
```

## Tests

```bash
make test
```

91 tests. The interesting ones are not about the arithmetic — they
are about which population each rule fires on:

- every debt is either chased or skipped, with no debt in neither list
  and none in both
- the recovery rate is measured against the chased money, and the
  whole-book rate is never the higher of the two
- a customer who is not worth a call is not rung because one of their
  invoices looks good on its own
- the cost of the plan and the net value of the plan are measured the
  same way
- the merchant's standard cost of a call is read, and a customer's own
  cost overrides it
- the two reports are in the same order
- the order is on the money expected, and not on the net
- a worthless invoice is raised on a call that is being made anyway
- no report is wider than the page, and no reason is cut short

## How it is checked

`make regressions` breaks each of the thirty-six defects that were
found while building this, one at a time, and checks the test suite
fails every time. A defect the suite still passes is not guarded by
anything.

Two of them are worth naming, because each produced a number that
looked right and meant something else:

- **The recovery rate divided the expected recovery by the whole
  outstanding book.** The numerator was the money the plan chases and
  the denominator included money the plan was never going to collect.
  It reported 40% where the calls were landing 64% of the time.
  The gap is a population mismatch, and the report now says which
  money the rate is measured against.
- **The merchant's standard cost of a call was never read.** The
  customer's own cost defaulted to 5.00, so `policy.cost_per_chase`
  did nothing. A merchant who set the cost of a call to 20 got a plan
  that charged 5 — wrong in the direction that makes chasing look
  cheap.

Eight of the thirty-six reverts passed silently on the first run, and
in every case the cause was the same: the fixture did not isolate the
rule. Two of them were no-ops on their fixture — `total_cost` summed
over the calls and over the estimates is the *same number*, because
the estimates are partitioned across the calls, so no test could ever
tell them apart. A test that used a price gap of 0.67 could not tell
the correct formula from the wrong one, because both of them
multiplied by something close to 0.67. The cure was to fix the
fixture, never to weaken the assertion.
