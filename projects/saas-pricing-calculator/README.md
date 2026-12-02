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

This calculator takes a business — its tiers, its customer counts, its churn,
its costs — and tells you three things: whether the current price is viable,
what one specific change would fix it, and what happens if you do nothing.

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
from saas_pricing_calculator import BusinessInputs, Tier, analyse, snapshot

inputs = BusinessInputs(
    tiers=(
        Tier(name="Starter", monthly_price=19.0, included_units=1, cost_per_unit=1.20),
        Tier(name="Team", monthly_price=49.0, included_units=5, per_unit_price=8.0),
    ),
    customers_per_tier={"Starter": 820, "Team": 240},
    units_per_customer={"Starter": 1, "Team": 7},
    monthly_churn_rate=0.035,
    acquisition_cost=185.0,
    fixed_monthly_costs=62_000.0,
    sales_tax_rate=0.0,
    months=12,
    new_customers_per_month=25,
)

snap = snapshot(inputs)
print(snap.mrr, snap.gross_margin, snap.net_profit)

for finding in analyse(inputs).findings:
    print(finding.severity, finding.title, "-", finding.detail)
```

### The two numbers that have to agree

The headline MRR and the tier table are on the **same basis**: both are net
of sales tax. A tax is collected from the customer and handed to the
government, so it is never the seller's revenue, and a tier's share of MRR has
to be net of it if the tier column is to add up to the headline.

Here is the demo's summary. The tier MRR column adds to the headline MRR
exactly, and the total row proves it:

```text
==================================================================
  1106 customers   |   MRR $42,818.00
==================================================================

  Gross profit      $   36,496.40
  Fixed costs       $   62,000.00
  Net profit        $  -25,503.60
  Gross margin             85.2%
  ARPU              $       38.71

  LTV               $      942.82
  CAC               $      185.00
  LTV:CAC                   5.10x
  CAC payback               5.6 months
  Break-even               1,879 customers

  ----------------------------------------------------------------
  tier          cust   rev/cust   margin          MRR
  ----------------------------------------------------------------
  Starter        820      19.00      94%    15,580.00
  Team           240      65.00      83%    15,600.00
  Business        46     253.00      77%    11,638.00
  ----------------------------------------------------------------
  total         1106                        42,818.00
  ----------------------------------------------------------------

==================================================================
```

### What the advice says

```text
[CRITICAL] Losing $25,504 per month

    Your gross profit covers 59% of your fixed costs, so the business is not
    losing money on the customers you have -- it is simply not big enough to
    cover the fixed base yet. Growing into your current cost base is the fix.
    At the current plan -- 25 new customers a month against 3.5% churn -- the
    business does not reach break-even within five years. The loss compounds,
    so the plan has to change.

    evidence: net_profit=-25503.6, gross_profit=36496.4, fixed_costs=62000.0,
    fixed_cost_coverage=0.5887, months_to_breakeven=None,
    new_customers_per_month=25, monthly_churn_rate=0.035

[INFO] You need 773 more customers to break even

    At your current margin, break-even is 1879 customers. You have 1106. Each
    new customer also brings its own acquisition cost, so plan for that in the
    cash forecast. The current plan does not get you there: 25 new customers a
    month against 39 lost to churn is 14 fewer every month. The gap only gets
    wider.

    evidence: breakeven_customers=1879, current_customers=1106, gap=773,
    net_new_customers_per_month=-13.7

==================================================================
```

### The forecast

```text
  12-MONTH FORECAST
==================================================================

  mo  customers     revenue  gross profit   net profit        cash
------------------------------------------------------------------
   1      1,092      42,287        36,044      -25,956     -30,581
   2      1,079      41,775        35,607      -26,393     -61,599
   3      1,066      41,281        35,186      -26,814     -93,037
   4      1,054      40,804        34,780      -27,220    -124,883
   5      1,042      40,344        34,387      -27,613    -157,121
   6      1,031      39,899        34,009      -27,991    -189,737
   7      1,020      39,471        33,643      -28,357    -222,719
   8      1,009      39,057        33,291      -28,709    -256,053
   9        999      38,658        32,951      -29,049    -289,727
  10        989      38,273        32,622      -29,378    -323,730
  11        979      37,901        32,305      -29,695    -358,050
  12        970      37,542        32,000      -30,000    -392,675
```

## The judgements this tool makes

**A break in the plan has to be shown, not implied.** The static gap —
"break-even is 1,879 customers, you have 1,106" — is what you would need if
nothing changed. Whether the current plan actually delivers those customers
is a different question. On a plan taking 25 new customers a month against
39 lost to churn, the base *shrinks*: the gap does not close, it widens. The
report says so, because "you need 773 more customers" on a plan that is
losing customers is the kind of sentence that gets a founder to wait for
something that never happens.

**How long until the loss ends is a projection, not a division.** The
earlier version computed it as `gap ÷ total_customers × 12`, which divided
by the *whole* customer base rather than the gap. A business with 5,000
customers was told it would break even in 3 months; one with 100 was told
165 — exactly backwards. The number also ignored the churn rate and the
growth rate entirely, so the same business reported 16.5 months whether
customers left at 0% a month or 20%. A number that cannot change when the
thing it depends on changes is not measuring anything.

Now the time to break-even is projected month by month: churn is applied,
new customers arrive, the gross profit moves with them, and the first month
that is not in the red is the answer. If the plan never gets there, the
report says *never* rather than printing a number that is a guess.

**The growth plan lives on the business, not on a function call.** The
forecast used to take a growth rate as an argument while the advice had no
growth rate at all — so the two answered different questions about one
business. `new_customers_per_month` is now a field on `BusinessInputs`, and
the forecast and the advice are about the same plan.

## What it will tell you that spreadsheets won't

- **"Your gross profit covers 59% of your fixed costs"** — the difference
  between *losing money per customer* and *not being big enough yet*. Those
  need opposite fixes, and most tools collapse them into one number.
- **"The current plan does not get you there"** — a gap you can close, and a
  gap that is widening, look identical in a spreadsheet.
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

## How it is checked

Two checkers run alongside the tests.

`check_sp_regressions.py` breaks each of the 17 defects found
while building this project and requires the test suite to fail. A defect
the suite still passes is a defect nothing is guarding, and the guard has
to be written before the project is finished. The rule that keeps it
honest: a revert that changes no behaviour passes the suite, and a test
that asserts a figure appears *somewhere* passes whatever the total says.
Both are failures there, not passes.

`check_sp_readme.py` requires every block of output in this README to be
something the demo actually prints, character for character, in a
contiguous run of the demo's own lines.

## Assumptions

- Churn is modelled as a monthly percentage of customers lost, which is
  the standard simplified SaaS model.
- Gross margin is applied to revenue after direct costs; fixed costs are
  subtracted monthly.
- CAC is a cash cost paid at acquisition time and is not amortised into
  profit; it is used for payback and LTV:CAC instead.
- The projection holds price and gross margin constant for the horizon.
- Sales tax is applied to every tier's billings in the same proportion, so
  the tier figures blend to the headline.
