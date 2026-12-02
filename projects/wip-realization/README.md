# wip-realization

**Work out what to invoice from a month of timesheets, and what the project is really making.**

A project that has been signed has two sides to it: the agreement, which says what was
promised, and the timesheets, which say what happened. At the end of the month somebody has
to turn the second into the first — work out the invoice, work out what is still sitting on
the books, and work out whether the project is making what it was sold to make.

Doing that by hand is where the money goes missing.

---

## The problem

The obvious implementation converts every logged hour into an invoice line and divides the
contract value by the estimate. It is short, it is readable, and it is wrong in six ways
that each cost money on their own:

**One. Not every hour worked is billable.** Overhead, training, sales and the time between
projects are all worked and none of them are chargeable. Rework is worse: work that was
undone and redone because it was done wrong the first time is not something the client's
money bought. Billing for the seller's own overhead is not an invoice, it is a complaint
waiting to happen.

**Two. A fixed-price milestone is not billed by the hour.** The client agreed a number and
they pay it when the milestone is earned. The hours are the seller's problem. Billing hours
on fixed-price work means the client pays for the seller's inefficiency, which is not a
thing anyone agrees to.

**Three. The overrun on a fixed-price project is the seller's cost.** The hours that pushed
the project past its estimate are not the client's fault, and billing them is billing for a
mistake. Work that was genuinely out of scope is billable, but only through a change order.

**Four. An estimate error is not billable either.** A task that ran twenty hours over a
forty-hour estimate was mis-estimated. Billing those hours is billing the client for the
seller's mistake, and the margin never shows it.

**Five. Work in progress is an asset the client does not owe for.** It is money the client
will owe *once it is invoiced*, and until then it costs money to carry. Carrying more than
the business can afford is doing the work for free.

**Six. The margin that matters is the forecast, not the booked one.** The margin the project
was *sold* on is a number from a fortnight ago. The margin it will *make* is the forecast,
and the forecast is the one that says whether the project needs a change order, a
renegotiation, or a decision to stop.

---

## What it does

Takes the signed agreement, a month of timesheets, the rate card and the seller's policy,
and produces three things:

- the **invoice**, ready to send;
- the **position** on one project — what has been earned, what is carried, what the margin
  really is, and why;
- the **summary** across every project, with the ones that need a decision flagged.

Money is `Decimal`, always built from a string, never from a float. Hours are `Decimal`
too, because half an hour is half an hour. Money is rounded to the cent, away from zero,
the way a person doing the sum by hand would.

---

## Install and run

```bash
cd projects/wip-realization
python3 -m pytest          # the tests
python3 scripts/run_demo.py   # the demo
```

There are no dependencies beyond the standard library and pytest.

---

## The demo

Five projects, each a different trap. Run it and read the output.

### Northgate analytics — the plain case

A time-and-materials project worked roughly as estimated. Nothing here is a trap, and that
is the point of including it: the other four are only interesting if the plain one is
handled correctly.

```
PROJECT: Northgate analytics (Northgate Foods)
============================================================

  contract value     $30,000.00
  billing model      time-and-materials
  invoice            $25,920.00
  work in progress   $0.00

MARGIN
  planned            25.2%
  realized so far    20.2%
  forecast to finish 20.0%
  floor              15.0%

WORK
  estimated          200 hours
  worked             196 hours
  remaining          4 hours

TASKS
    Data pipeline              120 est      132 worked     120 billable
    Dashboard                  80 est       76 worked      76 billable

WHY
  - 12.00 hours on Data pipeline were overhead, which is the business's own time and is not billed
  - the project is making 20.2% so far against the 25.2% it was sold on, so 5.0 points of margin have already gone
```

Note the overhead hours. Ana Ruiz logged twelve hours on the pipeline that were overhead, and
they are not on the invoice — but they also do not count against the estimate, because the
estimate was for the work and not for the administration around it. The project is 196 hours
along a 200-hour estimate, not 208.

