# Contract Renewal Watch

Every business buys things on a contract: a supplier, a landlord, a software
house, a telecoms provider. Almost every one of those contracts renews
automatically unless somebody says otherwise, and almost every one of them
gets more expensive at renewal.

The money leaks out quietly:

- The **notice deadline** passes and the contract renews itself at a higher
  price. Nobody decided to pay more; nobody decided anything.
- The supplier's **increase at renewal** is larger than the increase in the
  market, so accepting it means paying above what the same thing costs
  elsewhere.
- The contract renews **early**, before the buyer had a chance to look at it,
  and the notice window is shorter than the amount of time it takes to get a
  decision made.

So the job is to work out, for each contract: **when has to be decided, by
when, what will it cost if nothing is done, and what should the buyer be
arguing for.**

This project does that.

## The four questions

1. **When has to be decided.** The notice deadline is the renewal date less
   the notice period. A contract with no notice period renews whatever
   happens, so the last day to do anything is the day it renews.
2. **What happens if nothing is done.** The supplier's increase at renewal,
   applied to the current cost. This is the number the whole exercise is
   about, because it is the number that gets paid without anybody deciding to
   pay it.
3. **What the buyer should be arguing for.** The market price for the same
   service. Where there is no market price, the increase the market would
   have given, and never a target worse than the renewal price.
4. **What to do.** From those three: the deadline, the money, and whether the
   contract can be left in time.

## The one thing that has to be kept straight

**A passed notice deadline does not mean the contract has renewed.** It means
the notice window has closed and the price is committed. The contract renews
on its renewal date, which may be weeks away. The only thing left to do
about a contract in that state is to argue about the *next* term.

This is why the money above the market is reported as two figures and not
one:

- **still winnable** — on the contracts whose notice window is still open, and
  which a phone call could still take back
- **already committed** — on the contracts whose notice window has closed.
  This money is gone. It is shown so that the next term can be negotiated
  from a known starting point, and not so that it can be added to the money
  that can still be saved.

Adding the two together would tell the buyer they can save money that has
already been spent.

## Running it

```
make test         # the tests
make demo         # a book of twelve contracts coming up for renewal
make regressions  # break the code on purpose and check the tests notice
make readme       # check this README quotes the demo's own output
```

## What it looks like

The summary, the watchlist and the verdict:

```
==============================================================================
  THE RENEWAL WATCH
==============================================================================

  As at 30 Nov 2026

  THE NUMBERS
----------------------------------------------------------------------------
  Contracts coming up                               12
  Need deciding soon                                 8
  The extra a year, if nothing is done       24,909.00

  Above the market, and still winnable       42,775.00
  Above the market, and already committed      8,830.00

  THE VERDICT
----------------------------------------------------------------------------
    Marchmont Contracts, Whitlock Fixings, Kestrel Freight, Corrigan
    Engineering have committed to a new price without a decision being made.
    Redfern Hardware, Harbour Metals, Dunmore Vets, Northgate Timber are due
    within a month. Between them, they cost 24,909.00 a year more than they do
    now if nothing is done.
```

The watchlist — every contract, when it has to be decided, and what to argue
for:

```
==============================================================================
  THE WATCHLIST
==============================================================================

  As at 30 Nov 2026

  WHAT TO DO
----------------------------------------------------------------------------
  SUPPLIER              DEADLINE      DAYS        NOW   AT RENEWAL   ARGUE FOR
  ----------------------------------------------------------------------------
  Marchmont Contracts   16 Nov 2026 passed  48,000.00    51,840.00   46,000.00
  Whitlock Fixings      08 Nov 2026 passed  21,500.00    22,790.00   19,800.00
  Kestrel Freight       20 Nov 2026 passed  14,200.00    14,768.00   14,768.00
  Redfern Hardware      01 Dec 2026      1  96,000.00   107,520.00   74,000.00
  Harbour Metals        16 Dec 2026     16  38,000.00    40,660.00   36,000.00
  Corrigan Engineering  02 Oct 2026 passed  27,500.00    28,875.00   28,875.00
  Pelham Textiles       01 Jan 2027     32   3,200.00     3,360.00    3,360.00
  Elm Street Glass      15 Feb 2027     77   8,900.00     9,167.00    8,500.00
  Dunmore Vets          30 Nov 2026      0   6,400.00     6,528.00    6,200.00
  Northgate Timber      03 Dec 2026      3  52,000.00    54,600.00   51,000.00
  Bexley Foundry        02 Mar 2027     92   7,400.00     7,696.00    7,696.00
  Marchmont Facilities  01 Jan 2027     32   4,100.00     4,305.00    4,305.00

  ----------------------------------------------------------------------------
  THE EXTRA A YEAR, IF NOTHING IS DONE                     24,909.00
```

And the reasons behind one contract:

```
  PRICE COMMITTED
----------------------------------------------------------------------------
    Marchmont Contracts - delivery and haulage
      - the notice deadline passed on 16 Nov 2026, 14 days ago, so the price
      is already committed
      - it renews at 8.0% more, which is 3,840.00 a year
      - which is 5,840.00 above the market price of 46,000.00
      - it takes 30 days to move to another supplier and there is no time left
      to do it in
```

## The actions

