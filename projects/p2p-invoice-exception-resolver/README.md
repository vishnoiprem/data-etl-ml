# P2P Invoice Exception Resolver

A tool that reads a book of supplier invoices, works out which of them are
exceptions, and says what each one costs and what the business should do
about it.

An accounts payable team pays supplier invoices against three pieces of
paper: the purchase order, the goods receipt, and the contract. The
invoices come in and somebody has to check all three against them. The
checks fail routinely — the supplier billed a different price, the goods
did not all arrive, the invoice has already been paid, the tax is wrong,
there is no order on file at all.

Left alone, none of these is dramatic. Left alone for a year, they are
money. An early payment discount that was missed is money gone. A late
invoice accrues a penalty every day. A duplicate is money handed over
twice. A price variance on every invoice is money overpaid every time.
This tool works out which of those is happening, how much it is costing,
and whether it is worth the business's time to chase.

## What it does

It takes a book of invoices and the business's own assumptions, and for
each invoice it works out:

- what is wrong with it
- what that is costing the business
- what to do about it
- whether it is worth the cost of chasing

It then writes a report an accounts payable reader can act on, and a block
per invoice for whoever has to deal with that invoice.

## The checks

**The price.** The invoice is checked against the agreed price: the
supplier's contract price where the business holds a live contract, and
the price on the purchase order where it does not. A contract that has run
out is not a price the business still holds, so it is not used.

**The quantity.** The goods receipt is checked against the invoice. Where
the supplier billed for more units than arrived, the missing units are
their own exception.

**The order.** An invoice naming a purchase order the business has no
record of is an exception in itself. Without the order there is nothing to
check the price or the quantity against.

**The contract.** An invoice from a supplier with no live contract is
unverified: the business has agreed no price for these goods, so any
invoice is at the supplier's asking.

**The tax.** The rate on the invoice is checked against the rate on the
contract. A wrong rate is money in one direction or the other: the
business overpays the tax, or underpays it and leaves itself a liability.

**The payments.** The payments already made are checked against the
invoice. An invoice that has been paid before is money already handed over,
not money still owed.

**The dates.** The invoice is checked against its due date, and the early
payment discount against its own deadline, which is a different date and a
different problem.

## What the tool decides

**Whether a price difference is worth querying.** The business states its
price tolerance as a **percentage of the agreed price**, and it also has a
small money allowance for the rounding on a supplier's price list. The two
do not agree, and which one wins decides whether an invoice is queried or
filed clean.

The percentage is the rule. The money allowance is a *relief valve on the
excess over the percentage*: once a variance is over the rate, how much
more than the rate is it? If that excess is a rounding-scale amount of
money, the allowance rescues it; if it is real money, the invoice is
queried. The allowance is applied **once**, to the same variance, and it
can only ever make a variance more acceptable and never less. It is not a
second test that a variance has to pass as well, and it is not a reason to
query a variance either.

The money allowance is compared with the money across the whole line, not
with the per-unit difference. A business that says "fifty pounds" means
fifty pounds on the invoice. Testing the per-unit difference would rescue
a variance of ten pounds a unit on a line of a hundred units — a thousand
pounds — because ten is under fifty.

**What a variance costs.** The money is worked out on the **units that
differ**, not on the whole invoice. If three units out of a hundred were
billed at the wrong price, the business stands to lose the difference on
three units and not on a hundred.

**What a duplicate costs.** A duplicate that has already been paid is not
money the business still owes. It is money the business has paid twice,
and what is at stake is the **recovery**, not the value of the invoice.
Booking the invoice value would say the business owes it again, which it
does not, and would inflate the headline by the whole value of every
duplicate on the book.

**What a short receipt costs, and what it does not.** A short receipt is
its own exception and is not also a price variance, and the two must not
both charge for the same money. The missing units are charged at the
**agreed** price, because if the supplier also billed the wrong price on
that line then that wrong price is the price variance's business, worked
out on the units that did arrive. Charging the missing units at the wrong
price here would count the same overpayment twice.

