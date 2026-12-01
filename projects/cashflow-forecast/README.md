# Cash Flow Forecaster

A rolling thirteen-week cash forecast that a treasurer can act on.

## The problem this solves

Most cash forecasts are a spreadsheet. Somebody types the numbers in,
the numbers come out, and nobody checks whether the numbers were
right. Three months later the spreadsheet says the business has cash
and the business does not.

The three things that go wrong, and that this project is built around:

**Timing is a guess, not a fact.** An invoice due on the 30th may be
paid on the 30th, or a fortnight later, or not at all. A forecast that
treats every invoice as certain is a forecast that is wrong in the way
that matters. So every movement carries a confidence, and the engine
projects the same week three ways.

**A forecast that never disagrees with reality is not a forecast.** The
actual movements for a week that has already happened are known.
Comparing them with what was expected is the only way to find out
whether the forecast can be trusted, and it is the only way to find out
that a customer has stopped paying.

**The downside has to be a downside.** A pessimistic case that moves
the payments earlier is worse this week and better by the end, so the
business looks fine at the end of the horizon and the risk was never
visible. The scenario here is worse at every point, and the tests
check that.

```
==============================================================================
  CASH FLOW FORECAST
  30 Nov 2026 to 28 Feb 2027
==============================================================================

  POSITION
    Cash at bank                185,400.00
    Overdraft facility         250,000.00
    Total liquidity             435,400.00

  HEADLINE
    Opening cash                185,400.00
    Closing cash                -39,900.00
    Lowest point                -39,900.00
    Lowest in week of          08 Feb 2027
    Money in                    292,400.00
    Money out                   517,700.00

  SHORTFALL
    Cash goes negative in 7 week(s), the first in the week of 14 Dec 2026.
    Cash falls below the 120,000.00 floor in 13 week(s), the first in the week of 30 Nov 2026.

  THE 13 WEEKS
  ----------------------------------------------------------------------------
  WEEK                OPENING           IN          OUT      CLOSING
  30 Nov           185,400.00    64,000.00   142,000.00  107,400.00 !
  07 Dec           107,400.00         0.00    96,500.00   10,900.00 !
  14 Dec            10,900.00    38,500.00    58,900.00   -9,500.00 !
  21 Dec            -9,500.00    91,200.00         0.00   81,700.00 !
  28 Dec            81,700.00    22,700.00         0.00  104,400.00 !
  04 Jan           104,400.00         0.00    78,600.00   25,800.00 !
  11 Jan            25,800.00    45,000.00    96,500.00  -25,700.00 !
  18 Jan           -25,700.00    31,000.00         0.00    5,300.00 !
  25 Jan             5,300.00         0.00    26,800.00  -21,500.00 !
  01 Feb           -21,500.00         0.00         0.00  -21,500.00 !
  08 Feb           -21,500.00         0.00    18,400.00  -39,900.00 !
  15 Feb           -39,900.00         0.00         0.00  -39,900.00 !
  22 Feb           -39,900.00         0.00         0.00  -39,900.00 !
```

## What it does

**Rolls the position forward week by week.** Each week's closing
balance is the next week's opening balance, so the position compounds
through the horizon instead of restarting. Money that lands after the
thirteenth week is still counted, in a final row marked `after` — a
payment that falls outside the window does not stop existing.

**Projects three scenarios.** The base case is the plan. The
pessimistic case takes a haircut off the receipts, adds a surcharge to
the payments and delays everything. The optimistic case does the
reverse. The pessimistic case is worse at every point in the horizon,
which is the whole point of a downside.

**Separates what was expected from what was not.** A windfall is not a
forecast that came true. When a customer underpays an invoice and a
settlement on an old dispute lands in the same week, the net can look
better than planned while the invoice is still short. The report shows
the two apart.

**Matches what actually happened.** An expected movement is matched to
the actual one it belongs to, on direction, amount and date. The amount
may differ by up to 15% and a 10-day window, because a payroll of
101,400 against a planned 94,200 is the same payroll with more people
on it. Matching only on exact amounts reported that payroll as both
never having arrived and as unexpected money.

**Names the receipts to chase.** A payment inside the grace period is
normal. A payment outside it is a customer to chase, and the report
lists them by how late they are.

**Says where the cash is going.** Payroll, inventory, tax, debt, capex
— the weekly total says how much moves, the bucket report says why,
which is the part a treasurer can do something about.

## The certainty of a movement

| Certainty | Delay | What it means |
|---|---|---|
| `CERTAIN` | 0 days | Contracted, or a date that cannot move. |
| `PROBABLE` | 7 days | An invoice a customer usually pays on time. |
| `SPECULATIVE` | 21 days | A forecast of new business that has not started. |

Movements below the policy's `minimum_certainty` are left out of the
base case entirely. They still appear in the optimistic case, which is
what makes that case meaningful.

## The policy

`ForecastPolicy` is what the treasurer decides, and it is one object
rather than a set of constants scattered through the code.

