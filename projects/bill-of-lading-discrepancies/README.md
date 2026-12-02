# Bill of lading discrepancies

The bill of lading, the commercial invoice and the packing list all
say the same facts about a shipment. When they do not agree, the cargo
does not clear: the bank refuses to pay, or the terminal holds the
container until somebody fixes the paper.

This tool reads the documents and says which differences are
discrepancies, what each one does, and who has to fix it.

## What it does

You give it the documents of a shipment, the rules the checking bank
applies, and the policy the business runs on. It gives back:

- **which differences are discrepancies** and which are not
- **what each discrepancy does** -- holds the cargo, stops the payment,
  or only has to be corrected
- **who has to fix it** -- the carrier, the shipper, or the bank
- **how much money is at stake**, and how long there is to put it right

## The rules it applies

**A difference is not a discrepancy until the rules have been applied
to it.** The rules are not the same for every field, and a tool that
applies one rule to every field gets most of them wrong.

**A quantity can differ by a tolerance, but only when the invoice and
the other document agree with each other.** The quantity on the bill
may be up to five per cent out from the quantity on the invoice --
but only if the invoice quantity and the packing list quantity are
the same, so that the two tolerances are the same tolerance. When the
invoice and the packing list disagree with each other there is no
tolerance available at all.

**A weight can differ by a tolerance, on the same terms.**

**The number of packages is never tolerated.** The terminal counts the
packages, and the count is what the container is released against, so
the count cannot be approximate. There is no setting that turns this
tolerance on.

**A bill dated later than the invoice is a discrepancy. A bill dated
earlier is not.** The bank pays against the earlier date, so an
earlier date on the bill is not a discrepancy at all.

**The description must correspond with the invoice, not match it word
for word.** A bill that says "general cargo" where the invoice is
specific does not correspond, and the customs authority will not
release cargo it cannot identify.

**The terms of sale have to be named, with a place.** "FOB Busan" and
"CIF Oakland" are different terms, and they decide who pays for what.

## What the tool decides

| the question | the answer |
|---|---|
| Is this difference a discrepancy? | only after the rules for that field have been applied |
| What does it do? | holds the cargo, stops the payment, or only has to be corrected |
| Who has to fix it? | the carrier, the shipper, or the bank |
| How much is at stake? | the value of the goods, once, however many discrepancies there are |
| How long is there? | the cure days, from the arrival if the goods have sailed |

Two things the tool refuses to do:

- It will not call a difference inside a tolerance a discrepancy. It
  shows these differences separately, so that the reader can see the
  rules were applied rather than overlooked.
- It will not count the value of the goods twice. Several discrepancies
  holding the same cargo do not hold twice as much money.

## The output

