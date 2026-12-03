# Construction Change Order Validator

A tool that reads a book of change orders against the contract they
sit on, works out what is wrong with each one, and says what the owner
should do about it.

A construction contract is a fixed price for a fixed piece of work.
When the owner decides it wants something different, the contractor
raises a change order and the money moves. That is normal, and it is
where money leaks.

The leaks are few and they repeat. The contractor applies a markup
higher than the contract allows, or applies it to a category the
contract does not cover at all. The change covers work the original
contract already paid for, so the owner is paying twice. The change was
never authorised in writing, so it is not payable at all. A lump sum
hides a rate that is materially above the contract's own rates. A
supplier has come in under the contract's rate and the saving has been
taken off the owner rather than shared. A change raised after the
contract was finished is a claim for extra money, not a change order,
and has to be settled on that footing.

This tool reads the change orders and the contract, and says which are
safe to approve, which are not, and what each one is worth.

## What it does

It takes the contract, the change orders raised on it, the payments
made against them, and the business's own assumptions, and for each
change order it works out:

- what is wrong with it
- whether it can be paid at all
- what the owner can recover on it
- what must not be paid on it
- what has to be settled as a claim rather than as a change order
- how much of it is worth worrying about

It then writes a report a project manager can act on, and a block per
change order for whoever has to deal with that one.

The money on a change order comes from four places, and keeping them
apart is the point of the tool:

- **recoverable** — money the owner has paid, or is about to pay, that
  it need not have
- **must not be paid** — money on a change order nobody authorised in
  writing. It is not a recovery: the owner was never going to pay it,
  so there is nothing to get back
- **settled as a claim** — money on a change raised after the contract
  was complete, or on work that was done without authorisation. The
  owner may well owe some or all of it, so it is neither a recovery nor
  money that must not be paid
- **already paid** — the overcharge on a change order that has been
  settled. It is neither recoverable nor owed; it is money that has
  already gone

One change order never appears twice on the book. The first three are
summed into the money at stake, and the fourth is deliberately outside
it.

## The checks

**The markup.** The contract says what markup may be added to each
kind of cost, and they are not the same. Labour is usually marked up
least, because the contractor's own people cost what they cost.
Equipment is marked up most, because the contractor is taking the risk
on the plant. A contract with one flat markup for everything is telling
the reader something the contract does not say, so the ceiling is
applied **by category**. A contract may mark up labour and material and
say nothing about subcontract, in which case a subcontract change
cannot carry any markup on it at all.

**The excess.** Where a line carries a markup above what the contract
allows, the money the owner can recover is the **difference** between
the rate applied and the rate allowed, on the cost base of the line.
It is not the whole markup: the whole markup includes the part the
contract does allow, and reporting that as recoverable overstates the
recovery by exactly the allowed portion.

**The duplicated scope.** The original scope is the yardstick. Where a
change order asks for the same work the contract already pays for, at
the contract's own rate or below, the owner is being asked to pay
twice. The match is on the significant words of the two descriptions
and it is exact: a loose match would call "balustrade to stair core
fixings replacement" the same work as "balustrade to stair core", and
those are not the same work.

**The authorisation.** A change with nobody's name against it is not
payable. The contractor's letter asking for the change is not an
authorisation: the owner has to have said yes, in writing.

**The contract it was raised on.** Every change order names the contract
it is raised on. One naming a different contract belongs to that
contract's book, with that contract's rates, that contract's markup and
that contract's scope. Reading it against this one would produce
findings about work that has nothing to do with this contract — and a
change order that happened to describe work this contract already pays
for would come out as a duplicate worth tens of thousands, which would
be a false statement about money. So a change order filed against
another contract is reported for what it is: a row on the wrong book,
with nothing priced and no money on it.

**The rates.** A change priced materially above the contract's own unit
rate is worth querying — but only where the difference is material. A
threshold cut on the *rate* would say the same thing about every line
on the book: a five per cent difference on a small line is nothing and
the same five per cent on a large one is a great deal. Where the
contract also sets a ceiling on the rate a negotiated change may reach,
breaching that ceiling is the stronger statement and the one reported.

**The saving.** Sometimes a change is cheaper than the contract's own
rate, because a supplier has come in under it. The contract shares that
saving with the owner through the markup. If the change carries less
markup than the contract allows, the saving has been kept back.

**The calendar.** A change raised after the contract was complete is
not a change order at all. It is a claim for extra money, and the
contract's change procedure does not cover it.

## What the tool decides

**Whether a change order can be paid at all.** This is a question
about paperwork and the calendar, not about price, and it is asked
before any of the money is worked out.

- **Already paid.** The money has gone. Whatever is wrong with it,
  nothing about it is still owed and nothing is still recoverable.
- **A claim.** The contract was finished before this was raised.
  This is asked before the status is looked at, because a claim the
  parties happen to be disputing is still a claim.
- **Not payable.** Nobody authorised it in writing, so it cannot be
  paid. Nothing is being paid on it, so there is no money to recover
  from the way it is priced: working out what the markup on it should
  have been would put a figure on the book for money that was never at
  risk.