| Setting | Default | What it does |
|---|---|---|
| `minimum_cash` | 0.00 | The floor the position is held to. Weeks below it are flagged. |
| `horizon_weeks` | 13 | How far ahead the forecast runs. |
| `refresh_interval_days` | 7 | How often the forecast is rebuilt. |
| `grace_period_days` | 3 | How late a payment can be and still count as on time. |
| `minimum_certainty` | PROBABLE | Flows less reliable than this are not counted in the base case. |

## Install

```bash
cd projects/cashflow-forecast
pip install -r requirements.txt
```

## Use it

```python
from datetime import date

from cashflow_forecast import (
    Bucket, Certainty, ExpectedFlow, FlowDirection, ForecastPolicy,
    OpeningPosition, Scenario, build_forecast, render_forecast,
)

opening = OpeningPosition(
    cash_at_bank=185_400.0,
    overdraft_limit=250_000.0,
    as_of=date(2026, 11, 30),
)

flows = [
    ExpectedFlow(
        flow_id="INV-4401",
        direction=FlowDirection.INFLOW,
        amount=64_000.0,
        due_date=date(2026, 12, 4),
        bucket=Bucket.RECEIVABLES,
        certainty=Certainty.CERTAIN,
        description="Northwind retail contract, December delivery",
    ),
    ExpectedFlow(
        flow_id="PAY-7002",
        direction=FlowDirection.OUTFLOW,
        amount=96_500.0,
        due_date=date(2026, 12, 11),
        bucket=Bucket.PAYROLL,
        certainty=Certainty.CERTAIN,
        description="December payroll and pension",
    ),
]

policy = ForecastPolicy(minimum_cash=120_000.0, horizon_weeks=13)

result = build_forecast(opening, flows, policy, Scenario.BASE)
print(render_forecast(result))
```

`result.closing_balance`, `result.lowest_balance`, `result.lowest_week`,
`result.shortfall_weeks` and `result.has_shortfall` are all available
directly. `build_forecast` takes the same arguments for
`Scenario.PESSIMISTIC` and `Scenario.OPTIMISTIC`, and
`render_scenarios` puts the three side by side.

## Run the demo

```bash
make demo
```

A mid-sized trading business that looks healthy on the balance sheet
and is running out of cash. Its receivables are slipping, its payroll
runs on the 15th, its VAT is due on the 7th, and it has agreed a lease
payment larger than it planned for.

```
==============================================================================
  SCENARIOS
==============================================================================

  PESSIMISTIC
    Closing cash                -71,410.00
    Lowest point               -139,590.00
    Weeks below floor                    13
    First shortfall             30 Nov 2026

  BASE
    Closing cash                -39,900.00
    Lowest point                -39,900.00
    Weeks below floor                    13
    First shortfall             30 Nov 2026

  OPTIMISTIC
    Closing cash                 58,355.00
    Lowest point                 58,355.00
    Weeks below floor                     7
    First shortfall             11 Jan 2027

  CLOSING CASH BY WEEK
  ----------------------------------------------------------------------------
  WEEK                 PESS         BASE         OPTI
  30 Nov         29,200.00!  107,400.00!  158,125.00
  07 Dec         29,200.00!   10,900.00!  162,210.00
  14 Dec        -84,140.00!   -9,500.00!  130,090.00
  21 Dec        -84,140.00!   81,700.00!  130,090.00
  28 Dec        -84,140.00!  104,400.00!  235,090.00
  04 Jan        -94,810.00!   25,800.00!  192,970.00
  11 Jan        -33,440.00!  -25,700.00!   75,835.00!
  18 Jan       -139,590.00!    5,300.00!   75,835.00!
  25 Jan       -139,590.00!  -21,500.00!   58,355.00!
  01 Feb       -128,570.00!  -21,500.00!   58,355.00!
  08 Feb       -120,910.00!  -39,900.00!   58,355.00!
  15 Feb       -120,910.00!  -39,900.00!   58,355.00!
  22 Feb       -120,910.00!  -39,900.00!   58,355.00!
```

The base case's worst point is the last week of the horizon. The
pessimistic case's worst point is 18 January, thirteen weeks earlier,
which is the week a treasurer would have to act in.

## And the variance report

The demo also scores last month's forecast against what actually
happened.

```
==============================================================================
  FORECAST VARIANCE
==============================================================================

  EXPECTED AGAINST ACTUAL
  ----------------------------------------------------------------------------
  BUCKET              EXPECTED        ACTUAL    DIFFERENCE
  inventory         -94,200.00    -94,200.00         0.00
  other             -57,600.00    -57,600.00         0.00
  payroll           -94,200.00   -101,400.00    -7,200.00 !
                ####################
  receivables        70,750.00     70,750.00         0.00

  The forecast was wrong in the following ways:
    - payroll came out 7,200.00 more than forecast, which is worse for cash.

  LATE PAYMENTS  (more than 3 days late)
  ----------------------------------------------------------------------------
    INV-4310         52,000.00    5 days late

  1 movement(s) landed outside the grace period. These are the receipts to chase.

  DID NOT ARRIVE
  ----------------------------------------------------------------------------
    INV-4311         29,400.00  due 16 Oct

  1 expected movement(s) did not arrive, worth 29,400.00. These are the ones to chase.

  UNEXPECTED MONEY
  ----------------------------------------------------------------------------
    ACT-9002         24,600.00  21 Oct
    ACT-9007          9,800.00  27 Oct

  2 receipt(s) arrived that were not forecast, worth 34,400.00. These are not counted in the variance above,
  because a windfall is not a forecast that was right.
```

