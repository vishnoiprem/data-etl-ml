# Marketplace Settlement Clawback

A tool that reads a marketplace's settlement book, works out which
settlement lines leak money, and says what the platform should do about
each one.

A marketplace earns commission on every sale, holds seller funds until
a payout window opens, and collects payment-processing fees from the
buyer. Somewhere in that chain money goes missing: commission charged
at the wrong tier, a fee kept on a sale that was refunded or never
happened, a payout held past the deadline, a refund the platform never
clawed back.

The money is already in the platform's hands. That is what makes this a
different problem from chasing a debtor. The platform is not asking
somebody else for money; it is working out what it already has and
never collected -- or took and should not have.

The hard part is not finding the money. It is knowing what to do about
each piece of it, because the right answer is different for each one. A
commission the platform earned and never charged should be clawed back
off the seller's next payout. A commission the platform over-charged
should be credited back, and crediting costs nothing. A debit with no
order behind it might be the platform's own mistake, so it must be
looked at before anybody's money is touched. And some of it is not
worth recovering at all, because recovering it costs more than it is
worth.

This tool works out which settlement lines leak money, what the best
recovery route is for each leak, what that route costs, and files it.

## What it does

It takes the marketplace's sellers, its orders, the settlement lines
posted in one period, and its own assumptions, and for every settlement
line it works out:

- what the platform should have charged, and what it did charge
- whether a commission was earned and never charged at all
- which commission band the seller was in, and whether that band was
  worked out on the right money
- whether the fee or the commission was charged on the gross rather
  than on what the order actually settled for
- whether a refund was clawed back to the seller, in full, in part, or
  not at all
- whether a late payout earned a late-payout fee, and whether a fee
  was charged that had no right behind it
- what the leak is worth, who the money belongs to, and which of the
  six recovery routes is the right one
- what recovering it costs, and whether it is worth doing at all

It then writes a report a finance manager can act on, and a block per
leak for whoever has to deal with that leak.

## The checks

**Which commission band the seller is in.** The band is worked out on
the seller's **settled revenue in the period**, and nowhere else. A
refunded order settled for nothing, so it does not count; a cancelled
order never settled at all, so it does not count; a part-refunded order
counts for what it settled for and not for its gross. This matters
more than it looks. Counting a refunded order's gross would push the
seller into a cheaper band, and the platform -- which charges
commission at the band -- would then under-charge itself on every
other order in the period. The demo's `SL-0002` is exactly this: the
seller's real revenue is 11,600.00, which is the 12% band, but a
20,000.00 refund made the seller look like 31,600.00 and the 9% band,
and the platform charged 9%.

**The band floor is inclusive.** A seller whose settled revenue is
exactly 10,000.00 has reached the 12% band. The threshold is the
bottom of the band, not a fence outside it, so a seller one cent over
is in the same band and a seller exactly on it is in that band too.
The schedule does not have to be given in any particular order: the
best floor that fits wins.

**The commission is charged on the net, not the gross.** A part-refunded
order did not settle for the gross, so a commission on the gross
over-charges the seller by the refund times the rate. The same goes
for the processing fee.

**A refunded order owes no commission at all.** Commission charged on a
sale that was given back is money the platform took on a sale it gave
away, and it goes back to the seller.

**A refunded order owes no processing fee either.** The platform
charges the buyer a processing fee and charges it on to the seller's
settlement. When the order is refunded the buyer gets the fee back, so
the platform has to credit the fee to the seller again -- which it does
by posting a **clawback** against the seller's next payout. If it never
does that, the platform is out the fee: it gave the buyer the money and
never took it off the seller. If it claws back more than it charged,
it has taken money it had no claim to, and the seller is owed that.

**A refund with no fee behind it has nothing to claw back.** A rule
that fired there would be raising a clawback against a seller for money
the platform never took. A seller who has already been credited the
refund is not clawed back again either, because taking the money back
twice is worse than not taking it.

