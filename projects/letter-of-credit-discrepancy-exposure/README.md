# Letter of Credit Discrepancy Exposure

A tool that reads a book of letter of credit presentations, works out
what the bank will refuse, and says what the business should do about
each one.

An importer pays for goods by letter of credit. The bank checks the
documents against the terms of the credit before it pays, and if the
documents do not match the credit it says so. When the bank says so,
the importer has two choices: get the discrepancy waived, or pay the
goods straight away.

Paying straight away is not free. The whole point of a letter of
credit is that the importer does not pay until the documents are in
order, so pulling the payment forward costs the importer the use of the
money for the period it has been pulled forward. On a big credit that
is worth more than the fee for a waiver, and on a small one it is worth
less. This tool works out which side of that line each credit falls on.

## What it does

It takes a book of presentations and the business's own assumptions,
and for each presentation it works out:

- what the bank will notice is wrong with it
- whether each of those things can be waved through
- what it costs to pay the goods straight away
- what it costs to get the discrepancies waived
- which of the two is the cheaper way out

It then writes a report a trade finance reader can act on, and a block
per credit for whoever has to deal with that credit.

## The checks

**The documents.** The credit names the documents it calls for. A
document that is not in the folder is a discrepancy in itself: the
bank will not pay a presentation that is missing a document the credit
names. A missing document is not also a mismatch — it has no wording
and no port to be wrong about.

**The wording.** Where the credit says what a document must carry, the
bank compares what the document carries with what the credit says. A
certificate of origin that says "Made in Cambodia" on a credit that
calls for "Made in Vietnam" is a discrepancy.

**The port.** Where the credit names the port the goods must ship
from, the bill of lading is checked against it.

**The amount.** The bank pays against the face of the credit, so an
invoice for a different figure is a difference the bank will notice.

**The dates.** Three of them. The documents must be presented before
the credit expires. The invoice must be dated no later than the expiry
date, whatever date the papers were handed in. The goods must have
shipped by the credit's last shipment date.

## What the tool decides

**Whether a credit can be presented at all.** Some discrepancies
cannot be waived, because there is nothing left to waive them against:

- **An expired credit.** The bank's obligation to pay ends when the
  credit expires. A presentation handed in after that is not a
  discrepancy to be waived; it is a presentation the bank must refuse.
- **A late shipment outside the window.** A late shipment can usually
  be waived, but only within a fixed number of days of the credit's
  last shipment date. Past that the bank must refuse the presentation
  whatever the applicant says. The window is a deadline and not a
  formality.

**Whether a waiver can be asked for in time.** A waiver has to be in
the bank's hands before the credit expires. If the bank could not
answer before the credit runs out, there is no point asking, and the
credit is not presented at all.

**Which way out is cheaper.** Paying now costs the use of the money
for the payment period, plus the bank's handling charge. Getting the
discrepancies waived costs the bank's waiver charge, plus the delay
while the bank considers each discrepancy, plus the use of the money
for that longer period. On a big credit the money saved is worth more
than the fees; on a small one it is not. The tool compares the two and
says which is cheaper.

**How much a credit is worth worrying about.** The band is cut on the
**face value of the credit**, not on the cost of paying it early. This
is worth being explicit about, because the cost looks like the more
obvious thing to band on and it is the wrong one. The cost of paying
early is the financing rate applied to the credit for the payment
period, so it is a small percentage of the credit's value by
construction — eight percent of ninety days is about two percent. Band
on that and a credit would have to be worth millions before it could be
called critical, and every real credit would come out "low". The bands
would be measuring the business's financing rate rather than the size
of the problem.

## The output

The report from `python3 scripts/run_demo.py`:

