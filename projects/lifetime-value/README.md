# Customer Lifetime Value

Work out what a customer is really worth, decide whether the money spent
getting them was justified, and say what changed.

## The problem this solves

Almost every company knows its churn rate and almost none can answer the
question that follows: *should we keep paying to acquire customers like
these?*

The LTV number that gets quoted is usually wrong in one of four ways, and
each way makes the number flatteringly large:

- **It is revenue, not profit.** A customer paying $120 a month who costs
  $100 to serve made $20. Quoting the $120 says a customer that loses
  money is a good one.
- **It is a projection.** "They will stay 24 months" is a guess dressed
  up as a measurement. The customers who churned in month three are not
  in the projection.
- **It ignores the discount.** A cohort acquired with 50% off looks good
  on margin and is a loss after the discount.
- **It compares cohorts of different ages.** A three-month-old cohort
  measured against a two-year-old cohort is not a comparison, it is a
  subtraction.

This measures each cohort from the payments actually received, subtracts
what it cost to serve them, and refuses to compare a cohort that has not
had time to earn against one that has.

## The core idea

```
ltv        = (revenue − cost to serve) over the customer's whole life
cac        = acquisition spend ÷ customers
payback    = the month cumulative margin first covers the cac
ltv/cac    = how many times the acquisition cost came back
```

Four judgements do the work, and each of them is a place where the
obvious implementation is wrong:

**Lifetime value is margin, not revenue.** The number that has to cover
the acquisition cost is the money left over, not the money that came in.

**A churned customer's life stops when they churned.** Their payments
after the churn month are dropped. A customer who left in January does
not go on paying all year.

**Payback is the month the money came back.** It is counted in payment
months — month 1 is their first month of payment — and it is the month
*cumulative margin* first covers the cost. A customer whose margin never
covers the cost has **no payback**: the answer is "never", not a large
number of months. Those are different facts and the code keeps them
apart.

**A cohort that has not matured gets no verdict.** Three months of data
is not enough to judge a cohort, so the tool says so rather than
producing a confident number from nothing. It is not judged, it is not
failed, and it is not compared.

The verdict is the **weakest** of the tests, not the average. A cohort
that clears the lifetime floor but never pays back is still a cohort that
ties up cash.

## The output

```
COHORT VALUE

cohort     size  mrr          cost/mo     margin/mo    cac         ltv          ltv/cac   payback  
--------------------------------------------------------------------------------------------------
2024-01    12    $150.00      $30.00      $120.00      $300.00     $1,440.00    4.80x     3.0mo    
2024-04    10    $180.00      $160.00     $20.00       $350.00     $180.00      0.51x     never    
2024-07    10    $180.00      $32.14      $147.86      $500.00     $414.00      0.83x     5.0mo    
2024-10    14    $160.00      $35.00      $125.00      $280.00     $375.00      1.34x     3.0mo    

mrr, cost/mo and margin/mo are per customer per month
ltv is per customer, lifetime; payback is in months
a dash means the number has no denominator
```

Read that table carefully and two things jump out.

`2024-04` has the **highest mrr** of any cohort — $180 a month against
$150 for the healthy one — and the **worst** ltv in the table at $180.
The cost to serve those customers went up to $160. On revenue this cohort
looks like the best one. On margin it is a loss.

`2024-07` has a healthy $147.86 of monthly margin and a payback of five
months. It still fails, twice: the acquisition cost of $500 is over the
$400 ceiling, and the cohort returned 0.83 times what it cost. This is
the discount trap — the discount is not in the margin line, it is in the
`cac` line, and a tool that only looks at margin tells you this cohort
is fine.

`2024-10` looks like the best cohort in the table on ltv/cac at 1.34x.
It has three months of data. It is not judged, because a verdict is a
claim and three months cannot support one.

## Why a cohort is not worth it

```
ACQUISITION: 2024-07
============================================================

  verdict      NOT WORTH IT
  ltv          $414.00 per customer
  cac          $500.00 per customer
  ltv/cac      0.83x
  payback      5.0mo

WHY
  - a customer is worth 414.00, which is under the 1000.00 floor
  - acquisition cost 500.00 is over the 400.00 ceiling
  - the cohort returned 0.83 times its acquisition cost
```

Every reason is a specific number, and every number is one a reader can
check against the table above. The verdict is not worth it because *one*
thing failed — it is not worth it because three did.

## What changed

```
COMPARISON

  - lifetime value went down from 2024-01 to 2024-07 (1440.00 to 414.00)
  - payback got slower, from 3.0 to 5.0 months
  - churn went up, from 0% to 80%
```

That is the whole business problem in three lines: value fell, the money
takes longer to come back, and people are leaving. Churn went from
nothing to four in five.

The comparison runs from the **earliest** cohort to the **latest**,
because that is the order a reader means when they ask "is it getting
better or worse". Ordering by how long each cohort has been running puts
the newest cohort at one end and says the opposite of what happened.

## When the plan is the problem

If no mature cohort clears the lifetime floor, the floor is wrong, and
the tool says so:

```
  NOTE: No mature cohort clears the lifetime floor. That is a plan
  problem, not a cohort problem: the floor is set above what any
  cohort earns. Fix the floor, or fix the product, before cutting
  acquisition spend.
```

Without this, a mis-set target sends someone to cut acquisition spend
when the real answer is that the target is wrong.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Use

```bash
make demo      # four cohorts, each failing in a different way
make test      # the test suite
make regressions  # break the code on purpose, check the tests notice
make readme    # check this README quotes the demo's own output
```

## The four demo cohorts

| cohort | what it is | what it shows |
|---|---|---|
| `2024-01` | old, healthy, profitable | the baseline; worth it |
| `2024-04` | high revenue, terrible margin | the cost to serve got away from you |
| `2024-07` | real margin, ruinous acquisition | the discount trap |
| `2024-10` | three months old | too new to judge, and reported that way |

## How it is checked

`make regressions` breaks each of the twenty-two defects that were found
while building this, one at a time, and checks the test suite fails
every time. A defect the suite still passes is not guarded by anything.

Two of those defects are worth naming here, because both produced a
number that looked right and meant something else:

- A churned customer's payments **after** the churn month were counted,
  which said a customer who left in January went on paying all year.
- The comparison sorted cohorts by **how long they had been running**
  rather than by when they arrived, which put the newest cohort at one
  end and reported the direction of change backwards.