**Whether a discount is money lost.** The discount runs from the **invoice
date**, not the day the invoice arrived, because the discount is the
supplier's commercial offer and the supplier dates it against its own
invoice. A discount that is **still available** is money waiting to be
saved, not money lost, and it is kept out of the exposure total: a reader
who added the two together would be counting the same money twice. Once the
deadline has gone, the discount is its **own kind of exception** and not a
late invoice, because an invoice can be inside its payment date and still
have missed the discount deadline, and an invoice can be past its payment
date with no discount on it at all.

**When the late clock starts.** The days late are counted from the day the
business **received** the invoice, because that is when it could first have
paid it. A supplier who invoices late and is then paid late has not cost
the business anything. Where the invoice turned up after it had already
fallen due, the lateness is the supplier's and there is no penalty on it
at all. A credit note is never late, and an invoice that has already been
paid is not late either — the money on a paid invoice is the duplicate
payment, and counting a late penalty on top of that would put the same
invoice into the book twice.

**Whether a hole is counted once.** An invoice with no order and no
contract has two exceptions but they are the same hole in the same file,
and the money must not go into the book twice.

**The order of the verdicts.** An invoice can be wrong in more than one
way at once, and the tool has to say **one** thing about it. The order is
fixed and it is deliberate:

1. **A credit note** is applied as a credit. It is not a demand for
   money, so there is nothing else to decide.
2. **An invoice that has already been paid** is money to get back. This
   comes **before** the discount, and that is the whole point of it. A
   discount is money saved by paying early; on an invoice that is
   already paid there is no payment to make, so there is no discount to
   take, and paying it again would hand the supplier the money twice.
   Getting this order wrong tells the reader to do two opposite things
   at once — "pay now and take the discount" on the one hand, and "hold
   the payment and ask for a refund" on the other.
3. **A live discount** on an invoice that is not otherwise wrong means
   pay now and take the discount. The money is on the table and it goes
   if the payment waits.
4. **A hole that must be closed first** — no order, no contract, a
   short receipt, the wrong tax — means hold the payment.
5. **A price variance** means ask for a credit note.
6. **Nothing wrong** means pay it as it is.

**How much an invoice is worth worrying about.** The band is cut on the
**money at stake**, which is the same figure the row prints. Banding on
the invoice value, a rate, or a count would put a number beside a band
that was cut from a different measure, and the reader would be comparing
two things under one heading.

**Whether an exception is worth chasing.** Chasing costs money. An
exception worth less than the cost of chasing it is not worth chasing, and
the tool says so rather than sending the reader after every item on the
book.

## The output

The report from `python3 scripts/run_demo.py`:

