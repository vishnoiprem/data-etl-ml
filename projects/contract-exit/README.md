# contract-exit

**Whether a business should get out of a contract it does not want, what
leaving costs, what staying costs, and whether there is even a way out.**

Every business has contracts it is stuck with. The lease it cannot end, the
supplier that keeps missing service levels, the advisory retainer nobody
uses. The instinct is to ask the penalty. But the penalty is usually the
*smallest* number in the decision. The expensive part is the term that is
still running.

This tool does one thing: it puts the two ways side by side and says which is
cheaper.

```
pip install -r requirements.txt
python3 scripts/run_demo.py
```

---

## What it does

For each contract it answers five questions:

1. **What staying costs** -- the remaining commitment, with the money already
   paid for shown separately so it is clear it is not in the comparison.
2. **What leaving costs**, one way out at a time.
3. **The difference**, which is the number the exercise is about.
4. **Whether the way out is open**, and until when.
5. **What to do.**

```
==========================================================================
  THE CONTRACTS
==========================================================================

  6 contracts
  1,032,190.00 of staying with all of them
  39,666.67 would be saved by leaving these:
    Calder & Sons
    Marchmont Facilities
  these cannot be left:
    Fenwick Logistics

==========================================================================
  EVERY CONTRACT
==========================================================================

    Fenwick Logistics -- warehouse lease
      CANNOT_LEAVE - this contract cannot be terminated before 2030-04-01
      staying costs 914,466.67, no way out
    Calder & Sons -- components
      LEAVE - leaving is cheaper by 5866.67 over the rest of the term
      staying costs 8,833.33, leaving costs 2,966.67
    Marchmont Facilities -- cleaning
      LEAVE - leaving is cheaper by 33800.00 over the rest of the term
      staying costs 56,700.00, leaving costs 22,900.00
    Oakhurst Advisory -- strategy retainer
      NOT_ENOUGH_TO_SAY - no alternative has been costed, so the two ways cannot be compared
      staying costs 30,500.00, cannot compare
    Harlington Cloud -- hosting
      STAY - staying is cheaper by 34100.00 over the rest of the term
      staying costs 17,690.00, leaving costs 51,790.00
    Marchwood Print -- catalogues
      STAY - staying is cheaper by 4000.00 over the rest of the term
      staying costs 4,000.00, leaving costs 8,000.00

==========================================================================
  WHAT THE VERDICTS MEAN
==========================================================================

  leave            leaving is cheaper over the rest of the term
  stay             staying is cheaper over the rest of the term
  cannot_leave     there is no way out before a date
  not_enough_to_say the numbers are not there to decide
```

---

## The rules the tool follows

These are not preferences. Each one is a place where the obvious approach
gives the wrong answer.

### Sunk money is in no comparison

The months already paid for are gone whichever way the business goes. "Stay"
costs the *remaining* commitment, not the whole contract.

A tool that includes the sunk money makes staying look expensive and leaving
look cheap. That is a category error, not an arithmetic mistake, and it is
the single most common way a contract-exit calculator talks a business into
paying a penalty it did not need to pay.

### The remaining term is counted from today

Not from the start of the contract. A contract that began in January and ends
in January has twelve months of term and *none of them left* on the day it
ends.

### Waiting it out is not a way out

Letting a contract run to its end costs exactly what staying costs: the
business pays the old supplier for the whole remaining term either way. So
it is reported as a fact -- "or do nothing and wait 61 days (it ends on its
own)" -- and it is never one of the ways out the verdict is decided on.

If it were, every verdict would be settled by a tie that means nothing.

### The contractual notice is a floor, not a target

The business may serve more notice than the contract asks for, to avoid
paying two suppliers at once. So there is more than one way out, and the tool
shows the options rather than picking one silently.

### A gap is worse than an overlap

An overlap costs money. A gap means the business is without the service. The
tool reports both, and never prices a gap as if it were free.

### The old supplier is never paid past the end of its term

A notice that runs past the contract's end date buys the supplier nothing.
The contract has finished and the business is not liable for it.

### Work that stops costs nothing to replace

The replacement is a *kind*, not a number, and each kind has its own cost
shape. Another supplier has its own price and its own lead time. Work brought
in-house has a one-off cost to move it. Work that stops has no replacement
at all, so its cost is known to be zero -- the comparison can be finished
rather than deferred.

### No number is invented

Where the business has not said what the replacement costs, the tool reports
the half it knows and says the comparison cannot be finished. `not_enough_to_say`
is not a verdict to stay. It is a verdict that the business has not said
enough yet.

### A contract that cannot be terminated has no ways out

The tool says so and says when it ends. This is the most valuable thing it
can do, because it stops somebody serving notice on a contract that cannot
be terminated.

---

## One contract in full