**A cancelled order is not a refund.** A cancelled order never happened
at all: nothing was charged and then given back, so there is no refund
to claw back and no money the buyer got back. It is not a refund with
different wording round it -- it is a different thing, and the report
has to say which one it is. A platform that collects a processing fee
on a sale that never happened and keeps it is sitting on the money: the
fee came out of the seller's settlement for a sale that was never made,
and nothing was ever credited back. The demo's `SL-0026` is exactly
this -- a fee of 108.30 collected on `ORD-1019`, a cancelled order, and
never credited to the seller.

**The late-payout fee is charged on the billable days.** The payout is
due on the order date plus the platform's own payout delay. The grace
period is the platform's own allowance, and the fee is charged on the
days past it -- ten billable days for a payout twelve days late, not
twelve. The row prints the days late and the billable days, because a
fee the reader cannot check is a fee the reader cannot believe.

**The platform may not charge for its own delay.** A payout that is
late because the platform put a risk hold on it is the platform's own
fault. The platform may not charge the seller a late-payout fee for it,
and it does not earn one either.

**An orphan debit is investigated, not clawed back.** A debit with no
order behind it may be the platform's own error -- a line posted
against the wrong reference, a payout run twice -- and clawing it back
off a seller on the strength of a line that may be the platform's own
mistake would make the platform's mistake the seller's problem. It is
also the only leak whose direction is *nobody knows yet*.

**One period at a time.** A line from a period that closed last
quarter is not in the book, and neither is an order from another
period. Counting it would put money in the report that the platform
cannot claw back and would say so wrongly.

**The same book gives the same answers.** Every rule is written to be
order-independent: the band is a sum, the tier reassessment sorts by
date and then by id, and "which of the two duplicate fees is the
duplicate" is decided by when it posted and what it is called, not by
the order the book happened to arrive in.

## What the tool decides

**One yardstick: the gross leak.** The figure a row prints, the figure
the severity band is cut on, and the figure the headline adds up are
all the **gross leak** -- the money that is wrong. The net, after what
it costs to recover, is a separate line and is never the band. This is
worth being explicit about, because the net looks like the more
obvious thing to band on and it is the wrong one. A leak worth 210.00
that costs 60.00 to claw back nets 150.00 and reads as a medium leak
when it is really a high one, because 210.00 is what the platform is
out.

**Which way the money is going.** A leak is not "money owed". It is
money that is wrong, and the sign is not the sign of the money. A tier
mistake can leave the platform out of pocket -- it under-charged -- or
the seller out of pocket -- it over-charged -- and the two want
opposite treatments. One is a clawback; the other is a credit. The
report says which way it goes, and the headline counts the money owed
to sellers separately from the money the platform is owed.

**Which of the six routes.** The route decides what it costs to
recover the money:

- **clawback** -- take it off the seller's next payout. Costs what a
  clawback costs.
- **credit** -- credit the seller back. Costs nothing, and it is the
  right answer whenever the platform is the one that is wrong.
- **dispute** -- the seller has already disputed, so this has to be
  settled with evidence rather than raised as a clawback. Costs the
  evidence pack.
- **investigate** -- an orphan debit may be the platform's own error.
  Costs nothing until somebody has looked at it.
- **leave alone** -- real money, but not worth the cost of getting it.
- **write off** -- the window has shut and it cannot be recovered at
  all.

**Exactly one cost per leak.** A disputed leak is settled with an
evidence pack, not with a clawback, so the platform never pays for
both. A credit is free.

**Whether it is worth doing at all.** A clawback below the platform's
own floor is not raised. And a clawback that costs more than the leak
is not raised either -- the floor and the economics are two different
questions, and a 37.50 leak is above the 25.00 floor but below the
60.00 cost of filing it.

**Whether the window is still open.** The dispute window runs from the
day the money moved -- the day the line posted -- and not from the
order date. The order date is when the sale happened; the window is
about whether the seller can still be charged for it, and that starts
when the money moved. A leak outside the window cannot be clawed back
at all, and is written off rather than chased.