```
P2P INVOICE EXCEPTION RESOLVER

  13 invoices in the book
  2 of them are clean
  7 of them need the payment held
  1 of them are money to get back
  1 of them are credit notes, not invoices to pay
  the worst of them is medium
  11,067.92 is what it costs to leave the 10 invoices with exceptions on them alone
  7,137.50 of that can be got back from the same 10 invoices
  124.80 of discount is still on the table if the business pays on time
  the exceptions on the book are: 4 discount_missed, 2 price_variance, 1 duplicate, 1 short_receipt, 1 past_due, 1 wrong_tax, 1 no_po, 2 no_contract, 1 credit_note

WHAT NEEDS ATTENTION
  INV-2026-9003  4,800.00  medium  get the money back  duplicate
  INV-2026-9012  2,112.00  low  hold the payment  no_contract
  INV-2026-9002  1,904.00  low  ask for a credit note  discount_missed, price_variance
  INV-2026-9004  625.00  low  hold the payment  short_receipt
  INV-2026-9007  562.50  low  hold the payment  wrong_tax
  INV-2026-9010  489.60  low  hold the payment  discount_missed, no_po
  INV-2026-9011  234.00  low  hold the payment  no_contract
  INV-2026-9009  150.00  low  ask for a credit note  price_variance
  INV-2026-9001  134.40  low  hold the payment  discount_missed
  INV-2026-9005  56.42  low  hold the payment  discount_missed, past_due
  CN-2026-0121  0.00  none  apply it as a credit  credit_note

WHAT TO DO
  INV-2026-9003
    Get the money back.
      Invoice INV-2026-9003 was already paid 4,800.00 on 2026-02-12. Paying it again would hand the supplier 4,800.00 a second time for the same goods.
      WHAT TO DO        Hold the payment and ask the supplier to refund 4,800.00, or to confirm that the 2026-02-12 payment was against a different invoice.
  INV-2026-9012
    Hold the payment.
      Supplier Weld & Sons Fabrication has no live contract price, so there is no agreed price to check the 2,112.00 on invoice INV-2026-9012 against.
      WHAT TO DO        Check that Weld & Sons Fabrication is on the approved supplier list and on current terms, and agree a price before paying.
  INV-2026-9002
    Ask for a credit note.
      The invoice bills 46.50 a unit on line NOVA-C and the agreed price is 40.00. The difference is 6.50 a unit on 250 units, so the business would pay 1,625.00 more than it agreed to.
      WHAT TO DO        Query line NOVA-C with the supplier and ask for a credit note of 1,625.00, or for the invoice to be reissued at 40.00 a unit.
      Invoice INV-2026-9002 was dated 2026-02-05 and the 2.0% early payment discount had to be taken by 2026-02-15. The review is done on 2026-02-20, so the discount of 279.00 has been missed.
      WHAT TO DO        Check with the supplier whether the discount can still be applied on this invoice. If not, this is 279.00 that has gone.
  INV-2026-9004
    Hold the payment.
      The invoice bills 200 units on line KES-1 but only 150 units arrived on 2026-01-28. 50 units were billed and never received, so 625.00 would be paid for goods the business does not have.
      WHAT TO DO        Hold the payment and ask the supplier to credit 625.00 for the 50 units on line KES-1 that did not arrive, or to confirm that they are still on their way.
  INV-2026-9007
    Hold the payment.
      The invoice applies tax at 5.0% but the contract with Oriel Packaging says 20.0%. On 3,750.00 of goods that is 562.50 of tax applied at the wrong rate.
      WHAT TO DO        Ask the supplier to reissue the invoice at 20.0% tax, or to credit the 562.50 difference.
  INV-2026-9010
    Hold the payment.
      Invoice INV-2026-9010 names purchase order PO-2026-0999 and the business has no record of that order. There is no agreed price and no expected quantity to check the invoice against, so the whole of 480.00 is unverified.
      WHAT TO DO        Find the purchase order for PO-2026-0999 and get it on the file before paying. If there is no order, do not pay it.
      Invoice INV-2026-9010 was dated 2026-02-09 and the 2.0% early payment discount had to be taken by 2026-02-19. The review is done on 2026-02-20, so the discount of 9.60 has been missed.
      WHAT TO DO        Check with the supplier whether the discount can still be applied on this invoice. If not, this is 9.60 that has gone.
  INV-2026-9011
    Hold the payment.
      Supplier Halden Trading has no live contract price, so there is no agreed price to check the 234.00 on invoice INV-2026-9011 against.
      WHAT TO DO        Check that Halden Trading is on the approved supplier list and on current terms, and agree a price before paying.
  INV-2026-9009
    Ask for a credit note.
      The invoice bills 1.30 a unit on line BRA-2 and the agreed price is 1.00. The difference is 0.30 a unit on 500 units, so the business would pay 150.00 more than it agreed to.
      WHAT TO DO        Query line BRA-2 with the supplier and ask for a credit note of 150.00, or for the invoice to be reissued at 1.00 a unit.
  INV-2026-9001
    Hold the payment.
      Invoice INV-2026-9001 was dated 2026-01-22 and the 2.0% early payment discount had to be taken by 2026-02-01. The review is done on 2026-02-20, so the discount of 134.40 has been missed.
      WHAT TO DO        Check with the supplier whether the discount can still be applied on this invoice. If not, this is 134.40 that has gone.
  INV-2026-9005
    Hold the payment.
      Invoice INV-2026-9005 fell due on 2026-02-04 and the review is done on 2026-02-20, 16 days late. The business received it on 2026-01-06, so it could have been paid on time. At 8.0% a year that is 8.42 of penalty.
      WHAT TO DO        Pay this invoice now and stop the clock. The penalty to date is 8.42.
      Invoice INV-2026-9005 was dated 2026-01-05 and the 2.0% early payment discount had to be taken by 2026-01-15. The review is done on 2026-02-20, so the discount of 48.00 has been missed.
      WHAT TO DO        Check with the supplier whether the discount can still be applied on this invoice. If not, this is 48.00 that has gone.
  CN-2026-0121
    Apply it as a credit.
      Invoice CN-2026-0121 is a credit note for 480.00, not a demand for money. It reduces what the business owes and must not be paid as though it were an ordinary invoice.
      WHAT TO DO        Apply this credit note against what the business owes SUP-NOVA and do not pay it.

WHAT THE EXCEPTIONS MEAN
  price_variance       the invoice price is not the agreed price
  short_receipt        the goods did not all arrive
  duplicate            the invoice has already been paid
  past_due             the invoice is past its payment date
  discount_missed      the early payment discount has been missed
  no_po                the invoice has no purchase order behind it
  no_contract          the supplier has no live contract
  wrong_tax            the tax is not the tax the contract says
  credit_note          it is a credit note, not an invoice to pay

WHAT THE SEVERITIES MEAN
  critical     a lot of money is at stake on this one
  high         a meaningful amount is at stake on this one
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

And a block for each invoice under the heading `THE INVOICES`, so whoever
has to deal with one does not have to find it in the list. The two
invoices on the book that come out clean are `INV-2026-9006` and
`INV-2026-9008`: on the first the early payment discount is still on the
table and the answer is to pay now and take it, and on the second the
price is inside the tolerance and there is nothing at stake at all.

```
  INV-2026-9003
    supplier         SUP-NOVA
    invoice total    4,800.00
    invoice date     2026-02-10
    due date         2026-03-12
    purchase order   PO-2026-0114
    exceptions       1
    money at stake   4,800.00
    discount         96.00, available until 2026-02-20
    verdict          get the money back
    exception           duplicate
      Invoice INV-2026-9003 was already paid 4,800.00 on 2026-02-12. Paying it again would hand the supplier 4,800.00 a second time for the same goods.
      WHAT TO DO        Hold the payment and ask the supplier to refund 4,800.00, or to confirm that the 2026-02-12 payment was against a different invoice.
