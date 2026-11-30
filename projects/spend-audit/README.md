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
  Invoiced                                 46,208.50
  Paid out                                 58,437.75

  Paid twice                               19,250.00
    of which can be reversed               12,450.00
    of which has gone                       6,800.00
  Overpaid                                     59.25
  Short paid                                  600.00
  Invoiced but not paid                       855.00

  Findings                                         6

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
  duplicate payment             6,800.00            no
      Paid twice to Corrigan Engineering: PMT-9007 on 26 Nov 2026 and PMT-9008
      on 27 Nov 2026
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
  OWED TO SUPPLIERS                           1,455.00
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


==============================================================================
  WHAT WAS INVOICED AND NOT PAID
==============================================================================

  INVOICE       SUPPLIER                  DUE                     AMOUNT
  ----------------------------------------------------------------------------
  SUP-2025      Dunmore Vets              20 Nov 2026             855.00

  ----------------------------------------------------------------------------
  NOT PAID                                                        855.00
```

## The policy

The merchant's own rules live in `AuditPolicy`:

| Setting | What it decides |
| --- | --- |
| `minimum_amount` | Payments below this are not chased. A duplicate of a trivial amount is not worth the time. |
| `write_off_days` | How long after the due date an invoice is too old to chase. |
| `duplicate_tolerance` | How close two payments have to be, in pounds, to be called a duplicate. |
| `duplicate_window_days` | How many days apart two payments have to be to count as separate payments. |
| `cost_of_cash` | The cost of the cash for a year, used to judge early payment discounts. |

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

The four reports are `render_summary`, `render_findings`,
`render_breaks` and `render_unpaid`. Each one fits a 78-column page.

## Running it

```
make test     # run the tests
make demo     # run the demo
make lint     # check the style
```

## The tests

The suite is 55 tests, and every defect found while building this is
guarded by one of them. `check_audit_regressions.py` proves it: it
breaks the source in each of the seventeen ways it was broken while
being built, and checks that the suite catches every one.

```
$ python check_audit_regressions.py
baseline: suite passes
  caught      a duplicated invoice is reported as unpaid again
  caught      the invoiced total counts the surviving list again
  caught      the paid total counts the surviving list again
  caught      a reference claims an invoice belonging to another supplier again
  caught      a duplicate pair is matched to two invoices again
  caught      the duplicate window is ignored again
  caught      a reversed duplicate is not worth chasing first again
  caught      a finding below the threshold is not put last again
  caught      a disputed invoice is reported as unpaid again
  caught      an invoice too old to chase is reported as unpaid again
  caught      a card payment is treated as irreversible again
  caught      a short payment is not treated as a break again
  caught      the recoverable total counts the lost duplicates as well again
  caught      the report is wider than the page again
  caught      the recoverable and the lost money are added together again
  caught      the money owed to suppliers is called money at stake again
  caught      a figure that came out at zero is shown again

every defect found while building this is guarded by a test
```

A test that cannot fail on the broken code is not guarding anything, so
each of those reverts is checked to actually change the behaviour. Two
of the reverts were caught red-handed doing nothing: the test for the
order of the findings passed with the reversibility rule removed,
because the card duplicate happened to be paid first and so was found
first; and the test for the chasing threshold passed without the
threshold, because the amounts it used already ordered the same way.
Both tests were rewritten to use cases where the two rules disagree.
