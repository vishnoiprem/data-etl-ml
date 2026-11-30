# Remittance Route Costing

Price a cross-border payment across every rail the bank has, and pick the one
that actually serves the customer.

## The problem this solves

A bank sending money across borders has several routes it can use, and they are
not interchangeable. A SWIFT transfer through a correspondent bank works
anywhere but is slow and expensive. A SEPA transfer is cheap and fast but only
inside the euro area. A local clearing system in the destination country is
cheap and fast but only works for that country and only for local accounts.

Three things decide which route wins: what it costs, when the money arrives,
and whether it can be used at all. A route that arrives in three days is
cheaper and better for a supplier paid in ninety days, and useless for a
payroll run on Friday.

The trap in most costing engines is the exchange rate spread. It is invisible
on the fee line — the fee on a SEPA route is almost nothing — but it is the
cost that decides the route. A route with a small fee and a wide spread is not
the cheap route. This one prices the spread as a cost, in the same currency as
the fee, and compares routes on the total.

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
  THE ROUTES THAT WERE NOT CHOSEN
------------------------------------------------------------------------------
  ROUTE                                  FEE   SPREAD   RECIPIENT GETS
  SWIFT priority                      102.50    0.45%   52,323.48
  SEPA standard transfer                0.70    0.25%   52,428.60

  Rejected:
    SWIFT standard: The route delivers in 3-5 business days, which is slower than the 2-3 business days the payment needs.
    SEPA cash out: The cash out payout does not match the way the recipient is being paid.

------------------------------------------------------------------------------
  NOTES
------------------------------------------------------------------------------
  - SEPA instant transfer costs 250.10 less than SWIFT priority, once the exchange rate spread is counted.
  - SEPA instant transfer costs 58.30 less than SEPA standard transfer overall, even though its fee is 0.20 higher, because the exchange rate is better.
  - 2 route(s) were available but could not be used.
```

## What it does

**Prices the spread as a cost, not as a rate.** The bank quotes a mid-market
rate; the route takes its own spread on top of the quote's. Both are applied to
the amount, and the difference between the mid-market and the delivered amount
is converted back into the sending currency and added to the fee. The two
costs are then comparable, which is the only way to compare routes fairly.

**Buys the cheapest route that arrives in time.** A customer who gives a
deadline, not a preference for speed, should not be sold the fast rail. The
engine picks the lowest total cost among the routes that arrive on or before
the required-by date, and only picks a faster route when the deadline forces
it.

**Counts business days, not calendar days.** A route that settles on weekdays
does not move money on a Saturday. A payment sent on Friday with a next-day
service arrives on Monday, and the report says Monday.

**Prices the routes it rejects anyway.** A rejection with no price on it tells
the customer nothing. Every route is priced; then it is qualified. A route
that is too slow for the urgency still shows what it would have cost.

**Explains why a route was not used, in the customer's terms.** Not "policy
violation" but "the cash out payout does not match the way the recipient is
being paid" and "the route delivers in 3-5 business days, which is slower than
the next day the payment needs".

**Knows that a closed corridor is not a slow corridor.** A sanctioned country
has no route at all, and the report says so with the reason attached rather
than silently dropping the payment.

**Prints money in the currency's own minor unit.** The Vietnamese dong and the
Japanese yen have no minor unit. An amount in either is a whole number, and
printing `130,551,960.00 VND` invents precision that does not exist.

## The rails

| Rail | What it is |
|---|---|
| `SWIFT` | The correspondent bank network. Works anywhere, costs the most, takes the longest. |
| `SEPA` | The euro area's scheme. Cheap and fast, but only for euros inside the euro area. |
| `LOCAL_CLEARING` | The destination country's own system. Cheapest and fastest, but only for that country and usually only for local accounts. |
| `INSTANT` | Instant payment schemes. Minutes, not days. |
| `CARD` | Payout to a card. |

A route is a rail, a service tier and a payout method, plus what it costs,
how fast it is, which countries and currencies it serves, and how much it will
carry.

## The policy

`RoutingPolicy` is what the bank will and will not do, and it is a single
object rather than a set of constants scattered through the code.

| Setting | Default | What it does |
|---|---|---|
| `max_fx_spread` | 0.015 | The widest rate spread the bank will offer. A wider route is rejected. |
| `max_fee` | 500.00 | The largest fee the bank will charge on one payment. |
| `allow_late` | False | Whether a route that misses the deadline may be used. If not, it is priced and then rejected. |
| `min_payment` | 1.00 | The smallest payment the bank will send. |
| `max_payment` | 500,000.00 | The largest payment the bank will send in one go. |

## The choice

A route is usable when all of these hold:

- it settles before the required-by date (unless `allow_late`)
- it is not slower than the payment's urgency
- it carries the amount, and the amount is within its own limits
- its payout method matches how the recipient is being paid
- its spread is within the policy
- its fee is within the policy
- it serves the destination country and the receiving currency
- the corridor itself is open

A rejected route still carries its price and its reason. The alternatives table
shows what was available and what the recipient would have got, so the customer
can see the trade-off rather than just the answer.

## Install

```bash
cd projects/remittance-fx-optimizer
pip install -r requirements.txt
```

## Use it

```python
from remittance_fx_optimizer import (
    DeliverySpeed, FxQuote, Payment, RoutingPolicy, render_result, route_payment,
)
from remittance_fx_optimizer.routes import CORRIDORS, CURRENCIES, FX_QUOTES, ROUTES