```
LETTER OF CREDIT DISCREPANCY EXPOSURE

  9 credits presented
  2 of them cannot be presented at all
  4 of them are worth getting waived
  1 of them are cheaper to pay now
  2 of them are clean
  the worst of them is critical
  31,011.78 is what it costs to pay the 5 discrepant credits straight away
  8,476.99 is what it costs to get the same 5 credits' discrepancies waived instead
  the discrepancies on the book are: 2 missing_document, 3 mismatch, 1 expired, 2 late_shipment

WHAT NEEDS ATTENTION
  LC-2025-0451  875,000.00  critical  get it waived  missing_document
  LC-2025-0388  320,000.00  high  get it waived  missing_document
  LC-2025-0472  265,000.00  high  do not present it  expired
  LC-2025-0298  95,000.00  medium  get it waived  mismatch
  LC-2025-0558  58,000.00  medium  do not present it  late_shipment
  LC-2025-0513  42,000.00  medium  get it waived  late_shipment
  LC-2025-0620  12,000.00  low  pay now  mismatch

WHAT TO DO
  LC-2025-0451
    Get it waived.
      The credit calls for an insurance policy and no insurance policy was presented. The bank will not pay a presentation that is missing a document the credit names.
      WHAT TO DO        Get an insurance policy on the file and present it with the rest, or ask the bank to waive the omission.
  LC-2025-0388
    Get it waived.
      The credit calls for a certificate of origin and no certificate of origin was presented. The bank will not pay a presentation that is missing a document the credit names.
      WHAT TO DO        Get a certificate of origin on the file and present it with the rest, or ask the bank to waive the omission.
  LC-2025-0472
    Do not present it.
      The credit expired on 2025-11-30 and the documents were presented on 2025-12-14, 14 days after it. The bank's obligation to pay under the credit ends when the credit expires, so there is nothing left to waive this against.
      WHAT TO DO        Do not present against this credit. Settle the goods another way and tell the bank the credit will not be used.
  LC-2025-0298
    Get it waived.
      The certificate of origin carries the wording 'Made in Cambodia' and the credit calls for 'Made in Vietnam'. The bank compares the two and will not pay a document that says something else.
      WHAT TO DO        Have the certificate of origin reissued with the wording 'Made in Vietnam', or ask the bank to waive the difference.
      The bill of lading says the goods shipped from Cat Lai and the credit calls for Haiphong. The bank checks the port against the credit.
      WHAT TO DO        Have the bill of lading reissued showing Haiphong, or ask the bank to waive the difference.
  LC-2025-0558
    Do not present it.
      The goods shipped on 2025-12-26, 31 days after the latest shipment date of 2025-11-25. A late shipment can only be waived up to 21 days after that date, which is 2025-12-16. This one is outside the window, so the bank must refuse it.
      WHAT TO DO        Do not present against this credit. The late shipment cannot be waived and the bank will refuse the presentation.
  LC-2025-0513
    Get it waived.
      The goods shipped on 2025-12-12, 11 days after the latest shipment date of 2025-12-01. A late shipment can still be waived up to 21 days after that date, which is 2025-12-22, and this one is inside that window.
      WHAT TO DO        Ask the bank to waive the late shipment, and do it before 2025-12-22.
  LC-2025-0620
    Pay now.
      The invoice is for 14,500.00 and the credit is for 12,000.00. The bank pays against the face of the credit, so a difference here is a difference the bank will notice.
      WHAT TO DO        Have the invoice corrected to 12,000.00, or ask the bank to waive the difference.
```

And a block for each credit under the heading `THE CREDITS`, so whoever
has to deal with one does not have to find it in the list. The two
credits on the book that come out clean are `LC-2025-0417` and
`LC-2025-0664`: on both the documents match the credit, the bank will
pay on the credit's own terms, and there is nothing at stake at all —
no money is pulled forward and nothing is waived.

```
  LC-2025-0451
    amount           875,000.00
    goods            Industrial machinery
    expires          2026-04-30
    latest shipment  2026-02-15
    presented on     2026-03-04
    shipped on       2026-02-10
    discrepancies    1
    pay now          18,010.27
    get it waived    2,108.90
    verdict          get it waived
    discrepancy         missing_document
      The credit calls for an insurance policy and no insurance policy was presented. The bank will not pay a presentation that is missing a document the credit names.
      WHAT TO DO        Get an insurance policy on the file and present it with the rest, or ask the bank to waive the omission.
```

## What the discrepancies mean

The report's key, under the heading `WHAT THE DISCREPANCIES MEAN`:

```
  missing_document             a document the credit calls for was not presented
  mismatch                     a document says something other than what the credit says
  expired                      the documents were presented after the credit expired
  late_shipment                the goods shipped after the credit's last date
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is behind this credit
  high         a meaningful amount is behind this credit
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_dlc_regressions.py   # prove the tests guard the defects
python3 check_dlc_readme.py        # prove the README quotes the demo
```

`check_dlc_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The settings

The business's own assumptions live in `Policy` — the financing rate,
the bank's discrepancy charge, the waiver charge, the days the bank
takes over a waiver, the days it takes to pay, and the values the
severity bands are cut at. They are facts about the business and about
the bank's terms, not about the law, and they are the numbers the
report is written against.

## Using it

```python
from dlc import Book, assess, render_report

book = Book(presentations=presentations, policy=policy)
assessments = assess(book)
print(render_report(assessments, book.policy))
```

## Layout

```
src/dlc/model.py     the credits, the documents, and the policy
src/dlc/engine.py    the judgement: the discrepancies, the costs, the verdict
src/dlc/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
