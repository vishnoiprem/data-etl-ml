# Sanctions Screening Exposure

A tool that screens a book of shipments against the restricted lists and
says what to do about each one.

The name on a shipment is weak evidence. Plenty of companies are called
something generic, and plenty of different companies are called the same
thing. What tells you whether a shipment is a problem is the name *and*
the registration number *and* the country, and — just as importantly —
which party on the shipment the match is on. A listed bank is a
different problem from a listed buyer.

The tool screens every shipment against the lists **as they stand today**,
not as they stood when the order was placed, because a name that was
clear last month is not clear this month.

## What it does

It takes a book of shipments and the restricted lists, and for each
shipment it works out:

- whether any party on it matches a listed party, and how strongly
- whether the match is on a party that can be swapped out
- whether the goods are exposed if the authority stops the shipment
- what the business should do about it

It then writes a report a compliance reader can act on, and a block per
shipment for whoever has to deal with that shipment.

## The checks

**The name.** Two names are compared word by word, with the words that
say nothing — "Company", "Limited", "Group", "Ltd" and the like —
dropped first. "Acme Company" and "Acme Company Ltd" are the same
company, and the tool knows that.

**The registration number.** A registration number is issued to one
company and no other. If the registration numbers match, it is the same
company. If they differ, it is *not* the listed party — but it still has
to be looked at, because a registration number that is wrong on the
paperwork is exactly the mistake the check exists to find. A shipment is
never silenced by an identifier mismatch; it is downgraded to something
that goes to a person.

**The country.** Two parties in the same country with the same name are
the same party.

**The role.** A match on the supplier, the consignee or the end user is
the authority's business and the shipment has to be held. A match on a
**carrier** or a **bank** is not: the business changes the party and the
goods move. The report says which it is.

**State ownership.** Whether a party is state-owned is a fact about the
party, not about its name. A state-owned business usually trades under a
name that appears on no list at all, so the tool cannot work it out from
a name and has to be told.

## What the tool decides

**Whether a shipment is held.** A match on the goods or their buyer is
held outright: no amount of money makes sending goods to a restricted
party right.

A match that is not certain is held only when holding it is worth it.
Holding costs the business the cost of clearing the shipment; not holding
costs whatever the goods are worth if the party turns out to be the
listed one after all. The first is certain and small, the second is
uncertain and large. So the shipment is held when the goods are worth
more than the work of finding out.

**What a shipment is worth at risk.** The exposure is what is lost if the
authority stops the shipment: the goods themselves, plus the penalty on
the deal. Being held does not make the goods safer — a shipment that is
let go to be looked at has not had its paperwork checked either, so the
goods are exposed the same way.

**What it costs to put right.** A shipment whose match is on a party that
can be swapped out is not stopped once the party has been changed. The
money at stake on such a shipment is the cost of finding another bank or
carrier, having the paperwork reissued and having the check done again —
not the value of the goods. The two figures are never added together.

## The output

The report from `python3 scripts/run_demo.py`:

```
SANCTIONS SCREENING EXPOSURE

  12 shipments screened
  5 of them cannot be shipped as they stand
  1 of them has to be checked before it moves
  the worst of them is critical
  2,392,020.00 is at risk if the shipments move and the authority stops them
  53,100.00 is what it would cost to clear the shipments that have to be held
  2,380.00 is what it would cost to put right the shipments that can move once a party has been changed
  the risks on the book are: 5 exact_match, 3 possible_match, 1 state_owned, 2 low_impact_role

WHAT NEEDS ATTENTION
  SH-2025-0411  1,147,500.00  critical  hold it  exact_match
  SH-2025-0388  567,000.00  critical  hold it  exact_match
  SH-2025-0472  357,750.00  high  hold it  exact_match
  SH-2025-0298  189,000.00  high  hold it  possible_match
  SH-2025-0501  128,250.00  medium  hold it  possible_match
  SH-2025-0558  2,520.00  low  check it before it moves  possible_match
  SH-2025-0402  1,800.00  low  clear to ship  exact_match, low_impact_role
  SH-2025-0455  0.00  low  clear to ship  state_owned
  SH-2025-0513  580.00  low  clear to ship  exact_match, low_impact_role

WHAT TO DO
  SH-2025-0411
    Do not ship this. The supplier is a listed party, and the goods will be taken and the deal penalised if they move.
  SH-2025-0388
    Do not ship this. The end_user is a listed party, and the goods will be taken and the deal penalised if they move.
  SH-2025-0472
    Do not ship this. The consignee is a listed party, and the goods will be taken and the deal penalised if they move.
  SH-2025-0298
    Hold this shipment. Check the registration number on Volkov Industrial Group's paperwork against the list entry Volkov Industrial Group. If the number on the paperwork is wrong, this shipment can move once the paperwork is reissued; if the number is right and the name on the list is wrong, the list entry has to be corrected instead. The shipment does not move until somebody has looked at it.
  SH-2025-0501
    Hold this shipment. Check the registration number on Northwind Shipping Agency's paperwork against the list entry Northwind Shipping. If the name on the paperwork is right and the number is wrong, this shipment can move once the paperwork is reissued; if the number is right and the name is wrong, it cannot move at all. The shipment does not move until somebody has looked at it.
  SH-2025-0558
    Check the registration number on Volkov Industrial's paperwork against the list entry Volkov Industrial Group. If the name on the paperwork is right and the number is wrong, this shipment can move once the paperwork is reissued; if the number is right and the name is wrong, it cannot move at all.
  SH-2025-0402
    Change the bank on this shipment. Eastgate Logistics is a listed party, and the authority will not let the payment go through it.
    Screening note for the file: the bank on this shipment is a listed party. The shipment itself does not have to be held.
  SH-2025-0455
    Find out who owns Caspian Petrochem and how the payment reaches them, before the shipment moves.
  SH-2025-0513
    Change the carrier on this shipment. Northwind Shipping is a listed party, and the authority will not let the payment go through it.
    Screening note for the file: the carrier on this shipment is a listed party. The shipment itself does not have to be held.
```

And a block for each shipment under the heading `THE SHIPMENTS`, so
whoever has to deal with one does not have to find it in the list:

```
  SH-2025-0411
    value            850,000.00
    ships on         2025-12-15
    match            exact
    matched party    Volkov Industrial
    party role       supplier
    listed as        Volkov Industrial Group
    at risk          1,147,500.00
    to clear it      25,500.00
    verdict          hold it
    risk                exact_match
      The supplier on this shipment, Volkov Industrial, is the listed party Volkov Industrial Group, matched on the name_and_registration. The authority will stop this shipment.
      WHAT TO DO        Do not ship this. The supplier is a listed party, and the goods will be taken and the deal penalised if they move.
```

## What the risks mean

The report's key, under the heading `WHAT THE RISKS MEAN`:

```
  exact_match                  a listed party was matched on the shipment
  strong_match                 a party on the shipment is very close to a listed name
  possible_match               a party may be a listed party but the evidence is not in
  state_owned                  a party on the shipment is state-owned
  low_impact_role              the match is on a party that can be replaced
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of value is behind this shipment
  high         a meaningful amount is behind this shipment
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_scr_regressions.py   # prove the tests guard the defects
python3 check_scr_readme.py        # prove the README quotes the demo
```

`check_scr_regressions.py` is the one that matters. It lists every defect
found while building this tool and applies each one to a copy of the
source, then requires that a test **failed**. A suite that breaks is not
a suite that noticed, so only a `FAILED` line counts. Every revert is
also run on its own, so two reverts that touch one number cannot mask
each other.

## The settings

The business's own assumptions live in `Policy` — the penalty rate, the
clearance cost rate and its floor, the goods' loss rate, the review cost
rate, the remediation rate, and the values the severity bands are cut
at. They are facts about the business, not about the law, and they are
the numbers the report is written against.

The clearance cost has a **floor** as well as a rate. Clearing a shipment
is storage, paperwork and legal advice: the work of doing it barely
changes with the size of the shipment, so a purely proportional cost
would say that a shipment worth a hundred pounds costs three pounds to
clear. The floor is what lets a shipment too small to be worth holding
be recognised as such.

## Using it

```python
from scr import Book, assess, render_report

book = Book(shipments=shipments, listed_parties=listed, policy=policy)
assessments = assess(book)
print(render_report(assessments, book.policy))
```

## Layout

```
src/scr/model.py     the shipments, the lists, and the business's policy
src/scr/engine.py    the judgement: matching, exposure, the verdict
src/scr/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