```
THE BILL OF LADING DISCREPANCIES
========================================================================

Shipment MAEU-7781204

WHAT THE DOCUMENTS SAY
------------------------------------------------------------------------
No discrepancies. The documents agree.


WHAT THE RESOLUTIONS MEAN
------------------------------------------------------------------------
  Ask the carrier to amend.
    The bill of lading is the carrier's own document, so the
    carrier can correct it. This is the usual answer for a wrong
    date, a wrong port, or freight terms that do not agree.

  Ask the shipper to amend.
    The invoice is the shipper's own document. A description of
    the goods, a quantity, or a weight that does not agree is
    fixed by the shipper correcting the invoice, and the bill
    follows it.

  Tell the bank.
    The bank is holding the payment and will not release it
    while a discrepancy stands. A discrepancy that stops the
    payment has to be disclosed, not corrected quietly and
    hoped for.

  Accept and proceed.
    The difference is real but small enough that fixing it costs
    more than it saves.

  Nothing to do.
    The difference is inside a tolerance, or the rules say it is
    acceptable. It is not a discrepancy.

WHAT THE SEVERITIES MEAN
------------------------------------------------------------------------
  critical
    More than 100,000.00 is at stake. These have
    to be worked first.

  high
    More than 50,000.00 is at stake.

  medium
    More than 10,000.00 is at stake.

  low
    Some money is at stake. It is worth having, and it is not
    worth urgent work.

  none
    Nothing is at stake.

========================================================================

THE BILL OF LADING DISCREPANCIES
========================================================================

Shipment OOLU-3341877

WHAT THE DOCUMENTS SAY
------------------------------------------------------------------------
4 discrepancies found. The worst of them is critical.

3 of them hold the cargo, worth 185,000.00.
1 of them stops the bank paying.

The bank has 5 days to examine the documents, and the discrepancies have to be put right within 7 days.

WHAT HOLDS THE CARGO
------------------------------------------------------------------------
    the description of the goods  general cargo  vs  400 bales of woven polyester fabric, 32000 metres
    The bill of lading says 'general cargo', and the commercial invoice says '400 bales of woven polyester fabric, 32000 metres'. The cargo is held until the paper is fixed.
    Ask the shipper to amend the invoice. The commercial invoice is the shipper's own document, and the bill follows it.

    the number of packages  400 bales  vs  380 bales
    The bill of lading says '400 bales', and the commercial invoice says '380 bales'. The cargo is held until the paper is fixed.
    Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.

    the parties  Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer  vs  Avilx Textiles Ltd as seller to Northgate Retail Inc as buyer
    The bill of lading says 'Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer', and the commercial invoice says 'Avilx Textiles Ltd as seller to Northgate Retail Inc as buyer'. The cargo is held until the paper is fixed.
    Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.

The value of the goods is counted once. Several discrepancies holding the same cargo do not hold twice as much money.

WHAT STOPS THE BANK PAYING
------------------------------------------------------------------------
    the date of shipment  2026-04-08  vs  2026-04-05
    The bill of lading says '2026-04-08', and the commercial invoice says '2026-04-05'. The bank will not pay until the paper is fixed.
    Tell the bank. The bank is holding the payment and will not release it while this stands, and the carrier has to amend its own bill first.

A discrepancy that stops the payment is not a discrepancy to be quietly fixed. It has to be told to the bank.

THE DISCREPANCIES
------------------------------------------------------------------------
  the description of the goods
    the bill of lading       general cargo
    the commercial invoice   400 bales of woven polyester fabric, 32000 metres
    why it matters   The cargo is held until the paper is fixed.
    what to do       Ask the shipper to amend the invoice. The commercial invoice is the shipper's own document, and the bill follows it.
    why              The description does not correspond
    severity         critical
    money at stake   185,000.00
    days to cure     7

  the number of packages
    the bill of lading       400 bales
    the commercial invoice   380 bales
    why it matters   The cargo is held until the paper is fixed.
    what to do       Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.
    why              The number of packages is never tolerated
    severity         critical
    money at stake   185,000.00
    days to cure     7

  the date of shipment
    the bill of lading       2026-04-08
    the commercial invoice   2026-04-05
    why it matters   The bank will not pay until the paper is fixed.
    what to do       Tell the bank. The bank is holding the payment and will not release it while this stands, and the carrier has to amend its own bill first.
    why              The bill says the goods sailed later than the other document
    severity         critical
    money at stake   185,000.00
    days to cure     7

  the parties
    the bill of lading       Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer
    the commercial invoice   Avilx Textiles Ltd as seller to Northgate Retail Inc as buyer
    why it matters   The cargo is held until the paper is fixed.
    what to do       Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.
    why              The parties do not agree
    severity         critical
    money at stake   185,000.00
    days to cure     7


WHAT THE RESOLUTIONS MEAN
------------------------------------------------------------------------
  Ask the carrier to amend.
    The bill of lading is the carrier's own document, so the
    carrier can correct it. This is the usual answer for a wrong
    date, a wrong port, or freight terms that do not agree.

  Ask the shipper to amend.
    The invoice is the shipper's own document. A description of
    the goods, a quantity, or a weight that does not agree is
    fixed by the shipper correcting the invoice, and the bill
    follows it.

  Tell the bank.
    The bank is holding the payment and will not release it
    while a discrepancy stands. A discrepancy that stops the
    payment has to be disclosed, not corrected quietly and
    hoped for.

  Accept and proceed.
    The difference is real but small enough that fixing it costs
    more than it saves.

  Nothing to do.
    The difference is inside a tolerance, or the rules say it is
    acceptable. It is not a discrepancy.

WHAT THE SEVERITIES MEAN
------------------------------------------------------------------------
  critical
    More than 100,000.00 is at stake. These have
    to be worked first.

  high
    More than 50,000.00 is at stake.

  medium
    More than 10,000.00 is at stake.

  low
    Some money is at stake. It is worth having, and it is not
    worth urgent work.

  none
    Nothing is at stake.

========================================================================

THE BILL OF LADING DISCREPANCIES
========================================================================

Shipment MSCU-2210495

WHAT THE DOCUMENTS SAY
------------------------------------------------------------------------
No discrepancies. The documents agree.


DIFFERENCES THAT ARE NOT DISCREPANCIES
------------------------------------------------------------------------
    the quantity  500 cartons  vs  515 cartons
    Inside the quantity tolerance.

    the weight  22400 kg  vs  22800 kg
    Inside the weight tolerance.

    the date of shipment  2026-03-28  vs  2026-03-30
    The bill is dated no later than the other document.

These are shown so that the reader knows the rules were applied, not overlooked.

WHAT THE RESOLUTIONS MEAN
------------------------------------------------------------------------
  Ask the carrier to amend.
    The bill of lading is the carrier's own document, so the
    carrier can correct it. This is the usual answer for a wrong
    date, a wrong port, or freight terms that do not agree.

  Ask the shipper to amend.
    The invoice is the shipper's own document. A description of
    the goods, a quantity, or a weight that does not agree is
    fixed by the shipper correcting the invoice, and the bill
    follows it.

  Tell the bank.
    The bank is holding the payment and will not release it
    while a discrepancy stands. A discrepancy that stops the
    payment has to be disclosed, not corrected quietly and
    hoped for.

  Accept and proceed.
    The difference is real but small enough that fixing it costs
    more than it saves.

  Nothing to do.
    The difference is inside a tolerance, or the rules say it is
    acceptable. It is not a discrepancy.

WHAT THE SEVERITIES MEAN
------------------------------------------------------------------------
  critical
    More than 100,000.00 is at stake. These have
    to be worked first.

  high
    More than 50,000.00 is at stake.

  medium
    More than 10,000.00 is at stake.

  low
    Some money is at stake. It is worth having, and it is not
    worth urgent work.

  none
    Nothing is at stake.

========================================================================

THE BILL OF LADING DISCREPANCIES
========================================================================

Shipment TEMU-6640912

WHAT THE DOCUMENTS SAY
------------------------------------------------------------------------
2 discrepancies found. The worst of them is critical.

1 of them stops the bank paying.
1 of them only has to be corrected, at a cost of 250.00.

The bank has 5 days to examine the documents, and the discrepancies have to be put right within 7 days.

WHAT STOPS THE BANK PAYING
------------------------------------------------------------------------
    the date of shipment  2026-04-03  vs  2026-04-01
    The house bill says '2026-04-03', and the bill of lading says '2026-04-01'. The bank will not pay until the paper is fixed.
    Tell the bank. The bank is holding the payment and will not release it while this stands, and the carrier has to amend its own bill first.

A discrepancy that stops the payment is not a discrepancy to be quietly fixed. It has to be told to the bank.

WHAT ONLY HAS TO BE CORRECTED
------------------------------------------------------------------------
    the terms of sale  FOB Busan  vs  CIF Oakland
    The bill of lading says 'FOB Busan', and the commercial invoice says 'CIF Oakland'. The paper has to be corrected, but nothing stops.
    Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.

Correcting all of them costs 250.00. Nothing stops while that is done.

THE DISCREPANCIES
------------------------------------------------------------------------
  the terms of sale
    the bill of lading       FOB Busan
    the commercial invoice   CIF Oakland
    why it matters   The paper has to be corrected, but nothing stops.
    what to do       Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.
    why              The terms of sale or the named place do not agree
    severity         low
    money at stake   250.00
    days to cure     7

  the date of shipment
    the house bill       2026-04-03
    the bill of lading   2026-04-01
    why it matters   The bank will not pay until the paper is fixed.
    what to do       Tell the bank. The bank is holding the payment and will not release it while this stands, and the carrier has to amend its own bill first.
    why              The bill says the goods sailed later than the other document
    severity         critical
    money at stake   185,000.00
    days to cure     7


WHAT THE RESOLUTIONS MEAN
------------------------------------------------------------------------
  Ask the carrier to amend.
    The bill of lading is the carrier's own document, so the
    carrier can correct it. This is the usual answer for a wrong
    date, a wrong port, or freight terms that do not agree.

  Ask the shipper to amend.
    The invoice is the shipper's own document. A description of
    the goods, a quantity, or a weight that does not agree is
    fixed by the shipper correcting the invoice, and the bill
    follows it.

  Tell the bank.
    The bank is holding the payment and will not release it
    while a discrepancy stands. A discrepancy that stops the
    payment has to be disclosed, not corrected quietly and
    hoped for.

  Accept and proceed.
    The difference is real but small enough that fixing it costs
    more than it saves.

  Nothing to do.
    The difference is inside a tolerance, or the rules say it is
    acceptable. It is not a discrepancy.

WHAT THE SEVERITIES MEAN
------------------------------------------------------------------------
  critical
    More than 100,000.00 is at stake. These have
    to be worked first.

  high
    More than 50,000.00 is at stake.

  medium
    More than 10,000.00 is at stake.

  low
    Some money is at stake. It is worth having, and it is not
    worth urgent work.

  none
    Nothing is at stake.

========================================================================

THE BILL OF LADING DISCREPANCIES
========================================================================

Shipment TEMU-6640912
The goods have sailed. The days to cure are counted
from the arrival, not from today.

WHAT THE DOCUMENTS SAY
------------------------------------------------------------------------
2 discrepancies found. The worst of them is critical.

1 of them stops the bank paying.
1 of them only has to be corrected, at a cost of 250.00.

The bank has 5 days to examine the documents, and the discrepancies have to be put right within 30 days.

WHAT STOPS THE BANK PAYING
------------------------------------------------------------------------
    the date of shipment  2026-04-03  vs  2026-04-01
    The house bill says '2026-04-03', and the bill of lading says '2026-04-01'. The bank will not pay until the paper is fixed.
    Tell the bank. The bank is holding the payment and will not release it while this stands, and the carrier has to amend its own bill first.

A discrepancy that stops the payment is not a discrepancy to be quietly fixed. It has to be told to the bank.

WHAT ONLY HAS TO BE CORRECTED
------------------------------------------------------------------------
    the terms of sale  FOB Busan  vs  CIF Oakland
    The bill of lading says 'FOB Busan', and the commercial invoice says 'CIF Oakland'. The paper has to be corrected, but nothing stops.
    Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.

Correcting all of them costs 250.00. Nothing stops while that is done.

THE DISCREPANCIES
------------------------------------------------------------------------
  the terms of sale
    the bill of lading       FOB Busan
    the commercial invoice   CIF Oakland
    why it matters   The paper has to be corrected, but nothing stops.
    what to do       Ask the carrier to amend the bill. The bill of lading is the carrier's own document, so the carrier can correct it.
    why              The terms of sale or the named place do not agree
    severity         low
    money at stake   250.00
    days to cure     30

  the date of shipment
    the house bill       2026-04-03
    the bill of lading   2026-04-01
    why it matters   The bank will not pay until the paper is fixed.
    what to do       Tell the bank. The bank is holding the payment and will not release it while this stands, and the carrier has to amend its own bill first.
    why              The bill says the goods sailed later than the other document
    severity         critical
    money at stake   185,000.00
    days to cure     30


WHAT THE RESOLUTIONS MEAN
------------------------------------------------------------------------
  Ask the carrier to amend.
    The bill of lading is the carrier's own document, so the
    carrier can correct it. This is the usual answer for a wrong
    date, a wrong port, or freight terms that do not agree.

  Ask the shipper to amend.
    The invoice is the shipper's own document. A description of
    the goods, a quantity, or a weight that does not agree is
    fixed by the shipper correcting the invoice, and the bill
    follows it.

  Tell the bank.
    The bank is holding the payment and will not release it
    while a discrepancy stands. A discrepancy that stops the
    payment has to be disclosed, not corrected quietly and
    hoped for.

  Accept and proceed.
    The difference is real but small enough that fixing it costs
    more than it saves.

  Nothing to do.
    The difference is inside a tolerance, or the rules say it is
    acceptable. It is not a discrepancy.

WHAT THE SEVERITIES MEAN
------------------------------------------------------------------------
  critical
    More than 100,000.00 is at stake. These have
    to be worked first.

  high
    More than 50,000.00 is at stake.

  medium
    More than 10,000.00 is at stake.

  low
    Some money is at stake. It is worth having, and it is not
    worth urgent work.

  none
    Nothing is at stake.

========================================================================
```

