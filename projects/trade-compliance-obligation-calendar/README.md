# Trade Compliance Obligation Calendar

A calendar of the trade compliance obligations a business carries, and
what to do about each one.

An importer does not file one document a year. It files deferred duty
statements every month, bonded returns when goods come out of the
bond, drawback claims when it exports what it imported, quota returns
at the end of a period, origin declarations on every shipment, and
licence renewals when the licences run out. Each has a date, and each
has a consequence if the date is missed: the duty is charged
automatically, security is demanded, the claim is lost, a penalty is
charged, the admission is withdrawn.

Most of them are tracked in a spreadsheet, in a calendar, or in the
head of whoever does the job. The tool takes the list and says which
ones have been missed, what each one now costs, and what has to
happen.

## What it does

Takes a book of obligations, each with a due date and a consequence if
it is missed, and produces one page that says:

- what is overdue, and how much money is at stake on each one;
- what the delay has already cost;
- what falls due inside the lead time;
- what has to be done about each one, in a sentence someone can act
  on;
- what has been completed, and what was completed late.

## The checks

**Only a missed obligation has money at stake.** An obligation that
is still to do is not at risk: it has time to be done. One that has
been met, or that does not apply, has nothing at stake at all.
Putting the whole book's value on one headline number made an
obligation that was due in a month look as though money had been lost.
The value that is coming is reported separately, as scheduled value.

**The cost of the delay is per obligation, not a share of what is at
stake.** A deferment statement that has been missed does not accrue a
percentage of the duty every day. It accrues a storage charge, or an
interest rate, or a flat penalty, and those are different numbers for
different obligations. A policy-wide rate applied to the money at
stake would be a figure nobody could stand behind. So each obligation
carries its own daily cost, and the delay stops when the work is done.

**The difference between an obligation that was missed and one that was
done late.** An obligation that was done late cost what it cost, and
there is nothing more outstanding beyond the next one. An obligation
that was not done at all has the whole of what it was worth still at
stake, and the delay keeps running.

**The resolution comes from the consequence, not from the date.** A
claim that has not yet fallen due still has to be filed: the claim
does not stop needing filing because it has not gone past its date.
The urgency is carried by how close it is, not by the answer
changing. A tool that says "nothing to do" about a drawback claim due
in three days has told the reader to lose the claim.

**The band is cut on the money at stake, not on the size of the
obligation.** A routine monthly return with nothing at stake is not a
problem. A small obligation that would cost the business its duty
deferment is.

**The worst of the overdue ones is the worst thing on the calendar.**
A future obligation has time to be done and cannot be the worst thing
on the list.

## What the tool decides

| the question | the answer |
|---|---|
| has this obligation been missed? | past its due date, and not done |
| how much is at stake? | the obligation's value, plus the cost of the delay so far |
| what has the delay cost? | the obligation's own daily cost, by the day |
| what has to be done? | the consequence decides: pay the duty, provide security, file the claim, renew the admission |
| how bad is it? | the money at stake, against the policy's bands |
| is it due soon? | inside the lead time, and not already late |
| was it done late? | completed after its due date |

## The output