- **A dispute.** The work has been done and nobody authorised it. The
  owner cannot now approve it as a change order, because the contract's
  change procedure was not followed. It is the contractor's claim for
  its cost.

**Which money it is.** This is the part that goes wrong most often. An
unauthorised change is not payable, but it is not a recovery either:
the owner has not paid it and must not, so there is nothing to get
back. A change that has already been paid is neither still owed nor
still recoverable. A change raised after completion is money the owner
may well owe, so it is not being withheld from anyone. The tool keeps
all four apart and says which is which.

**What makes money recoverable.** A recovery is money the owner can
still get back, and the owner can only get money back off a change it
could have paid for in the first place. That turns on
**authorisation**, and not on whether the parties happen to be
disputing the change:

- A dispute about the price of a change the owner **did** authorise is
  a genuine argument about money. The money on the change is
  recoverable, and it stays on the book as recoverable.
- A change nobody authorised is not one the contract pays for, however
  much the parties argue about it. The owner was never going to pay
  the excess on it, so there is nothing to get back. Where the work
  has been done, the money is the contractor's claim for its cost, and
  it has to be settled as one.

A dispute is not an authorisation. Treating a disputed change as though
it were payable would put money on the book that the owner can never
get back — and would call it a recovery, which is the one thing a
recovery is not.

**Whether a lump sum is a lump sum.** A lump sum carries no rate and
no markup to test, so the price checks have nothing to work on, and
treating one as though it had a rate would invent a rate nobody wrote
down. The duplicate-scope check is the one that applies to it, because
that is about the work rather than the price of it. A lump sum with no
lines and no rate at all has **no priced value**, and the report says
so rather than printing a zero, which would look like a change that
costs nothing.

**How much a change order is worth worrying about.** The band is cut
on the **money at stake**, not on a rate and not on the recoverable
money alone. This is worth being explicit about, because the markup
rate looks like the more obvious thing to band on and it is the wrong
one. A markup rate is a small percentage of the change by
construction — ten per cent of a change is ten per cent of the change,
whether the change is five thousand or five hundred thousand. Band on
the rate and every change order on the book comes out in the same band
and the band is measuring the contract's markup schedule rather than
the size of the problem. The money that must not be paid counts too:
an unauthorised change for a large sum has nothing to recover, because
the owner was never going to pay it, but it is very much worth
worrying about.

## The output

The report from `python3 scripts/run_demo.py`:

```
CONSTRUCTION CHANGE ORDER VALIDATOR

  10 change orders on the contract
  7 of them are authorised and payable
  1 of them have no written authorisation
  1 of them were raised after completion
  1 of them have already been paid
  1 of them are clean
  the worst of them is critical
  312,416.20 is what the owner can recover from the 10 change orders
  6,881.28 is what must not be paid on the 10 change orders
  41,664.00 is what has to be settled as a claim on the 10 change orders
  360,961.48 is what is at stake across the 10 change orders
  2,448.00 has already been over-charged and paid, and cannot be recovered
  the findings on the book are: 3 excess_markup, 2 duplicate_scope, 1 not_authorised, 1 above_ceiling, 1 after_completion, 1 saving_not_shared

WHAT NEEDS ATTENTION
  CO-003  268,250.00  critical  challenge the duplication  duplicate_scope
  CO-009  41,664.00  high  settle as a claim  after_completion
  CO-006  36,960.00  medium  challenge the duplication  duplicate_scope
  CO-004  6,881.28  low  get written authorisation  not_authorised
  CO-007  3,080.00  low  approve at the contract rate  above_ceiling
  CO-002  2,083.20  low  reject the excess markup  excess_markup
  CO-010  2,016.00  low  approve at the contract rate  saving_not_shared
  CO-008  27.00  low  reject the excess markup  excess_markup

WHAT TO DO
  CO-003
    Challenge the duplication.
      The contract already pays for Reinforced concrete slab to podium level at 145.00 per m2, and this change order asks for Reinforced concrete slab to podium level again. The owner would be paying for the same work twice, 268,250.00 of it.
      WHAT TO DO        Strike Reinforced concrete slab to podium level out of this change order, or price it at only what it adds to the work the contract already covers.
  CO-009
    Settle as a claim.
      The contract was completed on 2025-12-19 and this was raised on 2026-01-16, after the work was finished. A change raised after completion is a claim for extra money rather than a change order, and the contract's change procedure does not cover it.
      WHAT TO DO        Settle this as a claim, outside the change order procedure, and do not approve it as a change order.
  CO-006
    Challenge the duplication.
      The contract already pays for Mosaic tiling to lobby floor at 88.00 per m2, and this lump sum asks for Mosaic tiling to lobby floor again. The owner would be paying for the same work twice, 36,960.00 of it.
      WHAT TO DO        Settle this lump sum at only what it adds to the work the contract already covers, and do not pay the duplicated part.
  CO-004
    Get written authorisation.
      Nobody has authorised this change in writing. The contract only pays for changes the owner has authorised, so this one is not payable as it stands. Nothing is being paid on it, so there is no money to recover from the way it is priced.
      WHAT TO DO        Get the owner's written authorisation on this change order before any money moves, or do not pay it. Once it is authorised, check it against the contract's rates and markup before it is approved.
  CO-007
    Approve at the contract rate.
      The line for Balustrade to stair core is negotiated at 385.00 per unit. The contract says a negotiated rate may not be more than 110.0% above the contract's own rate of 210.00, which is 231.00. The part above that is 3,080.00.
      WHAT TO DO        Price the line at no more than 231.00 per unit, or get the owner's agreement to the higher rate in writing before it is approved.
  CO-002
    Reject the excess markup.
      The line for Structural steel erection overtime is labour work and carries a markup of 15.0%. The contract allows 8.0% on labour, so the markup is 2,083.20 above what the contract allows, on 29,760.00 of work.
      WHAT TO DO        Approve the work at 29,760.00 plus the 8.0% the contract allows. 2,083.20 of the markup can be taken off.
  CO-010
    Approve at the contract rate.
      The line for Structural steel frame to level 4 is priced at 4,150.00 per unit where the contract pays 4,850.00, a saving of 16,800.00. The contract shares that saving with the owner through the 12.0% markup, but this line carries only 0.0%, so 2,016.00 of the saving has been kept back.
      WHAT TO DO        Add the 12.0% the contract allows to the reduced rate, so the owner takes its share of the saving of 2,016.00.
  CO-008
    Reject the excess markup.
      The line for Protective sheeting to stair core is material work and carries a markup of 15.0%. The contract allows 12.0% on material, so the markup is 27.00 above what the contract allows, on 900.00 of work.
      WHAT TO DO        Approve the work at 900.00 plus the 12.0% the contract allows. 27.00 of the markup can be taken off.
```

