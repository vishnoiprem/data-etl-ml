# IT Renewal True-Up

A tool that reads a book of software licences, works out which ones are
over-provisioned, and says what the business should do about each one
at renewal.

Businesses buy software on seat licences and renew them every year. The
renewal usually quotes the same number of seats the business bought last
year, whether or not the people are still there. The money is real and
it is paid at renewal: seats for people who left months ago, seats held
for teams that were reorganised away, two tools doing the same job, an
auto-renewal that fires before anyone noticed, and usage-based licences
billed on a peak rather than on a normal month.

This tool reads what the business already has — the licence agreements,
the assignment records, the identity directory and the product usage
logs — and says exactly which licences to cut, ramp or renegotiate, what
each of those is worth, and when the business has to decide.

## What it does

It takes a book of licences and the business's own assumptions, and for
each licence it works out:

- how many seats are paid for and nobody opens
- how many of those seats are held by people who have left
- whether two licences cover the same job and both are still in use
- whether the licence is up for renewal now, and if not, that its
  over-provisioning is still worth knowing
- the date the business has to tell the vendor it is not renewing
- what cutting, ramping and renegotiating it are each worth
- whether the vendor offers a ramp, and whether the contract offers a
  discount for committing early

It then writes a report a business reader can act on, and a block per
licence for whoever has to deal with that licence.

## The checks

**The seats a leaver is holding.** A seat assigned to somebody who has
left the business cannot be used by anybody, but the licence is still
billed for it. The rule applies to **people only**: a team is not a
person and a team does not leave, so a seat held by a team is never
counted here. A seat that was released has been given back, so it is
not a seat the business is paying for now.

**The seats nobody uses.** Assignment and usage are different measures
and both matter. Assignment tells you who could use the licence; usage
tells you who does. A seat assigned to somebody who is still here but
who never logged in is a seat the business is paying for and does not
need. Counting all assignments as used would hide the whole problem.

**The licence nobody opens.** Where the product logs show no active
seats at all, the licence is being paid for in full and used for
nothing. Where there is **no usage record at all**, the tool does not
say that — it says it does not know, because a licence nobody has
measured is not a licence nobody uses.

**The duplicated tool.** Two licences that do the same job in the same
department, and both still in use. This is a **flag and not a decision**,
because the tool cannot know whether two teams genuinely need two tools.
It carries no money, and it never changes the verdict.

**The peak.** Where the usage was measured in a peak period, the
business may be paying for a peak it does not have every month. That is
a renegotiation, not a cut.

**The licence billed on what it uses.** A true-up licence is not billed
for the seats the business holds; it is billed for the seats that were
actually used. That changes the money completely, so the tool reads
those two kinds of licence differently and says which is which.

On a licence billed for its seats, an idle seat is money the business
pays for and gets nothing for, so cutting it at the renewal saves real
money. On a licence billed on usage, the idle seat was never invoiced
and never will be, so there is nothing to save by giving it up. The
tool therefore counts a true-up licence's waste as zero, costs it at the
seats actually used, and does not tell the business to cut it — there
is no fixed seat count to bring down, and a vendor conversation about
one would not save a penny.

A seat held by somebody who has left is still untidy on a true-up
licence, and the tool still says so, but that finding carries no
figure, because no money is being paid for that seat.

The report says which basis each licence is on, on the licence's own
block, because the money beside it means something different on each:

```
    billed on        seats, the vendor bills for every seat the business holds
    billed on        usage, the vendor bills for the seats actually used
```

## What the tool decides

**How much a licence is over-provisioned.** The measure is the share of
the **licensed** seats that are actually in use. That is the share the
business is billed for and the share the renewal will be quoted for, so
it is the share the money is counted on. Where the licence is above the
business's line, it is not a licence with money in it: one spare seat on
a well-used tool is not worth the renewal conversation, and claiming it
would put every untidy licence on the report and teach the reader to
ignore the list.

**How much a licence with nothing assigned is worth.** Zero assigned
seats is not zero money. If the licence is still being billed, the
unused entitlement **is** the money, so the waste is counted against the
licensed seats and not against the assignments. A licence for twelve
seats where four are used is worth eight seats whatever the assignment
records say.

**Whether the business has to decide about this licence now.** A
licence whose term ends inside the renewal window is one the business
has to act on. A licence whose term runs on past it is **not a decision
to make now** — but its over-provisioning is still reported, because
hiding it until the renewal would lose the business the chance to give
the seats back in time. These are two different findings and the tool
keeps them apart.

**When the notice deadline is.** The deadline is counted back from the
**end of the term**, because the notice is what stops the term rolling
on. Counting it from the start of the term would give a date a year
early. Where the contract says nothing about notice there is no
deadline, and the tool prints no date rather than a made-up one.

**What each way out is worth.** Cutting to the seats the logs show in
use saves the difference. A **ramp**, where the vendor offers one, saves
half as much, because the business keeps paying for the seats it is
giving up for the first half of the ramp. The two are measured on the
same licence and the same seats, or the comparison means nothing.