### Halcyon portal — the fixed-price trap

A fixed-price project with a milestone that is not finished. The hours against it are real
work and the client cannot be invoiced for them — they pay the price when the milestone is
earned, not by the hour. A tool that bills hours on fixed-price work is how a client finds
out that the seller's inefficiency was their money.

```
INVOICE: Halcyon portal
client: Halcyon Foods
============================================================

description                      hours      rate           amount
----------------------------------------------------------------------------
Design (milestone complete)      0          -              $9,000.00
----------------------------------------------------------------------------
total                                                      $9,000.00
```

One line, no hours. The Design milestone is earned and the Build and Launch milestones are
not, so the invoice is a quarter of the price and nothing else. The realised margin is
−141.4% because the Build work has been done and paid for by the seller and not yet earned
back — which is exactly the state the project is in.

### Ridgeway ERP — the estimate-error trap

A time-and-materials project where one task ran twenty-two hours over its estimate of forty.
The naive tool bills all sixty-two hours. The right tool bills forty-eight and treats
fourteen of them as the seller's own mistake. This is the trap that destroys margin without
a trace: the estimate error is laundered through the invoice and nobody notices.

```
INVOICE: Ridgeway ERP
client: Ridgeway Dental Group
============================================================

description                      hours      rate           amount
----------------------------------------------------------------------------
Data migration                   48         $140.00        $6,720.00
Integration                      140        $140.00        $19,600.00
----------------------------------------------------------------------------
total                                                      $26,320.00

  $840.00 of work-in-progress is not on this invoice
  the client does not owe for it until it is invoiced, and it costs money to carry

  $1,960.00 of the work was past the estimate
  that is the seller's own cost and is not billable to the client
```

Sixty-two hours were worked against a forty-hour estimate. Eight of the overrun is within
what the policy allows — an overrun is a normal thing on a project — and the fourteen hours
beyond that were the seller's mis-estimate. Those fourteen hours are $1,960 of the seller's
own cost, not money on an invoice.

The $840 of work-in-progress is something else: six hours of work the client asked for that
the agreement did not cover. It is real work and it is billable, but only through a change
order, so it is carried rather than invoiced.

### Cobalt rebuild — the unbilled-work trap

A time-and-materials project with a lot of work done and none of it invoiced. The work is
an asset — the client owes it once it is invoiced — but the client does not owe it today,
and it costs money to carry.

```
PROJECT: Cobalt rebuild (Cobalt Health)
============================================================

  contract value     $70,000.00
  billing model      time-and-materials
  invoice            $14,412.00
  work in progress   $9,608.00

MARGIN
  planned            24.8%
  realized so far    25.1%
  forecast to finish 20.1%
  floor              15.0%

WORK
  estimated          250 hours
  worked             190 hours
  remaining          60 hours

TASKS
    Migration                  150 est      96 worked      96 billable
    Reporting                  100 est      94 worked      94 billable

WHY
  - $9,608.00 of work-in-progress is not on an invoice, and the client does not owe for it until it is
  - the unbilled work is 40.0% of the value of the work done, past the 10.0% the business will carry, so the work is being done for free
```

Note the second warning. The share is measured against **the value of the work done**, not
against the contract value. On a time-and-materials project the contract value is a ceiling
on the engagement, not the value of a piece of work, and measuring against it makes the
share look smaller every time the project is bigger than the estimate — which is exactly
backwards, because the bigger the project the more money is being carried.

### Meridian pilot — the overspend trap

A fixed-price project that has gone badly. The work is over the estimate, the realised
margin is under the floor, and the forecast says the project is going to lose money. The
naive tool reports the booked margin — the contract value minus the estimate — which looks
fine. The right tool reports the forecast, which says this project needs a change order, a
renegotiation, or a decision to stop.

