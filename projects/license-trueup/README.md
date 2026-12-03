# license-trueup

**Work out what a licence true-up is worth, and whether to chase it at all.**

A true-up is the moment the bill catches up with reality. The customer bought a
number of seats on a term; a period later they are using a different number, and
somebody has to work out what the difference is worth and who has to be asked for
it.

The obvious implementation counts the seats, takes the difference, multiplies by
the overage rate, and sends the invoice. It is short, it is readable, and it is
wrong in six ways that each cost money on their own.

---

## The problem

**One. The count is not the truth, and the confidence in it is part of the bill.**
A seat count from a login log counts every human who ever clicked a link,
including one who logged in once and never came back. A count from an activity
log counts only people who did something billable. Billing on the number without
looking at where it came from means billing on a number nobody would defend if
the customer challenged it.

**Two. The grace seats are a hedge, not a discount.** The grace exists because
the count is uncertain. Applying it to the count and then to the money takes it
off twice, and the customer ends up being billed for seats they were never
going to be charged for.

**Three. The overage is not free money, and the churn it causes is not free
either.** A customer who is billed for a 400% overage does not quietly pay it and
carry on; they leave, and they take the *whole* contract value with them. The
overage has to be compared against the discount that keeping a churning customer
would cost, not against nothing.

**Four. The overage rate is a multiplier, not an addition.** A rate of 1.5 means
the overage seat costs one and a half times the committed seat price. Adding the
multiplier instead of multiplying by it makes every overage seat cost two and a
half times the price, which is how a true-up becomes a dispute.

**Five. A true-up that is outside the window is not a true-up.** The customer has
a right to know what they are being billed for and when. A bill that arrives
after the window has closed is not revenue, it is a complaint, and the business
usually ends up owing the customer the money anyway.

**Six. A flat licence has no overage, however many seats are used.** A customer
on a flat fee bought the product, not the seats. Billing them for seats is
billing for something they did not agree to buy, and it is the single most
expensive way to lose a customer who is paying happily.

---

## What it does

Takes an account, a seat count, and the business's own policy, and produces:

- the **position** on one account — what the overage is worth, what the churn it
  risks is worth, and what should happen to it;
- the **book** for a period — the totals, and the accounts that need a decision;
- the **decision** — one of `none`, `invoice`, `absorb`, `renegotiate`,
  `escalate`, `verify` or `write-off`, with the reasons for it in words.

Money is `Decimal`, always built from a string, never from a float. Money is
rounded to the cent, away from zero, the way a person doing the sum by hand
would.

---

## Install and run

```bash
cd projects/license-trueup
python3 -m pytest          # the tests
python3 scripts/run_demo.py   # the demo
```

There are no dependencies beyond the standard library and pytest.

---

## The demo

Five accounts, each a different trap. Run it and read the output.

### Northgate Foods — the plain case

A per-seat customer, five seats over, and a small bill. Nothing here is a trap,
and that is the point of including it: the other four are only interesting if the
plain one is handled correctly.

```
ACCOUNT: Northgate Foods
============================================================

  basis               per-seat
  committed           100 seats
  grace               5 seats
  count source        activity
  count, raw          110
  peak concurrent     108
  count, adjusted     110
  billable seats      105
  overage seats       5

THE OVERAGE
  gross               $375.00
  churn discount      $0.39
  net value           $374.61
  overage share       0.6%
  payable             $0.00
  window              46 day(s) left

LINES
    overage seats   5 seats     $75.00               $375.00

DECISION: ABSORB

WHY
  - the count is an activity count, which is what the product is actually used for, so nothing is taken off
  - 5 seats are covered by the grace, which is the hedge against the count being wrong, and it comes off the count before anything is priced
  - the overage of $375.00 is under the $500.00 the business thinks is worth the conversation, so it is absorbed
```

The grace takes five of the ten extra seats before anything is priced, so only
five are billable. The bill is $375, which is under the $500 the business thinks
is worth the conversation, so it is absorbed rather than sent.

### Halcyon Foods — the count trap

The telemetry says 260 seats. The count is a **login** count, so it includes
everyone who ever signed in — including people who signed in once and never
came back. The count comes back at 143, which is under the 200-seat commitment,
so there is no overage at all.