And a block for each change order under the heading `THE CHANGE ORDERS`,
so whoever has to deal with one does not have to find it in the list.
The change order that comes out clean is `CO-001`: the markup is the
contract's own, the work is not in the original scope, and nothing is
at stake at all. `CO-005` has already been paid, so it is not in the
list above — the money has gone and there is no decision left to make
about it — but its overcharge is still shown in its own block.

```
  CO-003
    description      Reinforced concrete slab to podium level
    category         material
    status           approved
    submitted on     2025-05-09
    authorised by    R. Ellery, Project Director
    priced as        rates
    findings         1
    can be paid      payable
    recoverable      268,250.00
    must not be paid 0.00
    settled as claim 0.00
    at stake         268,250.00
    verdict          challenge the duplication
    finding            duplicate_scope
      The contract already pays for Reinforced concrete slab to podium level at 145.00 per m2, and this change order asks for Reinforced concrete slab to podium level again. The owner would be paying for the same work twice, 268,250.00 of it.
      WHAT TO DO        Strike Reinforced concrete slab to podium level out of this change order, or price it at only what it adds to the work the contract already covers.
```

## What the findings mean

The report's key, under the heading `WHAT THE FINDINGS MEAN`:

```
  excess_markup                the markup on the change is above what the contract allows
  duplicate_scope              the change repeats scope the contract already pays for
  not_authorised               no owner has authorised the change in writing, so it is not payable
  above_contract_rate          the change is priced above the contract's own unit rates
  above_ceiling                the negotiated rate is above the ceiling the contract allows
  saving_not_shared            a saving below the contract's rate was kept by the contractor
  after_completion             the change was raised after the contract was complete
  executed_unauthorised        the work was done before the change was authorised
  wrong_contract               the change order names a different contract
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is at stake on this change order
  high         a meaningful amount is at stake
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_cho_regressions.py   # prove the tests guard the defects
python3 check_cho_readme.py        # prove the README quotes the demo
```

`check_cho_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The defects

Twenty-five defects were found while building this tool. Each one is
listed in `check_cho_regressions.py` with the test that catches it, and
the checker applies each one to a copy of the source and requires that
the test **failed**. Two of them are worth naming here, because they
are the kind a reader would never expect to find:

- an unauthorised change was booked as **recoverable money** whenever
  the parties happened to be disputing it. A dispute is not an
  authorisation: the contract does not pay for a change nobody signed,
  so the owner was never going to pay the excess and there was nothing
  to get back.
- a change order naming **another contract** was priced against this
  one, so a change that happened to describe work this contract already
  paid for came out as a duplicate worth tens of thousands — a false
  statement about money, on work that had nothing to do with this
  contract.

## The settings

The business's own assumptions live in `Policy` — the values the
severity bands are cut at, the size of a rate difference that is worth
querying, the ceiling the contract puts on a negotiated rate, and the
date the review is done as at. They are facts about the business and
about the contract, and they are the numbers the report is written
against.

## Using it

```python
from cho import Book, assess, render_report

book = Book(contract=contract, change_orders=change_orders, payments=payments)
assessments = assess(book)
print(render_report(assessments, book.policy))
```

## Layout

```
src/cho/model.py     the contract, the change orders, the payments, the policy
src/cho/engine.py    the judgement: the findings, the money, the verdict
src/cho/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