```

## What the exceptions mean

The report's key, under the heading `WHAT THE EXCEPTIONS MEAN`:

```
  price_variance       the invoice price is not the agreed price
  short_receipt        the goods did not all arrive
  duplicate            the invoice has already been paid
  past_due             the invoice is past its payment date
  discount_missed      the early payment discount has been missed
  no_po                the invoice has no purchase order behind it
  no_contract          the supplier has no live contract
  wrong_tax            the tax is not the tax the contract says
  credit_note          it is a credit note, not an invoice to pay
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is at stake on this one
  high         a meaningful amount is at stake on this one
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_p2p_regressions.py   # prove the tests guard the defects
python3 check_p2p_readme.py        # prove the README quotes the demo
```

`check_p2p_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The settings

The business's own assumptions live in `Policy` — the price tolerance as
a percentage and as a money allowance, the cost of chasing an exception,
the days of grace on a late payment, and the values the severity bands
are cut at. They are facts about the business and about its suppliers'
terms, and they are the numbers the report is written against.

Every one of them changes an outcome. A setting that changes nothing is
worse than no setting, because it tells the reader the business has
decided something it has not.

## Using it

```python
from p2p import Book, assess, render_report

book = Book(invoices=invoices, suppliers=suppliers, policy=policy)
assessments = assess(book)
print(render_report(assessments, book.policy))
```

## Layout

```
src/p2p/model.py     the invoices, the orders, the receipts, and the policy
src/p2p/engine.py    the judgement: the exceptions, the money, the verdict
src/p2p/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
