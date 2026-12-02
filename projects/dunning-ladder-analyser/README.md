# dunning-ladder-analyser

Works out **which rung of the dunning ladder to climb**, and — the
question that matters more — **whether to climb at all**.

A dunning ladder is the sequence of steps a business takes to get an
overdue invoice paid: a reminder email, then a collections call, then a
formal letter, then a debt collector, then court. Each rung costs
money and each rung makes the next one more likely to work.

Most collections tools answer the first question. *Which rung should I
try next?* has an answer for every invoice. *Should I try anything?*
does not, and the answer is often no. This tool answers both, and says
why.

## The problem with climbing anyway

A ladder that only goes upwards will spend the money anyway. A court
filing that costs 413 and brings back 581 in *expectation* is still a
bad idea when the invoice is 180 and the spend limit is 180, and the
collection that does not stop is the one that ends up paying a legal
bill for a customer who was never going to pay.

The three things this tool refuses to do:

- **Credit a step with money it did not bring in.** The odds before the
  first step were already going to bring some money in. That money is
  not the dunning's doing.
- **Recommend a step that does not pay for itself.** The step where the
  ladder stops is reported so the reader knows *why*, and it is never
  the step the plan tells the collector to take.
- **Show a probability where the reader expects money.** The odds of
  paying in full and the money still at risk are different numbers, and
  a 21% chance of payment on a 14,800 invoice is 11,622 of actual
  money outstanding — not "21% still to come in".

## Install

```bash
pip install -r requirements.txt
```

Python 3.10 or newer. No runtime dependencies — the standard library
does everything.

## Run it

```bash
python3 scripts/run_demo.py
```

## What it prints

### One invoice, and why

```
==============================================================================
  ESCALATE -- INV-2841
==============================================================================

  Northgate Systems
  14,800.00 overdue for 170 day(s), 2 step(s) sent

  THE NUMBERS
  ----------------------------------------------------------------------------
  Amount owed                              14,800.00
  Odds before chasing                          3.00%
  Odds after the plan                         21.47%
  Expected to come in                       2,733.38
  What the plan costs                          88.00
  Time the plan takes                        50 min
  Net                                       2,645.38
  Still at risk                            11,622.62

  THE LADDER
  ----------------------------------------------------------------------------
  STEP                              COST       RETURNS         NET   WORTH IT
  formal letter                    22.00      1,722.72    1,700.72        yes
  debt collector                   66.00      1,010.66      944.66        yes
  court filing                    413.00     not taken   not taken         no

    The 'court filing' step is where the ladder stops.

  THE VERDICT
  ----------------------------------------------------------------------------
    Take the 'debt collector' step. The step brings back 1,010.66 and costs 66.00, so it is worth 944.66. The step after it is not worth taking: Chasing this invoice has already cost 88.00, and this step would take it over the 180.00 limit.
    After the plan, the invoice is paid in full 21.47% of the time.
    11,622.62 of it is still at risk.
```

### The whole book

```
==============================================================================
  THE BOOK OF INVOICES
==============================================================================

  THE NUMBERS
  ----------------------------------------------------------------------------
  Invoices                                        11
  Billed                                   52,830.00
  Still worth chasing                      45,050.00
  Dunning brings in                         8,808.20
  Dunning costs                               364.40
  Net                                       8,443.80
  Time                                      280 min
  Still at risk                            28,627.80
  Worth escalating                                 8
  Worth writing off                                1

  THE VERDICT
  ----------------------------------------------------------------------------
    The dunning brings in 8,808.20 and costs 364.40, so it is worth 8,443.80.
    That is 19.55% of the 45,050.00 still worth chasing.
    The money the dunning brings in is only what the dunning is responsible
    for. The invoices would have brought in some money anyway.
```

### What to work, and what to leave

```
==============================================================================
  WHAT TO WORK, AND WHAT TO LEAVE
==============================================================================

  INVOICE       CUSTOMER                  AMOUNT     RETURNS     AT RISK      ACTION
  ----------------------------------------------------------------------------
  INV-2841      Northgate Systems      14,800.00    2,733.38   11,622.62    ESCALATE
  INV-2907      Halcyon Media           9,400.00    1,996.56    2,233.44    ESCALATE
  INV-2766      Brackwell & Co          6,200.00    1,316.88    1,473.12    ESCALATE
  INV-2812      Ravelin Logistics       7,650.00    1,238.08    5,264.42    ESCALATE
  INV-2933      Ironwood Trading        3,150.00      847.48      948.02    ESCALATE
  INV-2921      Verity Labs             2,800.00      439.26    1,044.74    ESCALATE
  INV-2918      Quillon Design            410.00      121.36      288.64    ESCALATE
  INV-2944      Pellow Print              640.00      115.20      172.80    ESCALATE
  INV-2701      Sable Analytics         5,400.00        0.00    5,400.00    REFERRED
  INV-2951      Cardew Bros               180.00        0.00      180.00   WRITE OFF
  INV-2955      Ashcombe Ltd            2,200.00        0.00        0.00     SETTLED

  AND WHY THE REST ARE NOT BEING WORKED
  ----------------------------------------------------------------------------
    INV-2701: The account has been handed to a collector, so the dunning ladder has run out of rungs.
    INV-2951: The invoice is 180.00, which is below the 250.00 threshold, so chasing it costs more than it brings back.
    INV-2955: The invoice has been paid. There is nothing to chase.
```

