# Commission Calculator

Work out what a commission is really worth — after tax, overhead, tooling,
bench cost, and the hours you cannot bill.

## The problem this solves

A commission plan is quoted as a percentage. "10% of the deal." The
percentage is the easiest number in the arrangement to agree on and the
least useful one to live with, because it hides everything that decides
whether the deal was worth taking:

- **What the percentage is applied to.** First-year revenue and total
  contract value differ by three times on the same deal. A plan that
  says "10%" and does not say "of what" is not a plan.
- **Tax.** The gross is not money in your account.
- **The hours that are not billable.** Nobody bills forty hours a week.
  A rate calculated on forty is a rate that flatters the plan.
- **Overhead, tooling, and bench.** Somebody has to run the business,
  you cannot work without the tools, and the months you are not billing
  are paid for too.
- **The cost of the seller's time.** This is the number that decides
  whether the arrangement is fair, and it is not the same as the
  delivery cost. The commission pays for selling; the delivery cost is
  what it costs to build the product.

Most commission calculators stop at the gross. This one goes all the way
to the number you would have to quote to earn the same money.

## Usage

```python
from commission_calc import CommissionPolicy, CostStructure, Deal, DealStage, run, render_report

policy = CommissionPolicy(
    name="FY26 Q4 Sales",
    base_rate=0.10,
    target=25_000,
    period_months=3,
)

costs = CostStructure(
    tax_rate=0.30,
    non_billable_hours_per_week=12,
    billable_hours_per_week=28,
    overhead_per_week=420,
    tooling_per_month=180,
    bench_cost_per_month=1_400,
    seller_cost_per_hour=95,
)

deals = [
    Deal(
        deal_id="D-101",
        name="Northwind migration",
        company="Northwind",
        stage=DealStage.WON,
        first_year_revenue=120_000,
        total_contract_value=360_000,
        gross_margin=0.78,
    ),
]

result = run(deals, policy, costs)
print(render_report(result, policy, costs, deals))
```

## What the report gives you

**What you actually take home.** The gross, the tax, and the effective
rate — the take-home as a fraction of the basis. That last number is
the one to compare two offers with, and it is almost never the rate in
the contract.

```
WHAT YOU TAKE HOME
------------------------------------------------------------------------------
  Gross commission      $      12,000
  After tax             $       8,400
  Effective rate                7.0%
  Average rate applied         10.0%
  Drop from that rate            30%
```

**What it works out to per hour.** Billable hours are what is left
after the non-billable work, and the costs are scaled to the period the
commission covers. Both details matter: an annual commission divided by
one month's hours comes out twelve times too small.

```
WHAT IT IS WORTH PER HOUR (over 3 month(s))
------------------------------------------------------------------------------
  Billable hours/month          84.9
  Billable hours/period        254.8
  Commission per hour   -$          7
  Loaded seller cost    $          95
  Margin per hour       -$        102
```

**The issues.** The quota, the gap between the applied rate and the
effective one, and whether the commission covers the cost of the
seller's time.

## The break-even rate

The number to put on the table. Given the revenue you expect to close,
the costs you carry, and the take-home you want, it works out the rate
you would need.

```python
from commission_calc import break_even_rate

needed = break_even_rate(
    policy,
    costs,
    target_take_home=15_288,
    expected_revenue=215_000,
    period_months=3,
)
# 16.9%
```

The plan pays 10%. Earning $15,288 on this revenue needs 16.9%. The gap
is the negotiation.

## Plan types

| Type | How the rate is chosen |
|---|---|
| `FLAT_RATE` | The base rate, always. |
| `ON_TARGET` | The base rate until the quota is met, then the on-target rate. |
| `ACCELERATOR` | The base rate until the period crosses the accelerator threshold, then the accelerator rate. |
| `TIERED` | The tier with the highest threshold the deal reaches. |
| `SPIFF` | A flat payment on top of the base commission. |

And the payout basis — what the rate is applied to:
`FIRST_YEAR_REVENUE`, `TOTAL_CONTRACT_VALUE`, `GROSS_MARGIN`,
`NET_REVENUE`.

## Things it gets right that are easy to get wrong

- **Only won deals pay.** A deal in negotiation is not commission.
- **The period scales the costs.** A quarterly plan is compared against
  three months of overhead, not one.
- **The drop is measured against the rate that applied**, not the
  headline. On a tiered plan the base rate is the floor, and comparing
  against it produced a negative "drop", which read as a bonus.
- **The seller cost is compared with the seller cost.** The delivery
  cost is what building the thing costs; comparing a commission to it
  says nothing about whether the plan is fair.
- **Billable hours are what is left**, not what is hoped for.
- **A negative amount reads as -$7, not $-7.** The second one is not a
  currency amount and people misread it as a typo.

## Running it

```bash
make test    # run the tests
make demo    # run the demo
```

## Layout

| File | What it does |
|---|---|
| `src/commission_calc/model.py` | The data: policies, deals, costs, payouts |
| `src/commission_calc/calculate.py` | The maths: basis, rate, tax, hourly rate, break-even |
| `src/commission_calc/pipeline.py` | Runs it all and works out the issues |
| `src/commission_calc/report.py` | Renders the report |
| `scripts/run_demo.py` | A worked example |
| `tests/` | 76 tests |
