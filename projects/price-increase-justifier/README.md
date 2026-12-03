# Price Increase Justifier

Every business buys something. Every few months a supplier sends a letter
saying the price is going up, and somebody has to decide what to do about
it before a date nobody was watching.

The letter is usually a percentage. "Hosting costs 9% more from 15
December." A percentage on its own does not tell the buyer anything,
because:

- 9% of what? A 9% rise on a £87,000 hosting line is £7,830. A 9% rise on
  a £1,000 licence is £90. Same letter, different size.
- 9% compared with **what**? The contract says 3%. The market says 3.5%.
  The buyer's own budget says something else again.
- 9% starting **when**? The money starts on one date. The decision has to
  be made before it, and by how much time depends on how long the
  business takes to get a decision made.
- and was the notice even **valid**? A contract usually requires 90 days'
  notice of a price change. A letter with 30 days on it is not the same
  argument as a letter with 90.

So the tool answers four questions for each notice: **what are we being
asked to pay, what are we owed, what is fair, and by when do we have to
decide.** Then it says what to do.

## The two yardsticks

This is the part that is easy to get wrong, and it is the whole project.

A price increase has to be measured against something. There are two
somethings, and they are not the same:

| | what it is | what it means |
|---|---|---|
| **the contract** | the cap the buyer signed up to | what the buyer is **entitled** to pay. Enforceable. |
| **the benchmark** | what the market charges for the same thing | what is **fair**. Arguable. |

**When both exist, the lower one is the yardstick.** A buyer who pays the
benchmark when the contract caps the increase lower is still paying more
than they agreed to, so the benchmark cannot lift the yardstick above the
cap.

**But the reference is not the only fact.** Both gaps exist at once, and
the report shows both:

- the **enforceable** gap — the money above the contract's cap
- the **arguable** gap — the money above what the market charges

Marchmont in the example below was asked for 6% on a contract capped at
4%, in a market that had gone up 2.5%. The market is the lower yardstick,
so the market is what the verdict is judged on — but the supplier has
still broken the contract by 2 points, and that 840.00 is money the buyer
is owed, not money the buyer has to argue about.

## Three states, not two

Most of what a business buys has **no market price**. Nobody else sells
"our bespoke consulting retainer". So the benchmark is often unknown, and
a tool that needs one to work works on a fifth of the book.

There are three states, and the third is a real answer:

| | |
|---|---|
| a yardstick above the ask | accept |
| a yardstick below the ask | push, or challenge if the notice was short |
| **no yardstick at all** | **no_reference** — "nothing was said about what this is worth, so there is no way to say whether the increase is fair" |

The last one is not a failure and it is not an accept. It is the tool
saying it cannot judge, which is the truth, and refusing to guess. The
increase is still real and still costs money — the report shows the
overspend against the budget — but there is no argument to make about it
because there is nothing to measure against.

## The basket is not an average

A notice usually covers several items: a licence, a support retainer,
hosting, professional services. Each has its own price and its own
increase, and **the percentages do not spread the money evenly**.

The naive move is to average them. The honest move is to report every
line and **rank by the money on the line**, because the buyer's
counter-offer is written per line and the pounds are what the
negotiation is about. A line where 4% is £5,000 outranks a line where
40% is £200.

## The deadline is not the effective date

The money starts on one date. The decision has to be made before it, by
however long the business says it needs. So the tool reports a **date for
deciding** — the effective date less the business's decision lead time.

And the deadline is never before the day the notice arrived. A business
cannot be told to decide by a date that had already passed when the
letter landed on its desk. When the lead time is longer than the gap
between receipt and effect, the business is **already too late**, and the
tool says so rather than handing back a date in the past.

## What the business has to tell the tool

| | what it is |
|---|---|
| `decision_lead_days` | how long the business needs to decide and act |
| `contract_min_notice_days` | the notice the contract requires. `None` means the contracts do not say |
| `material_amount` | the money above which an increase is worth a real argument |

The contract cap and the benchmark are **per line**, because a contract
can cap the hosting and leave the support retainer alone.

## The output

Here is the whole book:

