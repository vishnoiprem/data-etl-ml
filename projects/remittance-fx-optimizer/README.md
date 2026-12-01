# Remittance FX Optimizer

Work out which route a cross-border payment should take: what it costs,
when the money arrives, and whether it can be used at all.

A bank sending money across borders has several routes it can use, and
they are not interchangeable. A SWIFT transfer through a correspondent
bank is slow and expensive but works anywhere. A SEPA transfer is cheap
and fast but only inside the euro area. A local clearing system in the
destination country is cheap and fast but only works for that country
and only for local accounts.

## What it decides

- **Which route to use.** The cheapest route that can do the job wins.
  "Can do the job" means it can carry the amount, deliver it in the
  right currency, arrive by the right date, and pay the recipient in
  the way the recipient is being paid.
- **What the payment really costs.** Not the fee. The fee is what the
  bank charges; the spread is what the exchange rate costs, and it is
  charged in the amount the recipient receives rather than on any
  statement. On almost every route the spread is the larger part.
- **When the money arrives.** A deadline, not a ranking. A route that
  arrives on the 13th at a lower cost beats one that arrives on the
  12th at a higher cost; a route that arrives after the 14th is not an
  option at all, however cheap it is.
- **Whether a route can be used at all.** A closed corridor, a payout
  method that does not match, a route that cannot carry the amount, a
  route that is too slow, a route that does not settle on the day of
  the payment, and a same-day rail that has to credit a named account.

## The thing that decides everything

**A route with no fee is not free.** The spread is charged in the
amount the recipient receives, and it does not appear on a fee
schedule. A local rail that charges four pounds and takes 0.35% of
the rate costs thirty-four pounds, and a report that shows the fee
alone understates it by most of its size.

That is why the total cost is `fee + spread`, and why the routes are
ranked on the total cost and not on the fee. Scoring on the fee picks
the route that costs the customer more.

The spread is measured by converting what the recipient gets back into
the sending currency and comparing it with what was sent. The
difference is what the spread took.

## The output

The day's payments, and what they cost:

```
==============================================================================
  REMITTANCE QUEUE
  8 payments
==============================================================================
  ID            AMOUNT  ROUTE                         FEE    TOTAL  ARRIVES   
  ----------------------------------------------------------------------------
  REM-001    45,000.00  SEPA instant transfer        0.90    54.90  2026-11-30
  REM-002     8,500.00  India IMPS local clearing    4.50    34.25  2026-12-01
  REM-003    12,000.00  Mexico SPEI local cleari…    4.00    58.00  2026-12-01
  REM-004     3,000.00  NO ROUTE                        -        -  -         
  REM-005   120,000.00  SWIFT priority             215.00   755.00  2026-12-01
  REM-006     9,000.00  SEPA cash out               13.50    49.50  2026-12-01
  REM-007     4,200.00  Vietnam domestic transfer    2.80    23.80  2026-12-01
  REM-008     5,000.00  SEPA standard transfer       0.70    13.20  2026-12-01

  Total fees charged           241.40
  Cost of the exchange rates   747.25
  Total cost to the customers  988.65
  Payments without a route     1

==============================================================================
```

## A quote

```
==============================================================================
  REMITTANCE ROUTE
  REM-001 -- 45,000.00 GBP to Rheinwerk Maschinen GmbH in DE
==============================================================================

------------------------------------------------------------------------------
  THE RESULT
------------------------------------------------------------------------------
  Route                       SEPA instant transfer
  Rail                        SEPA
  Fee                         0.90 GBP
  Exchange rate               1.1680 (GBP/EUR)
  Rate spread                 0.12%
  Recipient receives          52,496.93 EUR
  Arrives                     2026-11-30
  Needed by                   2026-12-05
  Delivery                    Same day


------------------------------------------------------------------------------
  WHAT IT COSTS
------------------------------------------------------------------------------
  Fee charged                 0.90 GBP
  Cost of the exchange rate   54.00 GBP
  Total cost                  54.90 GBP

  The exchange rate costs 54.00 GBP, which is not charged on the statement. It
  comes out of what the recipient receives, and it is 0.12% of the amount
  sent.


------------------------------------------------------------------------------
  THE ROUTES THAT WERE NOT CHOSEN
------------------------------------------------------------------------------
  ROUTE                             FEE  SPREAD TOTAL COST  RECIPIENT GETS
  SWIFT priority                 102.50   0.45%     305.00  52,323.48
  SEPA standard transfer           0.70   0.25%     113.20  52,428.60

  Rejected:
    SWIFT standard: The route delivers in 3-5 business days, which is slower
    than the 2-3 business days the payment needs.
    SEPA cash out: The cash out payout does not match the way the recipient is
    being paid.

------------------------------------------------------------------------------
  NOTES
------------------------------------------------------------------------------
  - SEPA instant transfer costs 250.10 less than SWIFT priority, once the
    exchange rate spread is counted.
  - SEPA instant transfer costs 58.30 less than SEPA standard transfer
    overall, even though its fee is 0.20 higher, because the exchange rate is
    better.
  - 2 route(s) were available but could not be used.

==============================================================================
```