**Whether there is a discount to count.** A discount that is not in the
contract is money that does not exist. Where the contract offers no
discount, the tool prints no discount figure.

**How much a licence is worth worrying about.** The band is cut on the
**money the business can save**, which is the same figure the row
prints. Banding on a usage rate would be the wrong thing to do: a rate
is a fraction by construction, so a licence that is ninety percent
unused is a bigger problem than one that is forty percent unused, but a
band cut on the rate would call the first one "low" and the second one
"high", and would be measuring how careless the business has been rather
than how much money is in it.

## The output

The report from `python3 scripts/run_demo.py`:

```
IT RENEWAL TRUE-UP

  10 licences on the book
  8 of them are up for renewal now
  3 of them should be cut, 1 ramped down, 1 renegotiated and 3 renewed as they are
  2 of them are not a decision yet
  the worst of them is critical
  18,984.00 is what the business would save by acting on the 8 licences up for renewal
  65,710.00 is what all 10 licences cost for the current term
  1 of them are billed on what they use, not on the seats they hold, so no money can be saved by giving up an unused seat on those
  what was found on them is: 1 seat_held_by_leaver, 4 seat_assigned_but_unused, 1 no_active_users, 2 possible_duplicate, 1 peak_billed
  the notice deadline on LIC-2002 has already gone by 78 days ago

WHAT NEEDS ATTENTION
  LIC-2003  8,400.00  critical  cut it  seat_assigned_but_unused
  LIC-2004  7,200.00  critical  cut it  no_active_users
  LIC-2005  3,000.00  high  cut it  possible_duplicate, seat_assigned_but_unused
  LIC-2006  2,430.00  medium  not a decision yet  possible_duplicate, seat_assigned_but_unused
  LIC-2007  1,872.00  medium  not a decision yet  seat_assigned_but_unused
  LIC-2002  384.00  low  ramp it down  seat_held_by_leaver
  LIC-2008  0.00  none  renegotiate it  peak_billed

WHAT TO DO
  LIC-2003
    Cut it.
      40 of the 60 seats on Deskline Tickets are paid for and nobody opens them. 30 of them are assigned to people who are still here but who did not use the product at all in 2025-11, and 10 were never assigned to anybody. The product logs show 20 active seats.
      WHAT TO DO        Release the 30 seats nobody used, do not renew the 10 seats that were never assigned, and reduce the renewal to the 20 seats that were actually in use.
  LIC-2004
    Cut it.
      Nobody used OldBoard Projects at all in 2025-11. The licence is still being paid for across all 25 seats.
      WHAT TO DO        Cancel OldBoard Projects at the renewal unless someone can say who it is for.
  LIC-2005
    Cut it.
      25 of the 45 seats on Chatty Business are paid for and nobody opens them. 25 of them are assigned to people who are still here but who did not use the product at all in 2025-11. The product logs show 20 active seats.
      WHAT TO DO        Release the 25 seats nobody used and reduce the renewal to the 20 seats that were actually in use.
      Chatty Business and TalkDesk Team do the same job in the same department, and both are still in use. The business is paying for both.
      WHAT TO DO        Ask whether Chatty Business and TalkDesk Team are both needed, and get a price for dropping one.
  LIC-2006
    Not a decision yet.
      18 of the 30 seats on TalkDesk Team are paid for and nobody opens them. 18 of them are assigned to people who are still here but who did not use the product at all in 2025-11. The product logs show 12 active seats.
      WHAT TO DO        Release the 18 seats nobody used and reduce the renewal to the 12 seats that were actually in use.
      TalkDesk Team and Chatty Business do the same job in the same department, and both are still in use. The business is paying for both.
      WHAT TO DO        Ask whether TalkDesk Team and Chatty Business are both needed, and get a price for dropping one.
  LIC-2007
    Not a decision yet.
      26 of the 40 seats on Spendwise Expenses are paid for and nobody opens them. 26 of them are assigned to people who are still here but who did not use the product at all in 2025-11. The product logs show 14 active seats.
      WHAT TO DO        Release the 26 seats nobody used and reduce the renewal to the 14 seats that were actually in use.
  LIC-2002
    Ramp it down.
      4 of the 80 seats on BuildCo Pipelines are held by people who have left the business (P-101, P-102). Nobody can use those seats, but the licence is billed for all of them.
      WHAT TO DO        Give back the 4 seats held by leavers before the renewal, and ask the vendor to invoice for 76 seats.
  LIC-2008
    Renegotiate it.
      The 20 active seats on PulseAPI Monitor were measured in a peak period. The licence is billed for 20 seats, so the business may be paying for a peak it does not have every month.
      WHAT TO DO        Ask the vendor how PulseAPI Monitor is billed in a normal month, and negotiate on the number of seats actually used.

WHAT THE FINDINGS MEAN
  seat_held_by_leaver          a seat is assigned to somebody who has left
  seat_assigned_but_unused     a seat is assigned but nobody used the product
  no_active_users              nobody used the product at all
  possible_duplicate           two licences do the same job and both are in use
  peak_billed                  the licence may be billed on a peak rather than a normal month

WHAT THE SEVERITIES MEAN
  critical     a lot of money is behind this licence
  high         a meaningful amount is behind this licence
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

And a block for each licence under the heading `THE LICENCES`, so whoever
has to deal with one does not have to find it in the list. This is
`LIC-2003`, the licence with the deadline coming up:

```
  LIC-2003
    product          Deskline Tickets
    vendor           Deskline
    billed on        seats, the vendor bills for every seat the business holds
    seats licensed   60
    seats in use     20
    held by leavers  0
    term ends        2026-07-31
    term cost        12,600.00
    saving if cut    8,400.00
    saving if ramped not available, the vendor does not offer a ramp
    saving if committed early not available, the contract offers no discount
    decide by        2026-07-01 (30 days from now)
    verdict          cut it
    finding             seat_assigned_but_unused
      40 of the 60 seats on Deskline Tickets are paid for and nobody opens them. 30 of them are assigned to people who are still here but who did not use the product at all in 2025-11, and 10 were never assigned to anybody. The product logs show 20 active seats.
      WHAT TO DO        Release the 30 seats nobody used, do not renew the 10 seats that were never assigned, and reduce the renewal to the 20 seats that were actually in use.
