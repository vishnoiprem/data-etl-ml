# commission-plan

**Work out what a commission plan really pays, what the seller owes back, and what
the plan rewards.**

A commission plan is a contract with a seller: it says what they will be paid if they
do a number of things. The plan is quoted as a percentage — "8% of the deal" — and the
percentage is the easiest number in the arrangement to agree on and the least useful
one to live with, because it hides everything that decides whether the arrangement is
worth having.

Doing that by hand is where the money goes missing.

---

## The problem

The obvious implementation adds up the deals and multiplies by the rate. It is short,
it is readable, and it is wrong in six ways that each cost money on their own:

**One. The rate is not the whole plan.** A plan with a draw has three numbers in it,
not one. The draw is money already in the seller's account that the business expects
back, and it is not income until it is earned.

**Two. A draw is a loan, and a loan is repaid before it is paid.** The draw comes off
the top of what the seller earns and only then is there anything left. A payout of
$2,000 against a $3,000 outstanding draw is not a payout of $2,000 — it is $2,000 of
which $2,000 was already yours.

**Three. The clawback is paid out of the next period, so it is a liability of this
one.** A deal that unwinds does not unmake the commission the seller already banked;
it makes the *next* payout smaller. Reporting the payout and the clawback separately,
both positive, is how a business ends up owing more than it expected to.

**Four. Quota is measured on one number and the rate is applied to another.** A plan
can measure quota on total contract value and pay commission on first-year revenue.
The seller can meet the quota and still be paid on a third of what they sold.

**Five. A deal that unwound takes its commission with it, but it does not take the
rest of the quarter's quota.** The quota was never met by a deal that did not happen.

**Six. What the plan rewards is not what it pays.** A plan that pays the same rate on
the first dollar and the last rewards a seller who lands one enormous deal over a
seller who lands five. Reading the plan mechanically says what is owed; reading what
it *rewards* says whether it is the plan you meant to write.

---

## What it does

Takes the plan, a period's deals, and the cost of the seller's time, and produces
three things:

- the **position** on one seller — what they are owed, what they owe back, and why;
- the **plan** for the period — the totals, the outstanding draw, the clawback;
- the **summary** across every plan, with the things that need a decision flagged.

Money is `Decimal`, always built from a string, never from a float. Money is rounded
to the cent, away from zero, the way a person doing the sum by hand would.

---

## Install and run

```bash
cd projects/commission-plan
python3 -m pytest          # the tests
python3 scripts/run_demo.py   # the demo
```

There are no dependencies beyond the standard library and pytest.

---

## The demo

Five plans, each a different trap. Run it and read the output.

### Northgate Foods — the plain case

A flat plan, no draw, no clawback, a quota comfortably met. Nothing here is a trap,
and that is the point of including it: the other four are only interesting if the plain
one is handled correctly.

```
PLAN: Northgate flat plan
============================================================

  type              flat
  quota             $100,000.00
  base rate         6.0%

SELLERS
    Ben Cole          $29,100.00   at 4.8x quota

TOTALS
  payout            $29,100.00
  seller time cost  $28,600.00

WHY
  - the plan pays $29,100.00 against $28,600.00 of seller time, and there is nothing outstanding
```

The seller is at 4.8x quota and paid 6% of everything. The plan pays $29,100 against
$28,600 of the seller's time, so it covers the cost of the selling and a little
besides.

### Halcyon Foods — the draw trap

A salary draw of $20,000, of which $5,000 has already been repaid. The seller has
booked $130,000 against a $150,000 quota, which is $10,400 of commission — and the
draw takes all of it.