```
TRADE COMPLIANCE OBLIGATION CALENDAR

  10 obligations on the book
  2 of them have been met
  1 of them do not apply
  7 of them are still to do
  3 of them are overdue
  2 of them fall due within 14 days
  the worst of the overdue ones is critical
  106,535.00 is at stake on the overdue ones
  5,835.00 of cost has run up while the overdue ones sat there
  2,250.00 is what it costs to put the 3 overdue ones right
  105,150.00 is scheduled to fall due on the ones that are still to do

WHAT IS OVERDUE
  the figures are the money at risk on each obligation
  DEF-2026-02  65,580.00  critical  34 days  pay the duty  automatic_duty
  BND-4471  35,825.00  high  11 days  provide security  demand_for_security
  QTA-2025-19  5,130.00  medium  31 days  complete the obligation  penalty

WHAT FALLS DUE SOON
  DBK-2025-Q4  today  18,750.00  drawback claim
  TAD-0092  in 10 days  12,400.00  temporary admission

WHAT TO DO
  DEF-2026-02
    The obligation DEF-2026-02 was due on 2026-02-25 and has not been done, 34 days after it was due. If it is not done, the duty is charged automatically. What is at stake is 65,580.00, which is 61,500.00 of duty plus 4,080.00 of cost that has run up while it sat there. Pay the duty on the deferment account: putting it right costs 750.00.
  BND-4471
    The obligation BND-4471 was due on 2026-03-20 and has not been done, 11 days after it was due. If it is not done, security is demanded. What is at stake is 35,825.00, which is 35,000.00 of duty plus 825.00 of cost that has run up while it sat there. Provide the security: putting it right costs 750.00.
  QTA-2025-19
    The obligation QTA-2025-19 was due on 2026-02-28 and has not been done, 31 days after it was due. If it is not done, a penalty is charged. What is at stake is 5,130.00, which is 4,200.00 of duty plus 930.00 of cost that has run up while it sat there. Complete the obligation: putting it right costs 750.00.
  DBK-2025-Q4
    The obligation DBK-2025-Q4 falls due today, on 2026-03-31. File the claim, before the window closes.
  TAD-0092
    The obligation TAD-0092 falls due on 2026-04-10, in 10 days. Renew the admission: it is worth starting it rather than leaving it to the week before.

WHAT HAS BEEN DONE
  DBK-2025-Q1  2025-08-14
    The obligation DBK-2025-Q1 was due on 2025-07-31 and was done on 2025-08-14, 14 days late. It is done, so there is nothing outstanding, but it was late and that is worth knowing before the next one comes round.
  DEF-2026-03  2026-03-20
    The obligation DEF-2026-03 was due on 2026-03-25 and was done on time. There is nothing to do.

WHAT WAS DONE LATE
  DBK-2025-Q1  14 days  2025-08-14

WHAT DOES NOT APPLY
  ORG-8840
    The obligation ORG-8840 does not apply to this business, so there is nothing to do on it.

WHAT IS COMING
  DEF-2026-04  in 25 days  52,000.00  pay the duty
  LIC-2201  in 123 days  22,000.00  renew the admission

WHAT THE RESOLUTIONS MEAN
  nothing_to_do            the obligation is done or does not apply
  complete_the_obligation  the obligation has to be completed
  file_a_claim             the claim has to be filed to keep it
  renew_the_admission      the admission has to be renewed
  pay_the_duty             the duty has to be paid
  provide_security         security has to be provided

WHAT THE SEVERITIES MEAN
  critical     a great deal is at stake
  high         a meaningful amount is at stake
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

Every obligation on the book then gets its own block, so that the
figures behind the summary can be checked:

```
THE OBLIGATIONS

  DEF-2026-02
    kind           deferred_duty
    due on         2026-02-25
    frequency      monthly
    completed on   not done
    status         open
    days overdue   34
    days to due    34 days ago
    value          61,500.00
    at risk        65,580.00
    cost so far    4,080.00
    to put right   750.00
    consequence    the duty is charged automatically
    verdict        pay the duty
```

## What the resolutions mean

| resolution | what it means |
|---|---|
| `nothing_to_do` | the obligation is done or does not apply |
| `complete_the_obligation` | the obligation has to be completed |
| `file_a_claim` | the claim has to be filed to keep it |
| `renew_the_admission` | the admission has to be renewed |
| `pay_the_duty` | the duty has to be paid |
| `provide_security` | security has to be provided |

## What the severities mean

| severity | what it means |
|---|---|
| `critical` | a great deal is at stake |
| `high` | a meaningful amount is at stake |
| `medium` | worth working towards |
| `low` | worth knowing, not worth the work |
| `none` | nothing here is wrong |

## Using it

```python
from datetime import date

from tco import (
    Consequence,
    Frequency,
    Obligation,
    ObligationKind,
    Policy,
    Status,
    assess,
    render_report,
)

policy = Policy(as_at=date(2026, 3, 31), lead_days=14, remedy_cost=750.0)

book = (
    Obligation(
        reference="DEF-2026-02",
        kind=ObligationKind.DEFERRED_DUTY,
        due_on=date(2026, 2, 25),
        frequency=Frequency.MONTHLY,
        consequence=Consequence.AUTOMATIC_DUTY,
        amount_at_risk=61_500.0,
        daily_cost=120.0,
        status=Status.OPEN,
    ),
)

print(render_report(assess(book, policy), policy))
```

The policy carries the settings the business decides on: the date the
book is read as at, how far ahead to look, what it costs to put a
missed obligation right, and the money at which a miss becomes
critical, high, medium or low.

## Running the checks

```
make test        # the test suite
make demo        # the demo, which is what the README quotes
make regressions # prove the tests guard every defect found
make readme      # prove the README quotes the demo
```

The regression checker is the one that matters. It takes each defect
found while the tool was being built, puts it back, and checks that a
test fails on it. A suite that passes proves nothing unless it fails
when the defect is there.

## The layout

```
src/tco/
├── model.py    the obligations, the policy, and what the tool works out
├── engine.py   the judgement: what is late, what it costs, what to do
└── report.py   what the reader sees
```