```
==========================================================================
  THE PRICE INCREASES
==========================================================================

  5 notices from suppliers
  1 accept, 1 push, 1 challenge, 1 no_reference, 1 too_late
  34,770.00 of increases in total
  11,950.00 of it is above what the contracts say
  37,770.00 of overspend against the budgets

==========================================================================
  WORTH RAISING
==========================================================================

    Harlington Cloud
      CHALLENGE - the ask is above what the contract says, and the notice was shorter than the contract requires
      7,950.00 of increase
    Marchmont Facilities
      PUSH - the ask is above what the market says, by 1470.00
      2,520.00 of increase
    Fenwick Logistics
      TOO_LATE - the date for deciding has passed, so this can no longer be prevented
      9,600.00 of increase

==========================================================================
  EVERY NOTICE
==========================================================================

    Harlington Cloud
      CHALLENGE - 7,950.00 of increase
      14 days to decide
    Marchmont Facilities
      PUSH - 2,520.00 of increase
      61 days to decide
    Fenwick Logistics
      TOO_LATE - 9,600.00 of increase
      the date for deciding has passed
    Calder & Sons
      ACCEPT - 300.00 of increase
      31 days to decide
    Oakhurst Advisory
      NO_REFERENCE - 14,400.00 of increase
      19 days to decide

==========================================================================
  WHAT THE VERDICTS MEAN
==========================================================================

  accept       the ask is at or below what the yardstick says
  push         the ask is above what the yardstick says
  challenge    above the yardstick, or the notice was too short
  no_reference nothing was said about what this is worth
  too_late     the date for deciding has passed
```

And one of them in full — the one with both a cap and a benchmark, where
the two gaps are different numbers:

```
==========================================================================
Marchmont Facilities
  VERDICT      PUSH
  WHY          the ask is above what the market says, by 1470.00

  THE PRICES
    today                    42,000.00
    asked for                44,520.00
    above what the contract says 840.00
    above what the market says   1,470.00
    in dispute                    1,470.00
    over the budget          3,520.00

  THE LINES
      cleaning contract
        today 42,000.00   asked 6.0%   -> 44,520.00
        the contract allows 4.0%   -> 43,680.00
        the market allows 2.5%   -> 43,050.00
        above the market by 1,470.00
        above the contract by 840.00

  WHEN
    decide by 2027-01-01   (92 days from the notice)
    the money starts 2027-01-31

  WHAT TO DO
    the ask is above what the market says, by 1470.00
```

## Using it

```python
from datetime import date

from pxinc import Line, Notice, Policy, plan, render_report

policy = Policy(
    decision_lead_days=30,
    contract_min_notice_days=90,
    material_amount=500.0,
)

notice = Notice(
    supplier_name="Harlington Cloud",
    lines=(
        Line(
            line_name="hosting",
            current_price=87_000.0,
            requested_increase_pct=9.0,
            contract_cap_pct=3.0,
            benchmark_increase_pct=3.5,
        ),
        Line(
            line_name="licence",
            current_price=1_000.0,
            requested_increase_pct=12.0,
            contract_cap_pct=3.0,
            benchmark_increase_pct=3.5,
        ),
    ),
    effective_date=date(2026, 12, 15),
    notice_days=60,
    received_date=date(2026, 10, 16),
    budgeted_spend=88_000.0,
)

book = plan([notice], policy, as_of=date(2026, 11, 1))

print(book.verdicts[0].outcome)          # Outcome.CHALLENGE
print(book.verdicts[0].enforceable_excess)  # the money above the contract
print(book.verdicts[0].arguable_excess)     # the money above the market
print(book.verdicts[0].decision_deadline)   # the date for deciding
print(book.worth_raising)                  # what to take to a negotiation
print(render_report(book))
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the worked example above
python3 check_pxinc_regressions.py # break each defect, check the tests notice
python3 check_pxinc_readme.py      # check the README quotes the demo
```

The regression checker is the one that matters. A passing test suite does
not prove the tool works: a test that cannot fail on the broken code is
not guarding anything. Every defect found while building this is listed
in `check_pxinc_regressions.py`, put back into the source one at a time,
and the suite is run. If the suite still passes, the defect is not guarded
and the guard has to be written before the project is finished.

There are 22 of them, and all 22 are guarded.