```
SELLER: Ana Ruiz
============================================================

  booked value      $130,000.00
  rate applied to   $130,000.00
  attainment        0.9x quota
  quota met         no

COMMISSION
  gross             $10,400.00
  draw repaid      $10,400.00
  payout            $0.00
  effective rate    0.0%
  draw outstanding  $4,600.00

THE SELLER'S TIME
  cost over period  $36,400.00
  behaviour moved   0.0%

WHY
  - the seller is at 0.9x quota, short of the $150,000.00 quota, so the under-quota rate applies
  - $10,400.00 of the draw is repaid out of this payout, before the seller is paid anything
  - $4,600.00 of the draw is still owed back and will come out of a later period
  - the seller earned $10,400.00 but is paid nothing, because the draw and the clawback took all of it
  - the payout of $0.00 is less than the $36,400.00 the seller's time cost the business, and the difference is carried by the salary-draw, not by the commission rate
  - the plan moves the seller's behaviour by 0.0%, which is not much: it pays the same for the same work whatever the seller does
```

Three things at once. The seller is paid nothing despite earning $10,400, and $4,600
of the draw is still owed back — a liability of a later period, not of this one. And
the reason says the difference is carried by the *draw*, not by the rate: a decision
about the size of the draw is a different conversation from a decision about the
plan's percentage.

Note the third one, which is the most expensive mistake available here. A
`DRAW`-kind guarantee is a **floor**, not a loan: the business tops the payout up to
it and eats the difference. A `SALARY_DRAW` is a loan: it comes off the top and comes
back next period. The naive implementation treats them as the same thing, and a
guarantee that is *subtracted* from the payout leaves the seller paying the business.

### Ridgeway Dental — the tier trap

A tiered plan with a 1x band at 8% and a 2x band at 12%. The seller booked $150,000
against a $100,000 quota — 1.5x — and has **not** reached the 2x band.

```
BANDS
    from 0.0x quota   4.0% of $100,000.00 = $4,000.00
    from 1.0x quota   8.0% of $50,000.00 = $4,000.00
```

The first $100,000 is paid at the base rate and the next $50,000 at the 1x rate. The
2x band is not paid, because the seller did not reach it. A tool that pays the *top*
rate on the whole value once the top threshold is reached hands the seller a bonus
for every dollar they sold below the tier.

### Meridian Freight — the quota trap

The quota is measured on total contract value and the rate is applied to first-year
revenue. The seller booked $250,000 against a $200,000 quota, so the quota is met and
the on-target rate applies — to $120,000 of first-year revenue.

```
WHY
  - the seller is at 1.2x quota, so the quota is met
  - the quota is measured on $250,000.00 of bookings but the rate is applied to $120,000.00, so the seller can meet the quota and still be paid on much less than they sold
  - the payout of $10,800.00 is less than the $24,960.00 the seller's time cost the business over the period, so the business is paying $14,160.00 for the selling
```

The second line is the whole point of the scenario. A seller who has hit the quota
expects the quota rate on what they sold, and gets it on less than half of it. The
tool says so in words, because the numbers on their own look right.

### Cobalt Health — the clawback trap

An accelerator plan with a $6,000 clawback and a $90,000 deal that did not hold up.

```
SELLER: Eve Grant
============================================================

  booked value      $330,000.00
  rate applied to   $240,000.00
  did not hold up   $90,000.00
  attainment        3.3x quota
  quota met         yes

COMMISSION
  gross             $36,000.00
  clawback         $6,000.00
  payout            $30,000.00
  effective rate    12.5%

BANDS
    from 2.0x quota   15.0% of $240,000.00 = $36,000.00

THE SELLER'S TIME
  cost over period  $39,000.00
  behaviour moved   80.0%

WHY
  - the seller is at 3.3x quota, so the quota is met
  - $90,000.00 of bookings did not hold up, so no commission is paid on them and the quota is measured on what was booked
  - $6,000.00 is clawed back out of this payout because a booked deal unwound
  - the payout of $30,000.00 is less than the $39,000.00 the seller's time cost the business over the period, so the business is paying $9,000.00 for the selling
```

Three numbers that are easy to confuse. The seller *booked* $330,000 and that is what
the quota is measured on. $240,000 of it closed and that is what the rate is applied
to. $90,000 unwound and the seller is paid nothing on it. The clawback comes off the
top and the payout is $30,000.