## What the resolutions mean

**Ask the carrier to amend.** The bill of lading is the carrier's own
document, so the carrier can correct it. This is the usual answer for
a wrong date, a wrong port, or freight terms that do not agree.

**Ask the shipper to amend.** The invoice is the shipper's own
document. A description of the goods, a quantity, or a weight that
does not agree is fixed by the shipper correcting the invoice, and the
bill follows it.

**Tell the bank.** The bank is holding the payment and will not
release it while a discrepancy stands. A discrepancy that stops the
payment has to be disclosed, not corrected quietly and hoped for.

**Accept and proceed.** The difference is real but small enough that
fixing it costs more than it saves.

**Nothing to do.** The difference is inside a tolerance, or the rules
say it is acceptable. It is not a discrepancy.

## What the severities mean

The severity is cut on the money that can still be saved.

**critical.** More than the critical value is at stake. These have to
be worked first.

**high.** More than the high value is at stake.

**medium.** More than the medium value is at stake.

**low.** Some money is at stake. It is worth having, and it is not
worth urgent work.

**none.** Nothing is at stake.

## Running it

```
python3 scripts/run_demo.py
```

## Using it

```python
from datetime import date

from bld import (
    DocumentKind, FieldKind, Policy, Rules, Shipment, Value,
    assess, render_report,
)

rules = Rules(
    quantity_tolerance_pct=5.0,
    weight_tolerance_pct=5.0,
    later_date_is_discrepancy=True,
    description_must_correspond=True,
    incoterm_must_be_named=True,
    examination_days=5,
    cure_days=7,
    critical_value=100_000.0,
    high_value=50_000.0,
    medium_value=10_000.0,
    amendment_cost=250.0,
)

policy = Policy(
    as_at=date(2026, 4, 15),
    rules=rules,
    shipment_has_sailed=False,
    cargo_value=185_000.0,
)

shipment = Shipment(
    reference="OOLU-3341877",
    master_bill=(
        Value(
            kind=DocumentKind.BILL_OF_LADING,
            field=FieldKind.PACKAGES,
            value="400 bales",
        ),
    ),
    house_bill=(),
    invoice=(
        Value(
            kind=DocumentKind.COMMERCIAL_INVOICE,
            field=FieldKind.PACKAGES,
            value="380 bales",
        ),
    ),
    packing_list=(
        Value(
            kind=DocumentKind.PACKING_LIST,
            field=FieldKind.PACKAGES,
            value="380 bales",
        ),
    ),
)

assessments = assess(shipment, policy)
print(render_report(assessments, policy, shipment, policy.rules))
```

## Checks

```
make check
```

- `make test` runs the tests.
- `make regressions` breaks each rule on purpose and checks that a test
  notices. A test that cannot fail on the broken code is not guarding
  anything.
- `make readme` checks that this file quotes the tool's own output,
  character for character.