## The rules that are easy to get wrong

**A deadline is not a preference for speed.** Buying a same-day route
for a payment that can wait three days is spending the customer's
money on speed they did not ask for. The winner is the cheapest route
that meets the deadline, not the fastest one.

**An unidentified recipient rules out the same-day rails, not the
payment.** A same-day payout credits the recipient's account straight
away, which means it has to know which account. A rail that moves the
money as a document between two banks does not: the money arrives and
the payee is identified afterwards. So the payment still goes, on a
slower route.

```
==============================================================================
  REMITTANCE ROUTE
  REM-008 -- 5,000.00 GBP to Rosslare Chandlery Ltd in DE
==============================================================================

------------------------------------------------------------------------------
  THE RESULT
------------------------------------------------------------------------------
  Route                       SEPA standard transfer
  Rail                        SEPA
  Fee                         0.70 GBP
  Exchange rate               1.1680 (GBP/EUR)
  Rate spread                 0.25%
  Recipient receives          5,825.40 EUR
  Arrives                     2026-12-01
  Needed by                   2026-12-01
  Delivery                    Next day


------------------------------------------------------------------------------
  WHAT IT COSTS
------------------------------------------------------------------------------
  Fee charged                 0.70 GBP
  Cost of the exchange rate   12.50 GBP
  Total cost                  13.20 GBP

  The exchange rate costs 12.50 GBP, which is not charged on the statement. It
  comes out of what the recipient receives, and it is 0.25% of the amount
  sent.


------------------------------------------------------------------------------
  THE ROUTES THAT WERE NOT CHOSEN
------------------------------------------------------------------------------
  ROUTE                             FEE  SPREAD TOTAL COST  RECIPIENT GETS
  SWIFT priority                  42.50   0.45%      65.00  5,813.72

  Rejected:
    SWIFT standard: The route delivers in 3-5 business days, which is slower
    than the next day the payment needs.
    SEPA instant transfer: The route pays the recipient the same day, which
    needs a named account, and the recipient has not been identified.
    SEPA cash out: The cash out payout does not match the way the recipient is
    being paid.

------------------------------------------------------------------------------
  NOTES
------------------------------------------------------------------------------
  - SEPA standard transfer costs 51.80 less than SWIFT priority, once the
    exchange rate spread is counted.
  - 3 route(s) were available but could not be used.

==============================================================================
```

**The spread on the report is the spread that was charged.** The bank
takes a spread on the rate it quotes, and the route takes its own
margin on top of it. The customer pays both, so the number shown is
the sum of the two.

**A rejected route is still priced.** A rejection with no price on it
tells the customer nothing, so the routes that were passed over are
shown with what they would have cost and why they were passed over.

## The policy

The bank's own rules live in `RoutingPolicy`:

| Setting | What it decides |
| --- | --- |
| `max_fx_spread` | The widest exchange rate spread the bank will offer. |
| `max_fee` | The largest fee the bank will charge on a single payment. |
| `allow_late` | Whether a route that misses the required-by date can be used at all. |
| `min_payment` | The smallest amount the bank will send. |
| `max_payment` | The largest amount the bank will send on a single payment. |

The catalogue of routes and corridors lives in `routes.py`, not in the
engine. A different bank has a different one.

## Using it

```python
from remittance_fx_optimizer import RoutingPolicy, route_batch, render_result

results = route_batch(payments, ROUTES, CORRIDORS, fx_quotes, RoutingPolicy())
for result in results:
    print(render_result(result))
```

`route_payment()` returns a `RoutingResult` carrying the chosen route,
the alternatives that were not chosen, the routes that were rejected
and why, and the notes. `RoutingResult.cheapest` is the total cost of
the chosen route: the fee plus what the exchange rate took.

Two reports: `render_result` for one payment, and `render_queue` for
the day's payments. Each one fits a 78-column page.

## Running it

```
make test         # run the tests
make demo         # run the demo
make lint         # check the style
make regressions  # prove the tests guard the defects
make readme       # regenerate this README from the demo
```

## The tests

The suite is 98 tests, and every defect found while building this is
guarded by one of them. `check_fx_regressions.py` proves it: it breaks
the source in each of the ways it was broken while being built, and
checks that the suite catches every one.

A test that cannot fail on the broken code is not guarding anything,
so each of those reverts is checked to actually change the behaviour.
Several of the reverts passed silently the first time, because the
fixture did not isolate the rule it was meant to guard:

- the test for the choice of route passed with the routes scored on
  the fee again, because the wide-spread route was rejected by the
  policy's spread limit and so never reached the comparison;
- the tests for the report passed with the total cost replaced by the
  fee, because they asserted on the label rather than on the figure;
- the test for the spread on the report passed with the route's own
  margin shown instead of the sum, because every rate in the
  catalogue quotes a zero spread and so the two are the same number.

Each of those tests was rewritten to use cases where the two rules
disagree.