### The summary

```
SUMMARY
============================================================

  plans             5
  to pay            $77,900.00
  draw outstanding  $4,600.00
  clawed back       $6,000.00
  seller time cost  $161,200.00

  WARNING: 5 thing(s) need a decision:
    - Ana Ruiz on Halcyon draw plan: $4,600.00 of draw outstanding
    - Ana Ruiz on Halcyon draw plan: the salary-draw is carrying $36,400.00 of the seller's time
    - Cara Diaz on Ridgeway tiered plan: pays $8,000.00 against $32,240.00 of seller time
    - Dan Fox on Meridian quota plan: pays $10,800.00 against $24,960.00 of seller time
    - Eve Grant on Cobalt clawback plan: pays $30,000.00 against $39,000.00 of seller time
```

---

## How it is put together

```
src/commission_plan/
├── model.py     the inputs and the policy: CommissionPlan, RateBand, Guarantee,
│                Clawback, Deal, RateCard, SellerCost, and the enums
├── engine.py    the judgement: what is paid, what is owed back, what the plan rewards
└── report.py    what the business sees: the seller, the plan, the summary
```

`model.py` holds the data and the rules that are true regardless of the question being
asked. `engine.py` holds the judgement — deciding what a plan pays is the engine's
job, and the engine holds no opinions about what a good plan looks like. `report.py`
renders the decision, the evidence for it, and the warning that matters most.

The guarantee and the clawback are separate from the plan because they are *events*,
not terms: a plan says what happens when a deal unwinds, and the deal that unwound
happened in a particular period.

### The four plan types

| type | how it pays |
|---|---|
| `flat` | one rate on everything |
| `on-target` | the base rate under quota, the on-target rate over it |
| `tiered` | a *marginal* rate: each band pays for the value above its threshold |
| `accelerator` | one rate on everything, set by the band the attainment reaches |

The difference between `tiered` and `accelerator` is the whole point of having both.
A tiered plan pays each slice at its own rate, so a seller just over a threshold
earns the higher rate on the money above it and nothing on the money below. An
accelerator pays the higher rate on *everything*, which is what makes a seller push
past the line rather than creep towards it.

### The thresholds are multiples of the quota, on the seller's money

A band at 1x quota means "one quota's worth of the value the rate is applied to". The
quota is measured on bookings and the rate may be applied to a different measure, so
the threshold is scaled by the attainment: a seller at 3x quota who is paid on
first-year revenue has three quotas' worth of that revenue, and the 2x band starts
at two thirds of it.

The naive implementation scales the threshold by the value sold, which makes every
band's boundary wrong in the case that matters — the one where the seller has hit a
quota on bookings and is paid on something else.

### The policy

| setting | what it means |
|---|---|
| `quota` | the number of bookings the period expects |
| `base_rate` | the rate on the first dollar |
| `on_target_rate` | the rate once the quota is met |
| `accelerator_bands` | the thresholds and their rates, in ascending order |
| `guarantee` | the floor under the payout, and what sort of floor it is |
| `clawback` | what is owed back, and how much of it can be taken at once |
| `period_end` | the last day of the period |

---

## The tests

```bash
python3 -m pytest
```

Ninety tests. Each one breaks exactly one rule, and the fixtures are built so that
the other rules have nothing to fire on — a test that fails for two reasons is a test
that stops guarding the thing it was written for the moment that thing is fixed.

Two files: `tests/test_cp_engine.py` for the judgement and `tests/test_cp_report.py`
for what the business sees.

### The regression checker

```bash
python3 check_cp_regressions.py
```

This is the part that keeps the suite honest. Every defect found while building this
project is listed in `check_cp_regressions.py` with the exact text that puts it back.
The script copies the project to a temporary directory, applies each defect in turn,
and requires the suite to **fail**. A defect the suite still passes is not guarded by
anything, and the guard has to be written before the project is finished.

