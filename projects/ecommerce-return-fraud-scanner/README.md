# Ecommerce Return Fraud Scanner

A tool that reads a book of orders and returns, works out which returns
are worth a person's time, and says what each one has actually cost the
business.

An online retailer takes returns back. Most returns are honest: the
customer bought the wrong size, the item arrived damaged, the dog ate
the headphones. Some are not, and the ways they are dishonest repeat
often enough to be worth looking for — a box that comes back empty, an
item that has already been refunded, a replacement that comes straight
back, a refund paid to a card that did not pay for the order.

The cost of a return is not the refund. The refund is money that never
came in, so it is the absence of a sale rather than a loss. What the
business actually loses on a return is what the goods cost it, less
what it got back, plus the handling, plus the shipping, plus any
restocking fee it should have kept back and did not. Sometimes the
goods never come back at all, and then the whole cost of them is gone.

The profit on the sale it never made is a real loss too, but it is a
different number. It is reported on its own line, as **profit
forgone**, and it is never added into the cash: the cost of the goods
is already inside the loss on the goods, and adding the profit on top
of that would count the cost of the goods twice.

This tool works out which returns are worth a look, which customers are
costing money, and what to do about each.

## What it does

It takes the orders, the returns and the customers, along with the
business's own assumptions, and for each return it works out:

- which of the known patterns it matches, if any
- what the return actually cost the business, in money out of pocket
- what the business should do about it
- how serious it is, on the money at stake

It then writes a report a returns manager can act on, a block per
return for whoever has to deal with that return, and a block per
customer.

## The checks

**The empty box.** A return where the goods are not in the box is not a
return at all — it is a refund with nothing behind it. The refund
should not go out.

**The goods that never came back.** A return the warehouse never
received. The business has refunded an order it never got the items
for, and it gets back only what the card scheme gives it. Where the
customer has already paid a no-show fee for a return that never
arrived, the tool says not to charge it again: a second bite at the
same thing is not a recovery.

**The duplicate.** A customer can hand one item back once. Where an
order carries two returns of the same product, one of the two refunds
is being paid out for goods the business never got. Only the return
that arrived second is the duplicate; the first one stands.

**The replacement that comes back.** A replacement is a new order in its
own right. A customer who has now had the same item twice and sent it
back twice is not a customer who changed their mind. This is reported
against the replacement, and it does **not** count as a second return of
the original goods.

**The reason that does not match the condition.** A customer who says an
item was faulty and sends it back unopened is describing something that
did not happen. The rule is deliberately narrow: a fault claim on a used
item is a fair claim, because the thing may well have broken after a
fortnight of use, but a *damage on arrival* claim on a used item cannot
be right, because damage on arrival happens before the customer has
touched it.

**The window.** The return window runs from the **order date**, not the
date the return arrived. The clock starts when the customer bought the
thing. A return delivered forty days after a thirty-day window, on an
order placed five days before, is inside the window. Measuring it from
the return date would mean the window never expires at all, because the
elapsed time would always be zero.

**The card.** Where the goods that came back were paid for with one
card and the refund is going to another, that is worth checking before
the money goes out. The card the comparison is made against is the one
that paid for **the goods that came back** — not every card on the
order. An order can be paid for with more than one card, and a
customer who sends back the item they paid for with card 1111, on an
order where a different item was paid for with card 2222, is getting
their money back to the card it came from. That is not a mismatch, and
the tool must not invent one.

**The restocking fee.** Where the goods came back opened and the
business's own rule says a fee should have been kept back, and none
was, that is money given away. This is reported separately from the
fraud findings, because it is not the same kind of thing. The fee is a
share of what the goods are worth, worked out from the order — never
from the refund, because the refund is money that never came in.

**More than was bought.** A customer cannot send back more of something
than they bought. Where the return sheet says five came back and the
order says one was bought, only one is counted: the business only ever
paid for one, so it cannot have lost the cost of the goods five times
over.

## What the tool decides

**Whether a return is suspicious, and of what kind.** A return with
nothing wrong with it is left alone. The tool does not put a finding on
an honest return, because a report full of findings about honest
returns is a report nobody reads.

**What a return actually cost.** This is the figure the reader should
weigh everything by, and it is the **cash**: what the business is out
of pocket on. It is worked out as:

```
goods lost + handling + shipping + fee not taken - recovered
```

The **goods lost** depends on whether the goods came back. Where they
did, they are worth what they are worth on the shelf, and the rest is
the loss. Where they did not, the recovery rate applies: the business
gets back a share of what they were worth through the card scheme and
keeps the rest. Pricing a recovered item as a lost one would put a
write-off on the book for something sitting on the shelf.

The **fee not taken** is the restocking fee the business's own rule
says should have been kept back on this return and was not. It is money
the business was entitled to and gave away, so it sits in the cash
loss. The business's own percentage is the number that decides how
much, which is why that setting changes a money figure and not only a
sentence.

The **shipping** is only a cost where the retailer paid the return
shipping. Where the customer paid to send the thing back, the business
is not out of pocket for that leg at all.

The **recovered** is the restocking fee actually charged. The resale
value of goods that came back is not also counted as a recovery: it has
already come off the loss on the goods, and counting it twice would
credit the business with the same shelf space twice.

**What a return cost the business in profit.** This is a different
number, and it is reported on its own line as **profit forgone**. It
is the price less what the goods cost, not the price: the business did
not lose the revenue — it never had the revenue. It gave up the gap
between the two. An order-level discount comes off it, because a
discount is money given away and a return gives it straight back.

It is deliberately **not** added into the cash. The cost of the goods
is already inside the loss on the goods, so putting the profit on top
of it would count that cost twice and leave the reader with a figure
that is neither the cash out of pocket nor the profit given up. The two
sit side by side and are never summed.

**How many goods are counted.** The quantity on the return sheet is
capped at the quantity that was ordered. One item cannot come back
five times, and where the sheet says it did, only the one that was
actually bought is counted.

**Who is a repeat offender.** The customer's share of orders that came
back, but only where they have placed enough orders for the share to
mean more than a coincidence. A customer who has returned two out of
two orders has a return rate of a hundred percent and it means nothing
at all. The business sets the floor and the tool keeps to it: below the
floor the rate is **unknown**, not good and not bad.

**What to do about it.** Refuse the refund, charge the return shipping,
charge the restocking fee, block the account, tighten the policy on the
product, investigate it, or allow it. Where a return carries more than
one finding, the most serious one decides.

**How much a return is worth worrying about.** The band is cut on the
**money out of pocket**, not on the refund and not on the return rate.
The return rate is the trap here: a rate is a share of a population, so
it is always a small fraction. A customer with a hundred percent return
rate over a handful of cheap orders has a rate that is enormous and a
cost that is tiny. Banding on the rate would call it critical.

**What a block means.** A customer on the returns block list is a
finding about the customer. It is **not** a finding about their past
returns, and it does not make a recovered item into a lost one. A block
and a lost item are separate things.

## The output

The report from `python3 scripts/run_demo.py`:

```
ECOMMERCE RETURN FRAUD SCANNER

  15 returns on the book
  7 of them carry a finding
  8 of them look ordinary
  2 of the customers are repeat offenders
  1 of the customers are already on the block list
  the worst of them is critical
  1,918.75 is what the 7 flagged returns have cost the business
  2,521.05 is what the 10 customers on the book cost in total
  the findings on the book are: 1 empty_return, 1 return_on_replacement, 1 restocking_fee_not_taken, 2 goods_not_received, 1 card_mismatch, 2 outside_window, 1 duplicate_return, 1 suspect_reason

WHAT NEEDS ATTENTION
  RET-2011  935.00  critical  refuse the refund  card_mismatch, goods_not_received, outside_window
  RET-2006  432.00  critical  investigate it  return_on_replacement
  RET-2002  207.00  high  refuse the refund  empty_return
  RET-2016  204.20  high  refuse the refund  goods_not_received, outside_window
  RET-2014  88.00  medium  refuse the refund  duplicate_return
  RET-2015  36.00  low  investigate it  suspect_reason
  RET-2010  16.55  low  charge the restocking fee  restocking_fee_not_taken

WHAT TO DO
  RET-2011
    Refuse the refund.
      The goods on this return never came back at all. The business has refunded an order it never received the items for.
      WHAT TO DO        Refuse the refund. The business never received the goods, and charging the return shipping or recovering through the card scheme is what it should do instead of paying out.
      The LAP-14-PRO was paid for with a card ending 8470 and the refund is going to a card ending 1122. The refund is not going back to the card that paid for the goods.
      WHAT TO DO        Check this refund before paying it. The money is going back to a card that did not pay for the LAP-14-PRO.
      The order was placed on 2026-10-01 and the return arrived on 2026-11-20, 50 days later. The return window is 30 days from the order date, so this return came back 20 days late.
      WHAT TO DO        Refuse this refund unless there is a good reason. The goods came back more than 30 days after the order was placed, which is outside the return window.
  RET-2006
    Investigate it.
      This return is against ORD-1006, which was sent out as a replacement. The customer has now had this item twice and sent it back twice. It replaces ORD-1005, which the customer had already sent back.
      WHAT TO DO        Put this customer on the returns desk. A replacement that comes straight back is not a customer who changed their mind.
  RET-2002
    Refuse the refund.
      The box came back without the HDP-ANC-1 in it. A return with no goods in it is a refund with nothing behind it.
      WHAT TO DO        Refuse the refund on this return. There are no goods back to put on the shelf.
  RET-2016
    Refuse the refund.
      The goods on this return never came back at all. The business has refunded an order it never received the items for, and this customer has already been charged a no-show fee for a return that never arrived.
      WHAT TO DO        Refuse the refund, and do not charge a second no-show fee. This customer has already paid that penalty once.
      The order was placed on 2026-10-09 and the return arrived on 2026-11-12, 34 days later. The return window is 30 days from the order date, so this return came back 4 days late.
      WHAT TO DO        Refuse this refund unless there is a good reason. The goods came back more than 30 days after the order was placed, which is outside the return window.
  RET-2014
    Refuse the refund.
      The CAB-PLY-1 on this order was already returned earlier, on return RET-2013, and refunded. Two refunds against one set of goods means one of them is paid out for nothing.
      WHAT TO DO        Refuse this refund. The CAB-PLY-1 has already been given back and paid for on RET-2013.
  RET-2015
    Investigate it.
      The customer says the KTL-1.7L-1 was faulty, but the KTL-1.7L-1 came back unopened. An unopened item is not a faulty one.
      WHAT TO DO        Put this return to the returns desk. The reason and the condition do not agree.
  RET-2010
    Charge the restocking fee.
      The PEN-BLU-3 came back opened and no restocking fee was charged. The business's own rule is to keep back 10% of what the goods are worth on a return like this, which would be 0.55.
      WHAT TO DO        Charge the restocking fee of 0.55 on this return, or check whether the customer was let off it deliberately.

WHAT THE FINDINGS MEAN
  empty_return             the box came back with no goods in it
  wrong_item               what came back is not what went out
  duplicate_return         the same goods have already been refunded
  suspect_reason           the reason does not match the condition
  outside_window           the return came back after the window closed
  return_on_replacement    the return is against a replacement order
  card_mismatch            the refund is going to a different card
  goods_not_received       the goods never came back at all
  restocking_fee_not_taken a restocking fee should have been charged
  return_date_in_future    the return is dated after the review date

WHAT THE SEVERITIES MEAN
  critical     a lot of money is out of pocket on this return
  high         a meaningful amount is out of pocket
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

The two totals at the top are about **different sets of rows**, and the
report says which is which: `1,918.75` is the cost of the 7 flagged
returns, and `2,521.05` is the cost of every return made by the 10
customers on the book, flagged or not.

And a block for each return under the heading `THE RETURNS`, so whoever
has to deal with one does not have to find it in the list:

```
  RET-2011
    customer         CUST-109
    order            ORD-1011
    order date       2026-10-01
    returned on      2026-11-20
    reason           faulty
    findings         3
    goods lost       923.00
    profit forgone   430.00
    handling         12.00
    shipping         0.00
    fee not taken    0.00
    recovered        0.00
    net cost         935.00
    verdict          refuse the refund
    finding            goods_not_received
      The goods on this return never came back at all. The business has refunded an order it never received the items for.
      WHAT TO DO        Refuse the refund. The business never received the goods, and charging the return shipping or recovering through the card scheme is what it should do instead of paying out.
