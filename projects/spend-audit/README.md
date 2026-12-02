# Spend Audit

Audit what a merchant paid their suppliers against what the suppliers
billed, and find the money that went out wrong.

The money a merchant sends out is gone. A duplicate payment is not a
rounding error; it is real money that left the account and went to the
same supplier twice for one bill. This is the purchase-side mirror of
the receivables collector: where that one works out who to chase for
money owed *to* the merchant, this one works out what the merchant
paid that it should not have.

## What it finds

- **A duplicate payment.** The payment run is run twice, or a batch is
  approved twice, and the supplier is paid for one invoice twice. This
  is the finding that costs real money and is hardest to notice,
  because the money left the account and looks like it went where it
  was meant to.
- **An overpayment.** More went out than was invoiced. Sometimes a
  credit note has not been applied, sometimes it is an error.
- **A short payment.** Less went out than was invoiced, and the supplier
  is owed the balance.
- **A payment with no invoice behind it.** Money out that cannot be
  explained: an advance, a direct debit, or a mistake.
- **An invoice nobody paid.** The merchant has taken the goods and not
  paid. A different problem from a duplicate, and it needs a different
  response.
- **An early payment discount worth taking.** A supplier offers money
  back for paying before the due date, and whether that is a good deal
  depends on what the merchant's cash costs while it is tied up.
- **An early payment discount that has expired.** The offer was on the
  table and the deadline has passed, so the merchant needs to know
  before it goes looking for it.

## The thing that decides everything

A duplicate is worth chasing **only if it can be reversed**. A card
payment can usually be taken back through the card scheme. A bank
transfer usually cannot, and by the time it is noticed it is gone.

So the audit produces one number that matters: the money the merchant
can actually get back. Everything else is either a loss to be written
off or a bill to be paid.

## How it works

The audit runs in four steps.

1. **The duplicates are found first.** A duplicate pair must not be
   matched to two different invoices, or one duplicate becomes two
   short payments and the merchant chases a supplier for money they
   have already been given twice.
2. **The invoices are matched to the payments.** A payment that quotes
   an invoice reference *claims* that invoice, and the claim only holds
   if the supplier agrees. A payment with no reference can only be
   matched on the amount and the supplier, and it must not take an
   invoice that a referenced payment has named.
3. **What is left over is reported.** An invoice with no payment is
   unpaid. A payment with no invoice is money that cannot be explained.
4. **The findings are put in the order they should be dealt with.** By
   how much money is at stake, then by how quickly it can be got back.
   A duplicate that can be reversed is worth a phone call today; a
   duplicate that went out on a bank transfer needs writing off.

## Two rules that are easy to get wrong

**A duplicated invoice is not an unpaid invoice.** An invoice that was
paid twice was paid. Reporting it as unpaid says the merchant still
owes the supplier, and a merchant who believes their own report will
pay it a third time.

**The totals count the whole book, not the parts that survived the
audit.** "Invoiced" is every invoice the suppliers sent, including the
ones that were paid twice, the ones that are disputed and the ones that
have been written off. A total computed from the invoices that are
still open is a total of something else, and the report presents it as
the whole.

## The output

```
==============================================================================
  THE SPEND AUDIT
==============================================================================

  As at 30 Nov 2026

  THE NUMBERS
----------------------------------------------------------------------------
  Invoiced                                 77,008.50
  Paid out                                 58,437.75

  Paid twice                               19,250.00
    of which can be reversed               12,450.00
    of which has gone                       6,800.00
  Overpaid                                     59.25
  Short paid                                  600.00
  Invoiced but not paid                    31,655.00

  Findings                                        10

  THE VERDICT
----------------------------------------------------------------------------
    12,450.00 of duplicated payments can be reversed, and 6,800.00 has gone.
    Chase the first and write off the second.
```

The findings, in the order they should be dealt with:

```
==============================================================================
  WHAT NEEDS DEALING WITH
==============================================================================

  KIND                            AMOUNT    REVERSIBLE
  ----------------------------------------------------------------------------
  duplicate payment            12,450.00           yes
      Paid twice to Whitlock Fixings: PMT-9005 on 23 Nov 2026 and PMT-9006 on
      24 Nov 2026
  unpaid invoice               12,250.00
      SUP-2041 from Redfern Hardware, 12,250.00, due 13 Feb 2027
  unpaid invoice                8,400.00
      SUP-2040 from Northgate Timber, 8,400.00, due 09 Jan 2027
  duplicate payment             6,800.00            no
      Paid twice to Corrigan Engineering: PMT-9007 on 26 Nov 2026 and PMT-9008
      on 27 Nov 2026
  unpaid invoice                6,000.00
      SUP-2042 from Corrigan Engineering, 6,000.00, due 30 Mar 2027
  unpaid invoice                4,150.00
      SUP-2043 from Dunmore Vets, 4,150.00, due 10 Dec 2026
  unpaid invoice                  855.00
      SUP-2025 from Dunmore Vets, 855.00, due 20 Nov 2026
  short payment                   600.00
      Paid 2,600.00 for SUP-2024 from Marchmont Contracts, which billed
      3,200.00
  payment with no invoice         425.00
      Paid 425.00 to Dunmore Vets on 24 Nov 2026, with nothing to match it to
  overpayment                      59.25
      Paid 700.00 for SUP-2023 from Elm Street Glass, which billed 640.75

  ----------------------------------------------------------------------------
  CAN BE RECOVERED                           12,450.00
  HAS GONE, TO BE WRITTEN OFF                 6,800.00
  OWED TO SUPPLIERS                          32,255.00
  PAID IN ERROR                                  59.25
  PAID WITH NO INVOICE                          425.00
```

Notice that the money at the bottom is not one number. It is five, and
they are kept apart on purpose: money that can be recovered is not
money that has gone, and money owed to a supplier is not money at
stake at all. Adding them together would give a figure that means
nothing.

The wrong amounts, and what is still unpaid:

```
==============================================================================
  THE WRONG AMOUNT WENT OUT
==============================================================================

  INVOICE       SUPPLIER                FINDING             DIFFERENCE
  ----------------------------------------------------------------------------
  SUP-2024      Marchmont Contracts     Short paid             -600.00
  SUP-2023      Elm Street Glass        Overpaid                 59.25

  ----------------------------------------------------------------------------
  OVERPAID                                                 59.25
  SHORT PAID, STILL OWED                                  600.00
```

## The early payment discount

A supplier who wants to be paid sooner offers a discount. It sounds
like free money, and for a large enough invoice it is. It is not free
in general, because the merchant's own cash is worth something while it
is not in the supplier's account: the money sits somewhere else doing
nothing, and it cannot meet a bill that lands before the discount
window ends.

So the discount has to beat the cost of the cash **over the same
days**. The cost of the cash for a year is the merchant's own
`cost_of_cash`, and the discount saves a number of days. Comparing a
discount measured over thirty days against a cost measured over a year
is the mistake: it flatters every offer, and it flatters the long
windows most.

There is one more thing the two have in common, and it cancels out.
Both the discount and the cost of the cash are a share of the invoice,
so the size of the invoice does not change the verdict. A merchant can
work out whether an offer is worth taking from the terms alone, without
doing the arithmetic on every invoice.

But before any of that, the offer has to still be **open**. An early
payment discount runs backwards from the due date: the last day to pay
and still get the discount is the due date less the window. If that
day has passed, the offer is gone. A supplier who offers two percent
for paying forty days early on a bill that falls due in ten days
closed that offer three weeks before the invoice arrived.

Telling the merchant to take a discount it can no longer take is worse
than saying nothing, because the report is what the merchant acts on.
And saying nothing is not good enough either: the merchant was sent
the offer, and it will go looking for it. So the closed offers are
listed separately, with the day they closed on and what they were
worth.

The demo has four offers on the book. Three are live and one is not:

