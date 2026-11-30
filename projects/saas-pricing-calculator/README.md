# SaaS Pricing Calculator

Work out whether your SaaS pricing is actually making money — and what to
change to fix it.

## The problem this solves

Most founders set a price by vibes, then discover eighteen months later that
every extra customer makes the business *more* money-losing. The three
numbers that decide this are almost never in the same place:

- **Gross margin** — how much of each dollar survives hosting, support and
  payment fees.
- **CAC payback** — how many months of gross profit it takes to earn back
  what you spent acquiring the customer. Under 12 months is the usual bar.
- **LTV:CAC** — lifetime value against acquisition cost. Below 3× means
  growth burns cash faster than it creates it.

This calculator takes those inputs, projects the business month by month, and
tells you three things: whether the current price is viable, what one
specific change would fix it, and what happens if you do nothing.

It also searches for the price that would hit a target LTV:CAC ratio. It
reports honestly when that price does not exist — a $600 CAC against a $10
monthly product cannot be fixed by raising the price.

## Quick start

```bash
../../.venv/bin/python scripts/run_demo.py
```

Edit the numbers in `sample_business()` in `scripts/run_demo.py` to model
your own business.

## The library

```python
from saas_pricing_calculator import BusinessInputs, project, recommend

inputs = BusinessInputs(
    monthly_price=49.0,
    customers=240,
    monthly_churn=0.035,
    gross_margin=0.85,
    cac=185.0,
    fixed_costs=62000.0,
    months=12,
)

snapshot = project(inputs)
for finding in recommend(inputs):
    print(finding.severity, finding.title, "-", finding.detail)
```

### What `project()` returns

A `Snapshot` with the month-by-month projection plus:

| Field | Meaning |
|---|---|
| `mrr` | Monthly recurring revenue at the end of the horizon |
| `gross_margin` | Fraction of revenue left after direct costs |
| `ltv` | Customer lifetime value (`arpu × margin ÷ churn`) |
| `cac_payback_months` | Months of gross profit to earn back CAC |
| `ltv_cac_ratio` | LTV ÷ CAC |
| `net_profit` | Monthly profit after fixed costs at the end of the horizon |
| `break_even_customers` | Customers needed to cover fixed costs |
| `liveness` | 0–100 score combining margin, payback, ratio and profit |

### Pricing search

```python
from saas_pricing_calculator import find_price_for_target

target = find_price_for_target(inputs, target_ltv_cac=3.0)
print(target.multiplier, target.achievable)
```

`achievable=False` means no price inside the search range fixes the
business — look at CAC or churn instead.

## What it will tell you that spreadsheets won't

- **"Your gross profit covers 59% of your fixed costs"** — the difference
  between *losing money per customer* and *not being big enough yet*. Those
  need opposite fixes, and most tools collapse them into one number.
- **"Your churn is doing more damage than your price"** — churn dominates
  LTV; a 1-point churn improvement is usually worth more than a 10% price
  rise.
- **"Raising your price fixes it"** vs **"lowering your price fixes it"** —
  the direction depends on whether you are losing money per customer or
  simply undersized.

## Project layout

| File | Purpose |
|---|---|
| `src/saas_pricing_calculator/model.py` | Tier pricing and the projection arithmetic |
| `src/saas_pricing_calculator/recommend.py` | Findings engine and advice |
| `src/saas_pricing_calculator/report.py` | Text rendering of snapshots and findings |
| `scripts/run_demo.py` | Runnable example |
| `tests/` | Unit tests for the arithmetic and the advice engine |

## Tests

```bash
../../.venv/bin/python -m pytest
```

## Assumptions

- Churn is modelled as a monthly percentage of customers lost, which is
  the standard simplified SaaS model.
- Gross margin is applied to revenue after direct costs; fixed costs are
  subtracted monthly.
- CAC is a cash cost paid at acquisition time and is not amortised into
  profit; it is used for payback and LTV:CAC instead.
- The projection holds price and gross margin constant for the horizon.