```
ACCOUNT: Halcyon Foods
============================================================

  basis               per-seat
  committed           200 seats
  grace               10 seats
  count source        login
  count, raw          260
  peak concurrent     240
  count, adjusted     143
  billable seats      133
  overage seats       0

THE OVERAGE
  gross               $0.00
  churn discount      $0.00
  net value           $0.00
  overage share       0.0%
  payable             $0.00
  window              46 day(s) left

DECISION: VERIFY

WHY
  - the count is a login count, which includes people who signed in once and never came back, so 45.0% is taken off before anything is billed
  - 10 seats are covered by the grace, which is the hedge against the count being wrong, and it comes off the count before anything is priced
  - the count is only 80.0% confident, under the 90.0% the business needs before it will bill on it, so the count is verified first
```

Two things at once. A naive implementation would have billed Halcyon for 60
seats. And the count is only 80% confident, under the 90% the business needs
before it will bill on it, so the count is verified before anything is said to
the customer.

### Bright & Co — the flat licence trap

Forty-five seats on a flat fee. The customer bought the *product*, not the seats,
so there is nothing to bill.

```
ACCOUNT: Bright & Co
============================================================

  basis               flat
  committed           0 seats
  grace               0 seats
  count source        activity
  count, raw          45
  peak concurrent     40
  count, adjusted     45
  billable seats      45
  overage seats       45

THE OVERAGE
  gross               $0.00
  churn discount      $0.00
  net value           $0.00
  overage share       0.0%
  payable             $0.00
  window              46 day(s) left

DECISION: NONE

WHY
  - the count is an activity count, which is what the product is actually used for, so nothing is taken off
  - the customer is on a flat licence, which they bought as a product and not as a number of seats, so the 45 seats they used are not billable
```

The seat count is still counted and still shown. It is just not billable, because
nobody bought it by the seat.

### Meridian Freight — the plain billing case

Fifteen seats over on a $360,000 enterprise contract. The bill is $2,250. The
churn it risks is $8.86, because a bill that is six tenths of one percent of the
contract is a small surprise and a customer who is not going to renew is going
to leave whether they are billed or not.

```
ACCOUNT: Meridian Freight
============================================================

  basis               per-seat
  committed           300 seats
  grace               0 seats
  count source        activity
  count, raw          315
  peak concurrent     310
  count, adjusted     315
  billable seats      315
  overage seats       15

THE OVERAGE
  gross               $2,250.00
  churn discount      $8.86
  net value           $2,241.14
  overage share       0.6%
  payable             $2,250.00
  window              46 day(s) left

LINES
    overage seats   15 seats    $150.00            $2,250.00

DECISION: INVOICE

WHY
  - the count is an activity count, which is what the product is actually used for, so nothing is taken off
  - the overage of $2,250.00 is worth $2,241.14 after the churn it risks, so it is billed
```

The churn discount is the number that decides this, and it is the number that is
easiest to get wrong twice: measured against the *paid term* rather than the
*renewal*, it would be $216,000 and every account on the book would be absorbed;
measured as a straight share of the contract, it could never exceed the overage
and the "is this worth chasing?" question could never be answered.

### Cobalt Health — the banded licence trap, and the window

A banded licence: the first hundred seats at $40, the next hundred at $60, the
next two hundred at $90. The customer committed to 150 and is using 252, so the
overage is seats 151 to 252 — fifty at $60 and fifty-two at $90. The lines are
numbered against the licence, so the customer can see which seat range sits in
which band.

And the period ended on 2025-12-31, three hundred and nineteen days before the
decision is being made, so the true-up window closed long ago.

```
ACCOUNT: Cobalt Health
============================================================

  basis               banded
  committed           150 seats
  grace               0 seats
  count source        customer-reported
  count, raw          280
  peak concurrent     265
  count, adjusted     252
  billable seats      252
  overage seats       102

THE OVERAGE
  gross               $7,680.00
  churn discount      $183.50
  net value           $7,496.50
  overage share       7.1%
  payable             $0.00
  window              -319 day(s) left

LINES
    seats 151-200   50 seats    $60.00             $3,000.00
    seats 201-252   52 seats    $90.00             $4,680.00

DECISION: WRITE-OFF

WHY
  - the count came from the customer, which is better than a login count but not a measurement either, so 10.0% is taken off before anything is billed
  - the true-up window closed 319 days ago, so this is not revenue and it is not a bill
```