| Action | What it means |
|---|---|
| `price committed` | The notice window has closed. The price is set. The only thing left is to argue about the next term. |
| `renegotiate` | The contract can be left, but not to no effect: it is above the market, it cannot be left at all, or there is not enough time to move to another supplier. The price is the only thing left to argue about. |
| `decide now` | Due within a month, and nothing else wrong with it. |
| `monitor` | Nothing to do yet. |
| `note` | Below the value worth spending a meeting on. |

The order matters. A contract that cannot be left is a contract to be
renegotiated whatever else is true of it, and a contract whose notice window
has closed is one whose price is already committed. The money decides how much
effort goes into it.

## Using it

```python
from datetime import date
from decimal import Decimal

from renewal import Contract, RenewalPolicy, watch

policy = RenewalPolicy(
    target_decision_days=60,        # decide this long before the renewal
    acceptable_over_market=Decimal("0.05"),  # the increase worth arguing over
    walk_away_increase=Decimal("0.15"),      # the increase worth walking away over
    minimum_value=Decimal("5000.00"),        # the smallest contract worth a meeting
)

the_watch = watch(
    [
        Contract(
            supplier="Marchmont Contracts",
            service="delivery and haulage",
            current_annual_cost=Decimal("48000.00"),
            renews_on=date(2027, 1, 15),
            notice_days=60,
            expected_increase=Decimal("0.08"),
            market_price=Decimal("46000.00"),
            switching_days=30,
            service_score=88.0,
        ),
    ],
    policy=policy,
    as_of=date(2026, 11, 30),
)

for assessment in the_watch.contracts:
    print(assessment.supplier, assessment.action, assessment.urgency.days_to_deadline)
```

## The layout

```
src/renewal/
  model.py     Contract, RenewalPolicy, Urgency, RenewalAssessment, RenewalWatch
  engine.py    assess() for one contract, watch() for the whole book
  report.py    render_summary, render_watch, render_actions, render_detail
scripts/
  run_demo.py  the book of twelve contracts
tests/
  test_renewal_engine.py  the arithmetic and the decisions
  test_renewal_report.py  what the reports say, and how wide they are
```

## How it was checked

A passing test suite does not prove a project works. Two things are checked
here beyond the tests passing:

**`check_renewal_regressions.py`** breaks the code on purpose, once for each
defect that was found while building this, and checks the suite fails. Every
defect listed below is a real mistake that was made, found by running the
thing and reading the output, and fixed. A defect the suite still passes is
not guarded by anything.

```
23 of 23 defects are guarded by a test
every defect found while building this is guarded by a test
```

The defects it guards, and what each one was:

| Defect | What was wrong |
|---|---|
| the notice deadline ignores the notice period | the deadline was the renewal date, so no notice period ever mattered |
| a passed deadline is not marked as overdue | nothing said a deadline had gone by |
| the days late are counted as a negative number | a deadline still in the future was counted as days already missed |
| the increase is not applied to the current cost | the renewal cost was the current cost |
| the market gap is measured against the current cost | the gap ignored the increase, so it was not the gap that would be paid |
| the target to argue for is worse than the renewal price | the buyer was told to argue for a worse deal than the one on the table |
| a contract past its deadline is not marked as committed | it was still being treated as live |
| a contract that cannot be left is not to be renegotiated | the only lever was ignored |
| a contract that cannot be switched in time is not to be renegotiated | the choice was treated as available when it was not |
| a small contract is still worth a meeting | no value threshold |
| a contract above the market is not to be renegotiated | the money did not drive the decision |
| a contract due soon is not to be decided now | no urgency |
| the number of days left is printed as a negative number | "-14 days to do it in" |
| the reason for a passed deadline does not say the price is committed | the reason did not match the finding |
| the money still winnable includes the money already committed | money that could not be saved was counted as savable |
| the money already committed is counted with the money still winnable | the two totals added up to one wrong number |
| the watchlist carries the same title as the summary | two reports looked like one |
| the watchlist table is wider than the page | four characters over |
| a detail line is wider than the page | the page width was not checked |
| the urgent list takes in contracts that are not due for months | everything looked urgent |
| the extra a year is counted over the surviving list only | a total was computed from a subset of the book |
| one day is said as one days | "1 days away" |
| no time left is said as zero days | "0 days to do it in" |

Two of these are worth dwelling on. The *target to argue for* was telling the
buyer to negotiate towards a figure worse than the one the supplier had
already offered — a target above the price on the table is not a target, it
is a worse deal dressed up as a position to negotiate from. And the two
money totals were the same kind of mistake: each looked right on the page,
and each was a different quantity from the one it was standing in for. The
serious defects in this project were not wrong-looking numbers. They were
right-looking numbers that were measuring something else.

**`check_renewal_readme.py`** runs the demo and checks that every block of
output quoted above is exactly what it prints. A README with made-up numbers
in it is worse than no README.

```
checked 4 block(s) in the README
every output block in the README is what the demo prints
```

## What this does not do

- It does not find the market price. It takes the buyer's own benchmark,
  from a quote or a competitor's price list, and works with what it is given.
- It does not send anything to a supplier. It works out what to argue for
  and why; the arguing is somebody else's job.
- It does not model the service score in the decision. The score is carried
  on the contract and shown nowhere, because a number that is collected and
  then ignored is worse than one that is not collected.
- It does not know which contracts the buyer cares about. Every contract in
  the book is assessed, and the ones below the value threshold are noted
  rather than dropped, because the threshold is the buyer's and not the
  tool's.