```
==============================================================================
  WORTH PAYING EARLY
==============================================================================

  INVOICE       SUPPLIER              VERDICT     DISCOUNT      COST       NET
  ----------------------------------------------------------------------------
  SUP-2040      Northgate Timber      take it       168.00     69.04     98.96
  SUP-2041      Redfern Hardware      take it       183.75    100.68     83.07
  SUP-2042      Corrigan Engineering  leave it      120.00    147.95    -27.95

  ----------------------------------------------------------------------------
  WORTH TAKING                                                          182.02
  NOT WORTH TAKING                                                      -27.95
```

The third live offer is the interesting one. A two percent discount
sounds generous, but it is offered for ninety days, and ninety days of
cash at ten percent a year is two and a half percent of the invoice.
The merchant would pay half a percent of the invoice to be paid early,
so the offer is declined. The same two percent over thirty days is
worth taking, and the difference is entirely the window.

And the fourth offer is closed:

```
==============================================================================
  OFFERS THAT HAVE CLOSED
==============================================================================

  INVOICE       SUPPLIER              CLOSED ON                DISCOUNT MISSED
  ----------------------------------------------------------------------------
  SUP-2043      Dunmore Vets          31 Oct 2026                        83.00

  ----------------------------------------------------------------------------
  DISCOUNT MISSED                                                        83.00
```

Eighty-three pounds of discount that was on the table and is not now.
The offer closed on the thirty-first of October, a month before the
audit date, and the report says so rather than quietly leaving it out.

## The policy

The merchant's own rules live in `AuditPolicy`:

| Setting | What it decides |
| --- | --- |
| `minimum_amount` | Payments below this are not chased. A duplicate of a trivial amount is not worth the time. |
| `write_off_days` | How long after the due date an invoice is too old to chase. |
| `duplicate_tolerance` | How close two payments have to be, in pounds, to be called a duplicate. |
| `duplicate_window_days` | How many days apart two payments have to be to count as separate payments. |
| `cost_of_cash` | What the merchant's cash costs for a year, used to judge early payment discounts against what they save. |

## Using it

```python
from audit import AuditPolicy, audit, render_summary

result = audit(invoices, payments, policy=AuditPolicy(), as_of=date(2026, 11, 30))
print(render_summary(result))
```

`audit()` returns an `AuditResult` carrying the whole book: every
invoice received, every payment made, the matches, the unpaid
invoices, the unmatched payments and the findings in the order they
should be dealt with.

The five reports are `render_summary`, `render_findings`,
`render_breaks`, `render_unpaid` and `render_early_payment`. Each one
fits a 78-column page.

The early payment decisions are a separate call, because they are a
separate question:

```python
from audit import early_payment_opportunities, render_early_payment

offers = early_payment_opportunities(result.invoices, policy, as_of)
print(render_early_payment(offers))
```

The result carries two lists. `offers.decisions` are the live offers,
each with the discount, the cost of paying early, the net of the two,
and whether it is worth taking. `offers.closed` are the offers whose
deadline has passed, each with what it was worth and the day it
closed on.

## Running it

```
make test     # run the tests
make demo     # run the demo
make lint     # check the style
```

## The tests

The suite is 97 tests, and every defect found while building this is
guarded by one of them. `check_audit_regressions.py` proves it: it
breaks the source in each of the ways it was broken while being built,
and checks that the suite catches every one.

A test that cannot fail on the broken code is not guarding anything, so
each of those reverts is checked to actually change the behaviour. Some
of the reverts were caught red-handed doing nothing, because the test
did not isolate the rule it was meant to guard:

- the test for the order of the findings passed with the reversibility
  rule removed, because the card duplicate happened to be paid first
  and so was found first;
- the test for the chasing threshold passed without the threshold,
  because the amounts it used already ordered the same way;
- the test for the early payment discount passed with the discount
  hardcoded, because the hardcoded rate was the rate the fixture used;
- the test for the order of the early payment decisions passed when the
  list was sorted by invoice number, because the numbers ran the same
  way as the nets;
- the test for the total of the closed offers passed with the total
  zeroed, because the figure also appeared in the row above it.

Each of those tests was rewritten to use cases where the two rules
disagree. The last one was rewritten to assert on the total *line*,
because the figure it checks appears in two places.