## The output

The report from `python3 scripts/run_demo.py`:

```
MARKETPLACE SETTLEMENT CLAWBACK

  15 leaks in the period
  10 of them are worth filing
  4 of them are worth clawing back
  3 of them are not worth the effort
  1 of them are outside the window
  1 of them have to be investigated
  the worst of them is critical
  3,436.60 is what the 15 leaks in the period are worth
  2,439.16 comes back from filing the 10 leaks worth filing, after what the filings cost
  275.00 is what it costs to file them
  1,847.70 of that is money the platform owes its sellers
  the leaks on the book are: 1 commission_base, 2 commission_missing, 1 commission_on_refund, 2 commission_tier, 3 late_payout_fee_missing, 1 late_payout_fee_unworthy, 1 orphan_debit, 1 processing_fee_base, 1 processing_fee_duplicate, 2 processing_fee_refunded

WHAT NEEDS ATTENTION
  SL-0004  1,800.00  critical  credit the seller  commission_on_refund
  SL-0022  640.00  critical  investigate it  orphan_debit
  MISSING-ORD-1014  390.00  high  claw it back  commission_missing
  SL-0002  192.00  medium  claw it back  commission_tier
  SL-0003  156.00  medium  claw it back  commission_tier
  MISSING-ORD-1019  108.30  medium  claw it back  processing_fee_refunded
  MISSING-ORD-1017  37.50  low  leave it alone  commission_missing
  SL-0005  30.00  low  credit the seller  commission_base
  MISSING-ORD-1016  27.30  low  leave it alone  processing_fee_refunded
  SL-0018  20.16  low  settle the dispute  late_payout_fee_missing
  SL-0015  12.60  low  leave it alone  late_payout_fee_missing
  SL-0011  7.50  low  credit the seller  processing_fee_duplicate
  SL-0009  6.00  low  credit the seller  processing_fee_base
  SL-0023  5.04  low  write it off  late_payout_fee_missing
  SL-0014  4.20  low  credit the seller  late_payout_fee_unworthy

WHAT TO DO
  SL-0004
    Credit the seller.
      ORD-1004 was refunded in full, so no commission was due on it. The platform charged 1,800.00 anyway.
      WHAT TO DO        Credit the commission of 1,800.00 back to SLR-002 and take it out of the next settlement.
  SL-0022
    Investigate it.
      SL-0022 is a debit of 640.00 against SLR-002 with no order behind it. It may be the platform's own error, so it must not be clawed back off the seller until somebody has looked at it.
      WHAT TO DO        Investigate SL-0022 before anything is clawed back against SLR-002.
  MISSING-ORD-1014
    Claw it back.
      ORD-1014 settled for 2,600.00 and the platform earned commission of 390.00 on it at 15.00%, and never charged it.
      WHAT TO DO        Raise a clawback of 390.00 against SLR-006 for the commission on ORD-1014.
  SL-0002
    Claw it back.
      The platform charged SLR-002 commission at 9.00% on ORD-1002. The seller's settled revenue in the period puts them on 12.00%. The difference on this order is 192.00.
      WHAT TO DO        Raise a clawback of 192.00 against SLR-002.
  SL-0003
    Claw it back.
      The platform charged SLR-002 commission at 9.00% on ORD-1003. The seller's settled revenue in the period puts them on 12.00%. The difference on this order is 156.00.
      WHAT TO DO        Raise a clawback of 156.00 against SLR-002.
  MISSING-ORD-1019
    Claw it back.
      ORD-1019 was cancelled and the platform collected a processing fee of 108.30 on it, and kept the fee. The sale never happened at all, but the fee was never credited to the seller.
      WHAT TO DO        Raise a clawback of 108.30 against SLR-001 for the cancelled order on ORD-1019.
  MISSING-ORD-1017
    Leave it alone.
      ORD-1017 settled for 250.00 and the platform earned commission of 37.50 on it at 15.00%, and never charged it. Raising the clawback costs 60.00 and the leak is worth 37.50, so it is not worth doing.
      WHAT TO DO        Leave 37.50 against SLR-006 alone.
  SL-0005
    Credit the seller.
      The platform charged commission on 500.00 for ORD-1005. The order settled for 300.00, so the commission should have been 45.00.
      WHAT TO DO        Credit 30.00 back to SLR-001.
  MISSING-ORD-1016
    Leave it alone.
      ORD-1016 was refunded and the platform collected a processing fee of 27.30 on it, and kept the fee. The buyer got the order amount back but the fee was never credited to the seller. Raising the clawback costs 60.00 and the leak is worth 27.30, so it is not worth doing.
      WHAT TO DO        Leave 27.30 against SLR-002 alone.
  SL-0018
    Settle the dispute.
      The payout on ORD-1013 was 14 days late, of which 12 days were billable after the 2 day grace period. The platform earned 20.16 of late-payout fee and never charged it. The seller has already raised a dispute, so this has to be settled with evidence rather than raised as a clawback.
      WHAT TO DO        Settle the dispute with SLR-004 for 20.16.
  SL-0015
    Leave it alone.
      The payout on ORD-1011 was 12 days late, of which 10 days were billable after the 2 day grace period. The platform earned 12.60 of late-payout fee and never charged it. A clawback is not worth raising for less than 25.00, and this is 12.60.
      WHAT TO DO        Leave 12.60 against SLR-001 alone.
  SL-0011
    Credit the seller.
      The processing fee on ORD-1006 was charged twice. SL-0011 is the second charge of 7.50 and there is only one sale to charge it on.
      WHAT TO DO        Reverse the duplicate fee of 7.50 and credit it back to SLR-003. This one costs nothing to fix.
  SL-0009
    Credit the seller.
      The platform charged the processing fee on 500.00 for ORD-1005. The order settled for 300.00, so the fee should have been 9.30.
      WHAT TO DO        Credit the difference of 6.00 back to SLR-001.
  SL-0023
    Write it off.
      The payout on ORD-1015 was 4 days late, of which 2 days were billable after the 2 day grace period. The platform earned 5.04 of late-payout fee and never charged it. The dispute window is 30 days from the day the money moved and it has shut, so this cannot be clawed back.
      WHAT TO DO        Write off 5.04 against SLR-006.
  SL-0014
    Credit the seller.
      The platform held SLR-003's payout on ORD-1010 (a fraud review the platform opened), so it was 8 days late for the platform's own reasons. The platform may not charge the seller for that.
      WHAT TO DO        Credit 4.20 back to SLR-003.

WHAT THE LEAKS MEAN
  commission_tier            commission charged at the wrong tier
  commission_base            commission charged on the gross, not the net
  commission_on_refund       commission charged on a refunded or cancelled order
  commission_missing         commission earned and never charged
  processing_fee_refunded    processing fee charged on a refunded or cancelled order
  processing_fee_duplicate   the same processing fee charged twice
  processing_fee_base        processing fee charged on the gross, not the net
  refund_clawback_missing    refund issued and never clawed back
  refund_clawback_unbacked   clawback raised with no fee behind it
  late_payout_fee_missing    late-payout fee earned and never charged
  late_payout_fee_unworthy   late-payout fee with no right behind it
  orphan_debit               debit with no order behind it

WHAT THE SEVERITIES MEAN
  critical     a lot of money is in this
  high         a meaningful amount is in this
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing is wrong here
```