```
==========================================================================
Harlington Cloud -- hosting
  VERDICT      STAY
  WHY          staying is cheaper by 34100.00 over the rest of the term

  THE CONTRACT
    a month                 8,700.00
    months used             22
    months left             2.0
    the term ends            2027-01-01
    the notice it needs      90 days

  THE TWO WAYS
    staying costs            17,690.00   (the rest of the term)
    already paid for          191,400.00   (sunk: gone either way)
    or do nothing and wait    61 days   (it ends on its own)

  WHY SOMEONE MIGHT WANT OUT
    the supplier missed three service levels this year

  THE WAYS OUT
      the contractual notice
        notice 90 days   out by 2027-01-30
        the old supplier for 2.0 months   17,690.00
        paying the replacement as well   4,000.00
        the penalty                26,100.00
        moving across              4,000.00
        in total                   51,790.00
        which is 34,100.00 MORE than staying

  WHAT TO DO
    staying is cheaper by 34100.00 over the rest of the term
    the reason for wanting out is not a money reason (the supplier missed three service levels this year),
    so the decision is whether that is worth 34,100.00
```

Read that last section carefully. The money says stay. The service levels say
go. Both are true, and the tool does not pretend the money settles it -- it
puts the price of the complaint next to the complaint and lets the business
decide.

---

## Using it

```python
from datetime import date

from cxexit import Alternative, Contract, Policy, Replacement, plan, render_report

POLICY = Policy(material_amount=1_000.0, exit_lead_days=30)

CONTRACTS = [
    (
        Contract(
            supplier_name="Harlington Cloud",
            contract_name="hosting",
            start_date=date(2025, 1, 1),
            end_date=date(2027, 1, 1),
            monthly_cost=8_700.0,
            months_used=22,
            penalty_months=3.0,
            notice_days=90,
        ),
        Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=7_500.0,
            lead_time_days=45,
            migration_cost=4_000.0,
            reason="the supplier missed three service levels this year",
        ),
    ),
]

book = plan(CONTRACTS, POLICY, as_of=date(2026, 11, 1))
print(render_report(book))
```

### The inputs

`Contract` is what the business is bound to:

| field | what it means |
|---|---|
| `start_date`, `end_date` | the term. `end_date=None` means it runs on until terminated |
| `monthly_cost` | what it costs a month |
| `months_used` | the months of the term already paid for -- reported as sunk, never compared |
| `penalty_months`, `penalty_amount` | the cost of terminating early. `penalty_months=None` means no termination clause |
| `notice_days` | the notice the contract requires. `None` means it says nothing |
| `can_terminate` | whether it can be ended at all before its end date |

`Alternative` is what the business would do instead:

| field | what it means |
|---|---|
| `replacement` | the *kind*: `SUPPLIER`, `IN_HOUSE`, `STOP` or `NONE` |
| `monthly_cost` | what the replacement costs a month. `None` means it has not been said |
| `lead_time_days` | how long the replacement takes to stand up |
| `migration_cost` | the one-off cost of moving |
| `reason` | a reason for leaving that is not about money. Reported, not priced |

`Policy` is what the business has told the tool:

| field | what it means |
|---|---|
| `material_amount` | the money by which the two ways must differ before the difference is worth acting on |
| `exit_lead_days` | the days' notice the business needs to run an exit properly. It may serve more than the contract asks for |

---

## The four verdicts

| verdict | what it means |
|---|---|
| `leave` | leaving is cheaper over the rest of the term, and the way out is open |
| `stay` | staying is cheaper over the rest of the term |
| `cannot_leave` | there is no way out before a date, whatever the money says |
| `not_enough_to_say` | the numbers are not there to decide |

---

## How it is checked

```
python3 -m pytest                    # 85 tests
python3 scripts/run_demo.py          # the worked example
python3 check_cxexit_regressions.py  # 14 defects, each one broken on purpose
python3 check_cxexit_readme.py       # the README quotes the demo's own output
```

The regression checker is the important one. A passing test suite does not
prove the tool works; a test that cannot fail on the broken code is not
guarding anything. So every defect found while building this is listed, put
back into the source one at a time, and the suite is run: if the suite still
passes, the defect is not guarded and the guard has to be written before the
project is finished.

Fourteen defects are listed there, including the ones the worked example
found and the tests never would have:

- the remaining term was counted from the start of the contract, not from
  today, so every stay cost was wrong and every verdict with it;
- the old supplier was paid past the end of its term;
- a contract that could not be terminated was given ways out anyway, and a
  leaving cost with them;
- letting a contract run out was offered as a way of leaving, which settled
  every verdict on a tie that means nothing;
- the saving counted contracts the tool had not said to leave;
- the report quoted a leaving cost for a contract it could not compare.

The cure for an unguarded defect is always to find out *why* -- the fixture
did not isolate the rule -- and fix the fixture. Never to weaken the
assertion.

---

## Layout

```
src/cxexit/
  model.py    the inputs and the policy: what the business has to tell the tool
  engine.py   the judgement: whether to get out, and what it costs
  report.py   what the reader sees
tests/        the engine and the report
scripts/      the worked example
```