payment = Payment(
    payment_id="REM-001",
    sender="Halden Precision Engineering",
    recipient="Rheinwerk Maschinen GmbH",
    destination_country="DE",
    amount=45_000.0,
    send_currency="GBP",
    receive_currency="EUR",
    send_date=date(2026, 11, 30),
    required_by=date(2026, 12, 5),
    urgency=DeliverySpeed.TWO_TO_THREE_DAYS,
)

quotes = {
    pair: FxQuote(
        pair=pair,
        rate=values["rate"],
        spread=values["spread"],
        decimal_places=CURRENCIES[pair.split("/")[1]].decimal_places,
    )
    for pair, values in FX_QUOTES.items()
}

result = route_payment(payment, ROUTES, CORRIDORS, quotes, RoutingPolicy())
print(render_result(result))
```

`result.chosen.route`, `result.chosen.fee`, `result.chosen.receive_amount`,
`result.chosen.arrival_date`, `result.alternatives` and `result.rejected` are
all available directly. `render_queue(results)` produces the whole day's book
with the fees totalled.

## Run the demo

```bash
make demo
```

Seven payments chosen to make the engine decide something different each time:
a euro payment that should go SEPA, a rupee payment that should go through
local clearing, a peso payment needed same day, a payment to a closed
corridor, one too large for the local rail, one paid out in cash, and one in a
currency with no minor unit.

```
  ID                    AMOUNT  ROUTE                                FEE  ARRIVES
  --------------------------------------------------------------------------
  REM-001            45,000.00  SEPA instant transfer               0.90  2026-11-30
  REM-002             8,500.00  India IMPS local clearing           4.50  2026-12-01
  REM-003            12,000.00  Mexico SPEI local clearing          4.00  2026-12-01
  REM-004             3,000.00  NO ROUTE                               -  -
  REM-005           120,000.00  SWIFT priority                    215.00  2026-12-01
  REM-006             9,000.00  SEPA cash out                      13.50  2026-12-01
  REM-007             4,200.00  Vietnam domestic transfer           2.80  2026-12-01

  Total fees charged          240.70
  Payments without a route     1
```

REM-004 has no route because the corridor to Russia is closed, and the report
gives the reason. REM-005 is 120,000, over the local rail's 100,000 limit, so
the cheap and fast route is passed over and SWIFT is used instead -- with the
limit stated in the report:

```
    India IMPS local clearing: The route carries at most 100,000.
```

## Tests

```bash
make test
```

72 tests. Several are regression tests for defects found by running the demo
and reading what it produced — a route spread that was never applied, so every
route delivered the identical amount; a spread cost that mixed sending and
receiving currencies; a corridor with no cash-out route, so a French cash
payment could not be made at all; a currency with no minor unit printed with two
decimal places; and a demo payment that claimed to be too large for the local
rail but was not.

## Layout

```
src/remittance_fx_optimizer/
  model.py    the dataclasses, enums, currencies and policy
  routes.py   the shipped catalogue: corridors, routes and rate cards
  routing.py  business days, pricing, qualification and the choice
  report.py   the reports
scripts/
  run_demo.py   seven payments across seven corridors
tests/
  test_fx_model.py
  test_fx_routing.py
  test_fx_report.py
```

## Extending it

Every route, corridor, rate and policy limit is data. To add a corridor, add a
`Corridor` to `CORRIDORS` in `routes.py` and list the route names it can
reach; the catalogue tests check that every name a corridor lists actually
exists, and that a local route only ever serves the country it names.

This is a demonstration project. The rates, fees and spreads are placeholders,
and a real deployment would need live rate feeds, a sanctions screening
service, correspondent bank availability by cut-off time, and a reconciliation
process against the settled amount rather than the quoted one.