And a block for each leak under the heading `THE LEAKS`, so whoever has
to deal with one does not have to find it in the list. `SL-0002` is the
one worth reading: it is a real loss of 192.00, and the reason is that
a refunded order moved the seller into a cheaper band.

```
  SL-0002
    seller        SLR-002
    order         ORD-1002
    what is wrong commission charged at the wrong tier
    order status  settled
    money at stake 192.00
    charged        576.00
    due            768.00
    tier charged   0.09
    tier due       0.12
    the money is  platform is owed it
    filing costs  60.00
    verdict       claw it back
      The platform charged SLR-002 commission at 9.00% on ORD-1002. The seller's settled revenue in the period puts them on 12.00%. The difference on this order is 192.00.
      WHAT TO DO        Raise a clawback of 192.00 against SLR-002.
```

`SL-0011` is a leak that costs nothing to fix, because a duplicate fee
is recovered by reversing it rather than by filing anything.

```
  SL-0011
    seller        SLR-003
    order         ORD-1006
    what is wrong the same processing fee charged twice
    order status  settled
    money at stake 7.50
    charged        7.50
    due            0.00
    the money is  seller is owed it
    filing costs  0.00
    verdict       credit the seller
      The processing fee on ORD-1006 was charged twice. SL-0011 is the second charge of 7.50 and there is only one sale to charge it on.
      WHAT TO DO        Reverse the duplicate fee of 7.50 and credit it back to SLR-003. This one costs nothing to fix.
```