The overage is still priced, because it is worth knowing about. It is not
billable, because the window closed. **This is the most expensive mistake in the
project**: a tool that bills it raises $7,680 of revenue that the customer will
dispute, and the business will usually end up owing the money anyway.

### The summary

```
ACCOUNT LIST
============================================================

  account               action        overage       payable       
  Northgate Foods       absorb        $375.00       $0.00         
  Halcyon Foods         verify        $0.00         $0.00         
  Bright & Co           none          $0.00         $0.00         
  Meridian Freight      invoice       $2,250.00     $2,250.00     
  Cobalt Health         write-off     $7,680.00     $0.00         

SUMMARY
============================================================

  accounts              5
  overage, gross        $10,305.00
  to bill               $2,250.00
  absorbed              $375.00
  not billable          $7,680.00
  revenue at risk       $8.86
  net value             $2,241.14

  WARNING: 2 thing(s) need a decision:
    - Halcyon Foods: verify -- the count is only 80.0% confident, under the 90.0% the business needs before it will bill on it, so the count is verified first
    - Cobalt Health: write-off -- the true-up window closed 319 days ago, so this is not revenue and it is not a bill
```

The summary adds up: $2,250 billed + $375 absorbed + $7,680 not billable = $10,305
gross. A summary that leaves the write-off out looks like a book worth $2,250
when it is really a book worth $10,305 that mostly cannot be collected.

---

## How it is put together

```
src/license_trueup/
├── model.py     the inputs and the policy: Account, Commitment, Usage,
│                PriceBand, Policy, and the enums
├── engine.py    the judgement: what the overage is worth, what the churn it
│                risks is worth, and what should happen to it
└── report.py    what the business sees: the account, the book, the summary
```

`model.py` holds the data and the rules that are true regardless of the question
being asked. `engine.py` holds the judgement — deciding what a true-up is worth
is the engine's job, and the engine holds no opinions about what a good policy
looks like. `report.py` renders the decision, the evidence for it, and the
warning that matters most.

### The decisions

| action | what it means |
|---|---|
| `none` | there is no overage, or the licence has no seats in it |
| `invoice` | the overage is worth chasing and the bill goes out |
| `absorb` | the overage is worth less than the churn it causes, so it is written off on purpose |
| `renegotiate` | the customer has outgrown their contract, so they get a new term rather than a bill |
| `escalate` | the overage is too big to send as a letter, so a person takes it |
| `verify` | the count is not good enough to bill on, so it is checked first |
| `write-off` | the window has closed, so this is not revenue |

### The count is discounted by where it came from

| source | what it is | what is taken off |
|---|---|---|
| `activity` | people who did something billable | nothing |
| `login` | everybody who ever signed in | 45% |
| `customer-reported` | the customer's own number | 10% |
| `estimated` | a model's guess | 20% |

A customer's own number is trusted more than a login log and less than an
activity count. And when the customer's number is *lower* than the telemetry's,
the customer's number is the one that is used: they have already told the
business the count is wrong, and billing them anyway starts the dispute before
they have had the chance to open one.

### The policy

| setting | what it means |
|---|---|
| `overage_multiplier` | what an overage seat costs, as a multiple of the committed seat price |
| `discount_multiplier` | what the churned revenue is worth, as a multiple of the renewal |
| `minimum_churn_worth` | the overage at which it is worth having the conversation at all |
| `max_overage_share` | the most of the contract value the overage may be, past which the customer gets a new term |
| `dispute_threshold` | the overage above which the business wants a person rather than a letter |
| `max_confidence` | the confidence below which the count is not good enough to bill on |
| `true_up_window_days` | how long after the period the true-up can be invoiced |

---

## The tests

```bash
python3 -m pytest
```

Ninety-one tests. Each one breaks exactly one rule, and the fixtures are built
so that the other rules have nothing to fire on — a test that fails for two
reasons is a test that stops guarding the thing it was written for the moment
that thing is fixed.