```
28 of 28 defects are guarded by a test
every defect found while building this is guarded by a test
```

Twenty-eight of them were real bugs found by running the demo and reading the output
critically. A few of the more expensive ones:

- the **guarantee was subtracted from the payout** rather than topping it up, so a
  seller earning $3,000 against a $10,000 guarantee was paid **negative $4,000** — the
  seller was paying the business;
- the **tier thresholds were scaled by the value sold** instead of the attainment, so
  a 2x band was reached at 1.33x quota and a seller was paid the top rate on money
  they had not earned it on;
- a **band that was not reached was paid anyway**, because the loop that skipped it
  had a `break` that a later refactor made redundant;
- the **part of the draw already repaid came out again**, so the seller repaid the
  same money twice;
- the **unwound deal was excluded from the quota**, so a seller whose deal collapsed
  was credited with not having hit it;
- the **gap between the two measures was invisible** — the seller met the quota and
  was paid on half of what they sold, and the report said nothing about it.

Four of the twenty-eight passed silently on the first run of the checker. The cure was
always to find out **why**, never to weaken the assertion:

- the *part of the draw already repaid* revert was not caught because the fixture's
  commission was below the outstanding draw, where the bug and the correct answer
  agree. The fixture was rebuilt so the seller earns more than the outstanding draw
  and less than the total draw;
- the *reason does not show the money as money* revert was not caught because the
  figure also appeared in the summary of the commission above it, so the test passed
  for the wrong reason. The test now asserts on the reason lines specifically;
- the *tier that was not reached* revert was not caught because the check it broke was
  genuinely redundant: the scaling already gave an unreached band a slice of no
  width. The redundant code was removed and the revert rewritten to break the
  invariant that actually holds the rule up.

### The README checker

```bash
python3 check_cp_readme.py
```

Every block of report output in this README has to be something the demo actually
prints, character for character. A README that shows made-up output is worse than one
that shows nothing: it tells the reader the tool produces numbers it does not
produce.

---

## Using it on your own work

```python
from decimal import Decimal
from commission_plan import (
    Clawback, ClawbackType, CommissionPlan, Deal, DealStage, Guarantee,
    GuaranteeType, PlanType, RateBand, SellerCost, judge_plan,
)

plan = CommissionPlan(
    name="FY26 Q4",
    plan_type=PlanType.TIERED,
    quota=Decimal("100000"),
    base_rate=Decimal("0.04"),
    accelerator_bands=(
        RateBand(threshold=Decimal("1"), rate=Decimal("0.08")),
        RateBand(threshold=Decimal("2"), rate=Decimal("0.12")),
    ),
    guarantee=Guarantee(
        kind=GuaranteeType.SALARY_DRAW,
        amount=Decimal("20000"),
        repaid=Decimal("5000"),
    ),
    clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=Decimal("6000")),
)

deals = [
    Deal(
        deal_id="D-1",
        name="Analytics rollout",
        company="Northgate Foods",
        stage=DealStage.WON,
        booked_value=Decimal("150000"),
        basis_value=Decimal("150000"),
        salesperson="Ana Ruiz",
    ),
]

cost = SellerCost(
    hours_per_week=Decimal("40"),
    weeks_in_period=Decimal("13"),
    cost_per_hour=Decimal("70"),
)

position = judge_plan(plan, deals, cost)
print(position.total_payout)
print(position.positions[0].reasons)
```

The `booked_value` is what counts toward the quota; the `basis_value` is what the
rate is applied to. They are the same on most plans and different on the plans where
the trap is, which is why they are two fields and not one.

---

## What it does not do

- It does not pay anybody. It works out what is owed.
- It does not track the pipeline. It reads the deals that were booked in a period.
- It does not know who your sellers are, what they can sell, or what you promised
  them beyond what is written in the plan. The plan is the whole truth here.
- It does not decide whether to change the plan. It tells you what the plan pays and
  what it rewards, and the decision is yours.