`SL-0022` is the one nobody should act on without looking at it: it may
be the platform's own error, and it is the only leak whose direction is
nobody knows yet.

```
  SL-0022
    seller        SLR-002
    what is wrong debit with no order behind it
    money at stake 640.00
    debit          640.00
    the money is  nobody knows yet
    filing costs  0.00
    verdict       investigate it
      SL-0022 is a debit of 640.00 against SLR-002 with no order behind it. It may be the platform's own error, so it must not be clawed back off the seller until somebody has looked at it.
      WHAT TO DO        Investigate SL-0022 before anything is clawed back against SLR-002.
```

`MISSING-ORD-1019` is the one where the wording matters: the sale never
happened at all, so there is no refund behind the money, only a fee the
platform collected on nothing and kept.

```
  MISSING-ORD-1019
    seller        SLR-001
    order         ORD-1019
    what is wrong processing fee charged on a refunded order
    order status  cancelled
    money at stake 108.30
    fee charged    108.30
    clawed back    0.00
    the money is  platform is owed it
    filing costs  60.00
    verdict       claw it back
      ORD-1019 was cancelled and the platform collected a processing fee of 108.30 on it, and kept the fee. The sale never happened at all, but the fee was never credited to the seller.
      WHAT TO DO        Raise a clawback of 108.30 against SLR-001 for the cancelled order on ORD-1019.
```

The demo's book also carries the lines that are *not* leaks: `SL-0001`
is a plain correct commission, `SL-0006` and `SL-0007` are a
processing fee and a clawback on the same refunded order and both were
handled correctly, `SL-0008` is the clawback that goes with `SL-0007`,
`SL-0010` and `SL-0011` are the two halves of the duplicate fee,
`SL-0012` is a clean order, `SL-0024` is the processing fee behind the
refund the platform never clawed back, `SL-0025` is a commission
charged at exactly the right tier on a seller sitting exactly on the
10,000.00 threshold, and `SL-0013`, `SL-0016`, `SL-0017`, `SL-0019`,
`SL-0020` and `SL-0021` are ordinary correct commission lines.
`SL-0026` is the exception to that list of correct lines: it is the
processing fee on the cancelled order, and it is what the
`MISSING-ORD-1019` leak above is about. `SL-0901` and `ORD-0901` belong
to September's period and are not in this one at all.

## What the leaks mean

The report's key, under the heading `WHAT THE LEAKS MEAN`:

```
  commission_tier            commission charged at the wrong tier
  commission_base            commission charged on the gross, not the net
  commission_on_refund       commission charged on a refunded or cancelled order
  commission_missing         commission earned and never charged
  processing_fee_refunded    processing fee charged on a refunded or cancelled order
  processing_fee_duplicate   the same processing fee charged twice
  processing_fee_base        processing fee charged on the gross, not the net
  refund_clawback_missing    refund issued and never clawed back
  refund_clawback_unbacked   clawback raised with no fee behind it
  late_payout_fee_missing    late-payout fee earned and never charged
  late_payout_fee_unworthy   late-payout fee with no right behind it
  orphan_debit               debit with no order behind it
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is in this
  high         a meaningful amount is in this
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing is wrong here
```