Two files: `tests/test_tu_engine.py` for the judgement and
`tests/test_tu_report.py` for what the business sees.

### The regression checker

```bash
python3 check_tu_regressions.py
```

This is the part that keeps the suite honest. Every defect found while building
this project is listed in `check_tu_regressions.py` with the exact text that
puts it back. The script copies the project to a temporary directory, applies
each defect in turn, and requires the suite to **fail**. A defect the suite
still passes is not guarded by anything, and the guard has to be written before
the project is finished.

```
41 of 41 defects are guarded by a test
every defect found while building this is guarded by a test
```

All forty-one of them were real bugs found by running the demo and reading the
output critically. A few of the more expensive ones:

- the **churn was measured against the paid term** rather than the renewal, so a
  $2,250 true-up on a $360,000 contract looked like it risked $216,000, and
  **every account on the book was absorbed** — the tool was structurally
  incapable of billing anybody;
- the **churn caused by the overage scaled with the share of the contract**
  rather than its square, which made the net value *exactly proportional* to the
  overage, so the rule "absorb it when the churn is worse than the bill" could
  never fire;
- the **renewal was valued at the committed seats** rather than the seats the
  customer is now using, so a customer who had tripled their usage was worth
  the same as one who had not grown at all;
- the **banded licence charged the overage at the first band**, so a customer
  who had outgrown their contract paid the cheap rate on the seats that made
  them outgrow it;
- the **banded lines were numbered against the overage** rather than the
  licence, so a line read "seats 1-100" on an account that had committed to 150
  seats and was being billed for seats 151 onwards;
- the **reason said "the lower number is used"** when the code used the
  telemetry's number anyway — the customer had already said the count was wrong
  and the tool was billing them on it;
- the **write-off was not in the summary**, so a book worth $10,305 looked like
  a book worth $2,250;
- the **net value counted the overages that were never going to be billed**, so
  the summary reported money the business was never going to see.

Two of the forty-one passed silently on the first run of the checker. The cure
was always to find out **why**, never to weaken the assertion:

- the *banded licence charges the overage at the first band* revert was not
  caught because the revert rewrote a line that never fired for the first band,
  so it changed no behaviour at all. The revert was rewritten to break the
  invariant that actually holds the rule up;
- the *account list does not show the payable* revert was not caught because the
  gross overage and the payable are both $750.00 on that account, so the test
  passed for the wrong reason. The test now asserts on the *columns* of the
  table row rather than on the figure appearing anywhere in it.

### The README checker

```bash
python3 check_tu_readme.py
```

Every block of report output in this README has to be something the demo
actually prints, character for character. A README that shows made-up output is
worse than one that shows nothing: it tells the reader the tool produces numbers
it does not produce.

---

## Using it on your own work

```python
from decimal import Decimal
from license_trueup import (
    Account, BillingBasis, Commitment, Policy, Usage, UsageSource,
    judge_account, judge_portfolio,
)

account = Account(
    account_id="A-1",
    name="Northgate Foods",
    billing_basis=BillingBasis.PER_SEAT,
    commitment=Commitment(
        seats=100,
        price_per_seat=Decimal("50"),
        term_months=12,
        term_value=Decimal("60000"),
        committed_from="2026-01-01",
        true_up_window_days=30,
        grace_seats=5,
    ),
    churn_probability=Decimal("0.15"),
)

usage = Usage(
    period_end="2026-12-31",
    active_seats=110,
    source=UsageSource.ACTIVITY,
    confidence=Decimal("0.95"),
)

policy = Policy()

position = judge_account(account, usage, policy, as_of="2026-12-31")
print(position.action)
print(position.gross_overage)
print(position.reasons)
```

`committed_from` is the day the term started. The window runs from the end of
the *usage period*, not from the start of the term, and each account's window
closes on its own date.

---

## What it does not do

- It does not bill anybody. It works out what is worth billing.
- It does not read your telemetry. It takes a count and says where it came from.
- It does not know your pricing. The contract and the policy are the whole truth
  here.
- It does not decide whether to chase a customer. It tells you what the overage
  is worth and what the churn it risks is worth, and the decision is yours.