```

The parts of the block add up to the net cost — the goods lost, the
handling, the shipping and the fee not taken, less what was recovered —
and the net cost is the figure the severity band is cut on. The profit
forgone is on its own line and is not part of that sum.

The returns on the book that carry **no** finding are `RET-2001`,
`RET-2003`, `RET-2004`, `RET-2005`, `RET-2007`, `RET-2008` and
`RET-2009`. They still cost the business something — handling, mostly,
and the profit on a sale that was never made — and the tool says so,
but it does not call them suspicious. `RET-2005` is the original
television that was replaced; `RET-2008` is the return where the
customer paid the return shipping, which is why its shipping line is
`0.00`.

`RET-2016` is the no-show: the goods on `ORD-1014` never came back at
all, and `CUST-107` has already paid a no-show fee once, so the tool
says not to charge it again.

A block per customer follows, under `THE CUSTOMERS`:

```
  CUST-102
    returns          3
    flagged          1
    return rate      67%
    repeat offender  yes
    on the block list no
    cost             257.00
    verdict          block the account
```

`CUST-102` is the repeat offender: nine orders and six returns is a
rate of 67%, which is over the business's threshold and over their
floor of five orders, so they are to be blocked. `CUST-107` is on the
block list already and is a repeat offender besides, at 61% over
thirty-one orders. Their other return, `RET-2009`, was allowed on its
own merits: the goods came back, so it was not a lost item, whatever
else is true of the customer.

`CUST-100` is the honest customer — twelve orders and one return.
`CUST-101` had one return and two orders. `CUST-103` has three orders
and `CUST-108` has four, so their rate is reported as `not enough
orders for the rate to mean anything` in both cases.
`CUST-104` returned the same television twice, once of them a
replacement, and `CUST-105` and `CUST-106` each made one ordinary
return. `CUST-109` has eight orders and a rate of 38%, which is below
the business's threshold, so they are not a repeat offender either —
even though two of their returns carry a finding.

## What the findings mean

The report's key, under the heading `WHAT THE FINDINGS MEAN`:

```
  empty_return             the box came back with no goods in it
  wrong_item               what came back is not what went out
  duplicate_return         the same goods have already been refunded
  suspect_reason           the reason does not match the condition
  outside_window           the return came back after the window closed
  return_on_replacement    the return is against a replacement order
  card_mismatch            the refund is going to a different card
  goods_not_received       the goods never came back at all
  restocking_fee_not_taken a restocking fee should have been charged
  return_date_in_future    the return is dated after the review date
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is out of pocket on this return
  high         a meaningful amount is out of pocket
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_ret_regressions.py   # prove the tests guard the defects
python3 check_ret_readme.py        # prove the README quotes the demo
```

`check_ret_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The settings

The business's own assumptions live in `Policy`: the return window, the
minimum number of orders before a return rate means anything, the rate
at which a customer counts as a repeat offender, what handling a
return costs, the share of a lost item the card scheme gives back, the
share of the outbound shipping recovered, the restocking fee
percentage, and the values the severity bands are cut at. They are
facts about the business, and they are the numbers the report is
written against. Every one of them changes something the tool prints —
and every one of them changes a **money** figure, not only a sentence.
The restocking fee percentage, for instance, decides how much the
business should have kept back and did not, and that amount sits in
the cash loss of the return.

## The defects

Twenty-four defects were found while building this tool. Each one is
listed in `check_ret_regressions.py` with the test that catches it, and
the checker applies each one to a copy of the source and requires that
the test **failed**. A few of them are worth naming here, because they
are the ones a reader would not expect:

- the net cost booked the revenue instead of the cash out of pocket,
  because the loss on the goods and the profit forgone were added
  together and the cost of the goods cancelled out;
- the refund card was compared against every card on the order, so a
  customer with two cards on one order was told a mismatch that never
  happened;
- the return quantity was not capped by the quantity ordered, so one
  item could be costed five times over;
- the restocking fee rate changed no money at all, so a setting in
  `Policy` was a lie to the reader.

## Using it

```python
from ret import Book, assess, assess_customers, render_report

book = Book(orders=orders, returns=returns, customers=customers, policy=policy)
assessments = assess(book)
customer_assessments = assess_customers(book, assessments)
print(render_report(assessments, customer_assessments, book.policy))
```

## Layout

```
src/ret/model.py     the orders, the returns, the customers, and the policy
src/ret/engine.py    the judgement: the findings, the money, the verdicts
src/ret/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