The bands are cut on the **gross leak**, not on the net. A leak worth
210.00 that costs 60.00 to recover is still a high leak, because 210.00
is what the platform is out of pocket.

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_msc_regressions.py   # prove the tests guard the defects
python3 check_msc_readme.py        # prove the README quotes the demo
```

`check_msc_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

There are 40 of them, and they are the defects that got through while
the tool was being built: a refunded order counted as settled revenue,
a cancelled order counted as settled revenue, a part-refunded order
counting its gross towards the band, an exclusive band floor, a
schedule read in the order it was given, a clawback raised on a
refunded order with no fee behind it, a seller who had already been
credited clawed back again, a clawback with no fee behind it not being
a leak, the platform allowed to charge for its own risk hold, a payout
the platform held still said to earn a fee, an orphan debit clawed back
off the seller, an orphan debit with no money in it still being a leak,
a line from another period reviewed, an order from another period
reviewed, the commission charged on the gross rather than the net, the
processing fee charged on the gross rather than the net, the late-payout
fee charged on every day late rather than the billable ones, the fee
charged on the payout as it was posted rather than on its size, the
duplicate fee being the first one posted rather than the second, the
severity cut on the net rather than on the money at stake, the headline
total being the net rather than the sum of the printed rows, the money
owed to sellers counting the money the platform is owed, a credit
costing the platform a clawback fee, a disputed clawback charged for
both the dispute and the clawback, a clawback below the floor raised
anyway, a clawback that cost more than the leak raised anyway, a leak
outside the dispute window still clawed back, the dispute window
measured from the order date rather than the day the money moved, a
tier change applied to orders that had already settled, the fee on a
refunded order reported twice by two different rules, the report not
saying which way the money was going, the report not saying what it
costs to file each leak, the report saying the wrong figure was owed to
sellers, the report leaving the worst leak off the attention list, the
report not explaining what the severities mean, a processing fee kept on
a cancelled order going unreported because the clawback rule only looked
at refunds, a cancelled order described as refunded in the commission
rule, a cancelled order described as refunded in the clawback rule, the
action on a cancelled order telling the reader to claw back a refund
that never happened, and the label on a cancelled order calling it a
refunded order.

`check_msc_readme.py` is the one that keeps this file honest. It runs
the demo and requires that every line of the report this README quotes
appears here, character for character, and that every settlement line in
the demo is mentioned.

## The settings

The marketplace's own assumptions live in `Policy` -- the commission
schedule and its band floors, whether the band is re-checked at the end
of the period or at each order, how many days the platform holds a
seller's money before a payout is due, how many days of lateness it
lets go before it may charge a late-payout fee, the share of a late
payout charged as a fee, the payment-processing fee's share and flat
part, how long a seller has to dispute a settlement line, what it costs
to assemble the evidence for a dispute, what it costs to raise a
clawback, the floor under which a clawback is not worth raising, the
values the severity bands are cut at, and the date the review is done
as at. They are facts about the marketplace, not about the problem, and
they are the numbers the report is written against. Every one of them is
read by the tool; a setting that changes nothing is a setting that lies
to the reader.

The clock is pinned in `Policy.as_at` and never read from the system,
so the same book always gives the same report. There is no
`date.today()` anywhere in the tool, the tests or the demo.

## Using it

```python
from msc import Book, Policy, assess, render_report

book = Book(period="2025-11", sellers=sellers, orders=orders, lines=lines,
             policy=policy)
leaks = assess(book)
print(render_report(leaks, book.policy))
```

## Layout

```
src/msc/model.py     the sellers, the orders, the settlement lines, and the policy
src/msc/engine.py    the judgement: the leaks, the routes, the verdicts
src/msc/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