## How the judgement is made

### The odds

The odds of an invoice being paid with nothing more done start at the
policy's base rate and come down for two reasons:

- **the customer's history.** A customer who has been late three times
  is not the same proposition as one who has never paid late, and each
  late payment takes the same slice off the odds.
- **the chasing already done.** A customer who has been chased three
  times without paying is not going to pay because of the fourth.

The odds are never below zero and never above one.

### The lift is a share of what was left

A step does not add a fixed number of points to the odds. It takes a
**share of the odds that were left**:

```
the odds after the step
    = the odds before  +  the lift  x  (1 - the odds before)
```

So a step that lifts by 30% when the odds were 55% takes them to
68.5%, not to 85%. This is what gives the ladder its diminishing
returns — the first rung is worth the most because there is the most
left for it to take, and the last rung is worth the least because
there is hardly anything left to take.

### What a step brings back

A step is credited only with the money it is responsible for:

```
the money a step brings back
    = the amount owed  x  (the odds after the step - the odds before it)
```

The difference, not the total. The odds before the step were already
going to bring some money in.

### What a step costs

Money **and** time. A step that a person does costs its price plus the
value of the collector's hour, because an hour spent on one invoice is
an hour not spent on another.

### Whether to climb at all

A step is worth taking when it brings back more than it costs, and the
plan keeps going until one does not. The step where the ladder stops is
reported — it is the most useful thing in the output — and it is never
the step the plan recommends.

Two limits stop the ladder as well, and both are policy settings: the
most the business will spend on one invoice, and the most minutes it
will spend on one invoice.

### The states

Every invoice gets an outcome. There is no third state where the tool
works out the odds and then says nothing.

| outcome | what it means |
|---|---|
| `ESCALATE` | take the next step on the ladder |
| `WRITE_OFF` | do not escalate; the money is not worth the step |
| `SETTLED` | the invoice is paid; nothing to do |
| `REFERRED` | the account has been handed to a collector |

## Using it

```python
from datetime import date

from dunning_ladder import (
    Invoice,
    LadderStep,
    Policy,
    StepKind,
    plan_for,
    plan_portfolio,
    render_plan,
)

ladder = (
    LadderStep(kind=StepKind.EMAIL, name="reminder email", cost=0.35,
               minutes=2.0, lift=0.25),
    LadderStep(kind=StepKind.CALL, name="collections call", cost=3.50,
               minutes=12.0, lift=0.20),
)

policy = Policy(
    steps=ladder,
    base_pay_off_rate=0.55,
    hourly_cost=42.0,
    max_spend_per_invoice=180.0,
    max_minutes_per_invoice=60.0,
    min_amount_to_chase=250.0,
)

invoice = Invoice(
    invoice_id="INV-2841",
    customer_id="C-104",
    customer_name="Northgate Systems",
    amount=14_800.0,
    due_on=date(2026, 6, 14),
    days_overdue=170,
    late_history=3,
    steps_sent=2,
)

plan = plan_for(invoice, policy)
print(plan.outcome)      # Outcome.ESCALATE
print(plan.next_step)    # the step to take
print(plan.reason)       # why
```

`plan_portfolio` gives a plan for every invoice, ordered by what each
one is expected to bring in, and `portfolio_summary` adds the book up.

## What the tests check

71 tests, and every one of them pins a decision rather than a shape.

- the odds fall for a late history and for chasing already done
- a lift is a share of what was left, and the odds carry forward
- a step is credited with the difference in odds, not the total
- the time a step takes is priced at the collector's hourly rate
- the ladder stops at the first step that does not pay for itself
- the step that ends the ladder is not the step the plan recommends
- a plan that worked is not a write-off
- the money at risk is a sum of money, not the odds
- a step that is not taken shows no money
- every invoice gets an outcome

## The regression check

`check_dl_regressions.py` puts each of the 16 defects found while
building this back into the source and checks that the suite fails.
A defect the suite still passes is not guarded by anything.

```bash
python3 check_dl_regressions.py
```

```
16 of 16 defects are guarded by a test
every defect found while building this is guarded by a test
```

The README check makes sure every block of output above is what the
demo actually prints, character for character:

```bash
python3 check_dl_readme.py
```

## The defects this project was built around

Every one of these was found by running the thing and reading the
output, not by reading the code.

| defect | what it did |
|---|---|
| the lift was an absolute addition | the odds hit 100% after two steps and the ladder had no diminishing returns |
| the plan's return was never assigned | every invoice reported 0.00 brought in |
| the rejected step was the recommended step | the plan told the collector to take the step it had just rejected |
| a plan that worked was called a write-off | the book showed 0 to escalate and 9 to write off |
| the odds and the money were conflated | "21% still to come in" when 11,622 was actually at risk |
| a step that was not taken showed its money | the reader could add up money that was never going to arrive |
| the time limit was never enforced | a step could take more time than the policy allowed |
| the work list only explained the write-offs | the referred and settled invoices vanished without a reason |

## Layout

```
dunning-ladder-analyser/
├── src/dunning_ladder/
│   ├── model.py     # the invoices, the ladder and the policy
│   ├── engine.py    # the judgement: which rung, and whether at all
│   └── report.py    # what the reader sees
├── scripts/run_demo.py
├── tests/
│   ├── test_dl_engine.py
│   └── test_dl_report.py
├── check_dl_regressions.py
├── check_dl_readme.py
└── Makefile
```

## Licence

MIT.