```

And this is `LIC-2008`, the licence billed on what it uses rather than on the
seats it holds. Nineteen of its twenty seats were open in the peak month,
but the vendor only ever invoices for the seats in use, so the one idle
seat is not money and the saving from cutting it is nothing:

```
  LIC-2008
    product          PulseAPI Monitor
    vendor           PulseAPI
    billed on        usage, the vendor bills for the seats actually used
    seats licensed   20
    seats in use     19
    held by leavers  0
    term ends        2026-07-27
    term cost        7,600.00
    saving if cut    0.00
    saving if ramped not available, the vendor does not offer a ramp
    saving if committed early 380.00
    decide by        2026-06-12 (11 days from now)
    verdict          renegotiate it
    finding             peak_billed
      The 19 active seats on PulseAPI Monitor were measured in a peak period. The licence is billed for 20 seats, so the business may be paying for a peak it does not have every month.
      WHAT TO DO        Ask the vendor how PulseAPI Monitor is billed in a normal month, and negotiate on the number of seats actually used.
```

The figures beside each licence and the headline reconcile: the eight
licences up for renewal carry 8,400.00, 7,200.00, 3,000.00, 384.00 and
nothing at all between them, which adds up to the 18,984.00 at the top.
The two licences that are not a decision yet — `LIC-2006` and `LIC-2007`
— are on the list of what was found, but they are not in that total,
because on them there is no decision to take today.

Three licences come out with nothing wrong with them at all: `LIC-2001`,
the source control licence every seat of which is held by somebody who
is here and who logs in, `LIC-2010`, the small forms licence, which is
used by everybody it is licensed for, and `LIC-2009`, the notes licence,
which has one spare seat and sits well above the business's line for an
under-used licence. All three are up for renewal, and all three are
renewed as they are.

`LIC-2008`, the licence billed on what it uses, is the fourth one with
nothing wrong with it. It has one seat nobody opened out of twenty, and
because the vendor bills for the seats in use rather than the seats the
business holds, that seat is not money. It appears in the list of what
was found only for its peak.

## What the findings mean

The report's key, under the heading `WHAT THE FINDINGS MEAN`:

```
  seat_held_by_leaver          a seat is assigned to somebody who has left
  seat_assigned_but_unused     a seat is assigned but nobody used the product
  no_active_users              nobody used the product at all
  possible_duplicate           two licences do the same job and both are in use
  peak_billed                  the licence may be billed on a peak rather than a normal month
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is behind this licence
  high         a meaningful amount is behind this licence
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_tru_regressions.py   # prove the tests guard the defects
python3 check_tru_readme.py        # prove the README quotes the demo
```

`check_tru_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks is
not a suite that noticed, so only a `FAILED` line counts. Every revert
is also run on its own, so two reverts that touch one number cannot mask
each other.

## The settings

The business's own assumptions live in `Policy` — the share of the
licensed seats that has to be in use for a licence to count as
under-used, the share of the licence a peak has to reach before the peak
is worth arguing about, the value bands the severity is cut at, how many
days ahead the renewal window reaches, how close a notice deadline has
to be to earn a line on the front page, and the date the review is done
as at. They are facts about the business, not about the law, and they are
the numbers the report is written against.

## Using it

```python
from tru import Book, assess, render_report

book = Book(
    licenses=licenses,
    assignments=assignments,
    people=people,
    usage=usage,
    contracts=contracts,
    policy=policy,
)
assessments = assess(book)
print(render_report(assessments, book.policy))
```

## Layout

```
src/tru/model.py     the licences, the assignments, the directory, the policy
src/tru/engine.py    the judgement: the findings, the money, the verdict
src/tru/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