```
PROJECT: Meridian pilot (Meridian Freight)
============================================================

  contract value     $44,000.00
  billing model      fixed-price
  invoice            $26,400.00
  work in progress   $0.00
  over estimate      $9,520.00

MARGIN
  planned            22.7%
  realized so far    -46.5%
  forecast to finish 4.9%
  floor              15.0%

WORK
  estimated          320 hours
  worked             364 hours
  remaining          24 hours

TASKS
  ! Pilot build                200 est      268 worked     268 billable
    Rollout                    120 est      96 worked      96 billable

WHY
  - the milestone(s) Rollout are not complete, so they are not billable yet and the hours against them are the seller's cost
  - the project is $9,520.00 over its estimate, which on a fixed-price project is the seller's cost and is not billed
  - the task Pilot build ran 68.00 hours over its estimate of 200.00, which is more than the 8.00 hours that count as an estimate error, so it needs a change order rather than an invoice
  - the project is making -46.5% so far against the 22.7% it was sold on, so 69.2 points of margin have already gone
  - the forecast margin is 4.9%, under the 15.0% floor, so this project needs a change order, a renegotiation, or a decision to stop
  - the work past the estimate is 36.1% of the contract value, past the 10.0% the business will carry, so the overrun is being paid for out of the seller's own margin
```

The project was sold on a 22.7% margin. The realised margin is −46.5% and the forecast is
4.9%, under the floor. The booked margin — what was signed — says everything is fine. The
forecast says this project needs a decision, and the forecast is what the summary reads.

### The summary

```
SUMMARY
============================================================

  projects           5
  to invoice         $102,052.00
  work in progress   $10,448.00
  over estimate      $11,480.00

  WARNING: 1 project(s) need a decision:
    - Meridian pilot: forecast margin 4.9% against a floor of 15.0%
```

---

## How it is put together

```
src/wip_realization/
├── model.py     the inputs and the policy: Agreement, Task, Milestone, Timesheet,
│                RateCard, WipPolicy, BillingPolicy, Billability, PricingModel
├── engine.py    the judgement: what to invoice, what is carried, what the margin is
└── report.py    what the seller sees: the invoice, the position, the summary
```

`model.py` holds the data and the rules that are true regardless of the question being
asked. `engine.py` holds the judgement — deciding what to bill is the engine's job, and the
engine holds no opinions about what a good price looks like. `report.py` renders the
decision, the evidence for it, and the warning that matters most.

The policy is separate from the agreement because it is the *business's* rules and not the
client's. The seller's policy is the seller's policy, and it has to be internally consistent
before anybody relies on it: a floor margin means something against a stated floor, and
nothing at all on its own.

### The rate card

What an hour *costs* is the salary and the tools. What an hour *bills* is what the client
pays for it. The two are separate on purpose, and putting the same number in both is the
single most expensive mistake available in this code: the project then looks like it makes
no margin, or the seller quietly sells the client their own overhead.

The `overhead_multiplier` is the **total**, not an addition. A multiplier of 1.25 means the
work costs one and a quarter times what it costs directly — the salary, the tools, and a
quarter again for sales, admin, rent and the software. Adding the multiplier to the direct
cost instead of multiplying by it would make every project look twice as expensive as it is,
and every one of them look like it is losing money.

### The policy

| setting | what it means |
|---|---|
| `floor_margin` | the lowest margin the business accepts on a project |
| `target_margin` | the margin the business wants |
| `max_unbilled_share` | the most unbilled work-in-progress the business will carry on one project |
| `weekly_hours_expected` | the hours a person is expected to work in a week |
| `period_weeks` | how many weeks the billing period covers |
| `estimate_error_hours` | the overrun past which the work was mis-estimated rather than late |
| `bill_out_of_scope` | whether out-of-scope work may be billed without a change order |

The timesheet check compares against the **whole period**, not against a week. A month of
timesheets at forty hours a week is a hundred and seventy hours and nothing is wrong with
it; a hundred and seventy hours against a weekly expectation would flag every person on
every project, and a rule that fires on everything tells the seller nothing.