The receivables bucket came out exactly on forecast. Underneath that
there are three separate facts: one customer paid five days late, one
invoice was part-paid and the balance has not arrived, and 34,400
arrived that nobody had forecast. Netting those into one number hides
the customer who has stopped paying.

## Tests

```bash
make test
```

99 tests. Several are regression tests for defects found by running the
demo and reading what it produced — the pessimistic scenario moving the
payments earlier, so the downside ended up with more cash than the base
case; money falling off the end of the horizon and not being counted;
a payment that differed from the plan being reported as never having
arrived; a windfall netting against a missed invoice and hiding it; and
a speculative flow being pushed back before the forecast began, so it
left the report altogether.

```bash
make regressions
```

`make regressions` copies the project to a temporary directory, breaks
each of the sixteen defects that were found while building this — one at
a time — and checks that the test suite fails every time. A defect the
suite still passes is not guarded by anything.

```
16 of 16 defects are guarded by a test
```

### The variance only compares what matched

The report promises it, in these words:

```
2 receipt(s) arrived that were not forecast, worth 34,400.00. These are not counted in the variance above,
because a windfall is not a forecast that was right.
```

It was counting them anyway.

`compute_variances` took the flows and the actuals as two separate
lists and summed every actual in a bucket, windfalls included. The
only thing stopping that was that every caller had to remember to pass
`matched_actuals` rather than `actuals` — a rule that lived in the
caller's head and in nobody's type signature, and that the demo had to
work around.

The function now takes the `MatchResult` itself, which is the only way
it can be called correctly. It also settles the other half of the
question: the expected side is not "every flow that was realised" but
"every flow that matched something", so a flow that was marked as
happened but never paired no longer reports a miss that did not happen.

### A movement is only matched inside its own bucket

This one was found while fixing the one above, and it is the more
dangerous of the two.

The match was on direction, amount and date. **The bucket was not
part of it.** So a tax payment of 10,000 and a supplier run of 10,000
on the same day matched each other, and the variance report said:

| bucket | expected | actual | what it claims |
|---|---|---|---|
| tax | −10,000.00 | 0.00 | the tax was $10,000 short |
| payables | 0.00 | −10,000.00 | payables was $10,000 ahead of forecast |

Both statements are false. The tax was paid. Nothing was expected in
payables at all. And they are false in the one place a treasurer looks
to find out whether the tax was paid.

A bucket is part of what makes a movement the movement it is, so it is
part of the match.

### The tests that were guarding nothing

Five of the sixteen defects were unguarded when the checker was first
run, and the reason was the same every time: **the fixture did not
isolate the rule it was supposed to be testing.**

The haircut on the receipts was tested by comparing the inflows of the
*first week* against the base case. But a certain receipt slips out of
the first week under the pessimistic case, so that comparison read 0
against 100,000 and passed even with the haircut deleted. The total
over the whole forecast is where the haircut shows.

The speculative flow was tested the same way, and the money it should
not have counted was three weeks away from ever appearing in the first
week.

The tail was tested with a floor of 10,000 and a tail that closed at
50,000, so the tail never breached the floor and the assertion passed
whether the tail was counted or not.

The cure was always to fix the fixture, never to weaken the assertion.

## Layout

```
src/cashflow_forecast/
  model.py    the dataclasses, the buckets, the certainty and the policy
  engine.py   the roll forward, the scenarios, the matching and the variance
  report.py   the reports
scripts/
  run_demo.py   a business with a cash problem
check_cf_regressions.py   break each defect on purpose, check the tests notice
tests/
  test_cf_model.py
  test_cf_engine.py
  test_cf_report.py
```

## Extending it

The buckets, the certainties and the policy limits are all data. To add
a bucket, add it to `Bucket` and it appears in the reports without any
other change. To change how the downside is built, change
`_timing_shift` and `_stressed_amount` in `engine.py` — and change the
tests that check the downside is worse at every point, because those
are the tests that stop a plausible-looking change from quietly
reversing the meaning of the pessimistic case.

This is a demonstration project. The receipt profiles, the certainty
delays and the cost behaviour are placeholders. A real deployment would
need the actual historical payment behaviour per customer to set the
certainty, an agreed facility rather than a static overdraft, and a
link to the banking feed that produces the actual movements without
anyone reconciling them by hand.