---

## The tests

```bash
python3 -m pytest
```

Seventy-seven tests. Each one breaks exactly one rule, and the fixtures are built so that
the other rules have nothing to fire on — a test that fails for two reasons is a test that
stops guarding the thing it was written for the moment that thing is fixed.

Two files: `tests/test_wip_engine.py` for the judgement and `tests/test_wip_report.py` for
what the seller sees.

### The regression checker

```bash
python3 check_wip_regressions.py
```

This is the part that keeps the suite honest. Every defect found while building this
project is listed in `check_wip_regressions.py` with the exact text that puts it back. The
script copies the project to a temporary directory, applies each defect in turn, and
requires the suite to **fail**. A defect the suite still passes is not guarded by anything,
and the guard has to be written before the project is finished.

```
26 of 26 defects are guarded by a test
every defect found while building this is guarded by a test
```

Twenty-six of them were real bugs found by running the demo and reading the output
critically. A few of the more expensive ones:

- the **planned margin** was measured against the contract value on a time-and-materials
  project, while the **realised margin** was measured against the value delivered. Two
  different quantities, compared as though they were the same one, so every partly-worked
  project looked like it was losing money;
- the **overhead multiplier** was added to the direct cost instead of multiplied onto it,
  which made every project in the book look twice as expensive as it is;
- the **estimate error** was reported as work-in-progress, so money the client was never
  going to pay for was shown as an asset;
- the **blended rate** was rounded to the cent *before* it was multiplied by the hours,
  which quietly charged the client ten cents less than the work was worth;
- the **carried share** was measured against the contract value rather than the value of
  the work done, so the bigger the project the smaller the warning got.

### The README checker

```bash
python3 check_wip_readme.py
```

Every block of report output in this README has to be something the demo actually prints,
character for character. A README that shows made-up output is worse than one that shows
nothing: it tells the reader the tool produces numbers it does not produce.

---

## Using it on your own work

```python
from wip_realization import (
    Agreement, Billability, Milestone, PricingModel, RateCard, Task,
    Timesheet, WipPolicy, BillingPolicy, realize,
)

card = RateCard(
    cost_by_role={"developer": Decimal("85"), "designer": Decimal("70")},
    rate_by_role={"developer": Decimal("140"), "designer": Decimal("120")},
    default_cost=Decimal("85"),
    default_rate=Decimal("140"),
    overhead_multiplier=Decimal("1.25"),
)

policy = WipPolicy(floor_margin=Decimal("0.15"), target_margin=Decimal("0.35"))

agreement = Agreement(
    project="Northgate analytics",
    client="Northgate Foods",
    contract_value=Decimal("30000"),
    pricing_model=PricingModel.TIME_AND_MATERIALS,
    tasks=(
        Task(name="Data pipeline", estimated_hours=Decimal("120"), planned_role="developer"),
        Task(name="Dashboard", estimated_hours=Decimal("80"), planned_role="designer"),
    ),
)

sheets = [
    Timesheet("Ana Ruiz", "developer", "Data pipeline", Decimal("120"), "2026-11-06"),
    Timesheet("Ben Cole", "designer", "Dashboard", Decimal("76"), "2026-11-20"),
]

position = realize(agreement, sheets, card, policy)
print(position.invoice_total)
print(position.reasons)
```

The `planned_role` on a task is who the agreement expects to do the work. The plan was sold
on an estimate of who would do it, and the planned margin is measured against it. A task
with no planned role is costed and billed at the card's average, which is the honest answer
when nobody has said who is doing it.

---

## What it does not do

- It does not send the invoice. It writes one.
- It does not track time. It reads a month of timesheets somebody else kept.
- It does not know who your clients are, what they can pay, or what you promised them
  beyond what is written in the agreement. The agreement is the whole truth here.
- It does not decide whether to renegotiate. It tells you the forecast is under the floor,
  and that the decision is yours.
