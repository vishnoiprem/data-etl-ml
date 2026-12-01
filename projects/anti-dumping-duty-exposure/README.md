# anti-dumping-duty-exposure

An anti-dumping duty is a percentage of the **declared value** of the
goods. That makes it different from an ordinary duty in one important
way: **the base is a number the business chooses**, at least until the
authority decides otherwise.

A business that has been declaring its goods cheaply is exposed on a
much larger base than it thinks it is. And the deposit it paid at the
border is not the number it will finally be charged.

This tool works out what an anti-dumping order will cost, what is
still exposed, and what has to be done about it.

```
pip install -e ".[dev]"
python3 -m pytest
python3 scripts/run_demo.py
```

## What it does

It takes a set of anti-dumping orders and the shipments made against
them, and works out, for each shipment:

- the **duty** the authority will assess, on the authority's value and
  not the declared one;
- the **money already put up** against it — the cash deposit collected
  at the border plus anything already paid;
- what is **still owed**;
- whether the **declaration can be used at all**, or whether the
  authority's value is so far above it that the paperwork has to be
  sorted out before the goods move.

## The rules it works by

1. **A rate is a rate on a base, and the base is stated every time.**
   The declared value and the authority's value are two different
   numbers on two different bases. A report that shows one of them
   without saying which is not a report a customs bill can be checked
   against.

2. **The cash deposit rate and the final rate are different numbers.**
   The cash deposit is collected at the border on the declared value.
   The final rate is what the authority assesses on its own valuation.
   Applying the cash deposit rate and stopping there tells the business
   the least bad of the two numbers.

3. **The money already paid is money put up.** What is still owed is
   the final duty less the cash deposit *and* anything already paid
   against it. Measuring the cover against the deposit alone reports a
   properly-deposited shipment as an exposure.

4. **A capped measure is charged at two rates.** The units under the
   cap get the low rate and the units over it get the full rate, so
   the duty on a shipment that crosses a cap is not one rate times one
   quantity. The report shows the two halves apart.

5. **The cap is for the period, not for the shipment.** Whatever
   earlier shipments used comes off it first, so the shipment that
   crosses the cap carries the whole difference rather than a share of
   it.

6. **A declaration the authority has not valued is still dutiable.**
   The declaration is the base until the authority says otherwise.
   An order with no valuation yet is not an order with no duty.

7. **A shipment below the de minimis value is not dutiable at all.** No
   duty, no deposit, nothing owed. A tool that charges duty on it is
   inventing a cost.

8. **A declaration the authority will not accept is a different kind of
   problem.** When the authority's value is far enough above the
   declaration, the issue is not the arithmetic, it is the
   paperwork, and the goods cannot move on that declaration.

9. **The report and the arithmetic agree.** Every figure in the report
   is the figure the engine worked out, and the reason given is the
   reason the verdict was reached.

## What it looks like

```
THE ORDERS
  5 shipments

  5 shipments, 4 of them worth acting on
  344,880.00 is still owed on top of the deposits
  the worst of them is critical

WHAT NEEDS ATTENTION
  AD-1003 - the 165,000.00 put up against the final duty of 364,000.00 does not cover it, so 199,000.00 is still owed. 2,000 units are under the cap of 10,000 and 4,000 are over it, so the two are charged at different rates
  AD-1005 - the authority has valued the goods at 320,000.00 against a declared 200,000.00, which is 1.60 times the declaration, so the declaration cannot be used
  AD-1001 - the 2,400.00 put up against the final duty of 14,280.00 does not cover it, so 11,880.00 is still owed.
  AD-1002 - the 100,000.00 put up against the duty of 120,000.00 leaves 20,000.00 still owed, and the authority has valued the goods at 600,000.00 against a declared 500,000.00, which is 1.20 times the declaration, so the duty will be assessed on the larger base

WHAT TO DO
  AD-1003 - set aside 199,000.00 for the part of the assessment the deposit does not reach, and ask the exporter to confirm the price basis before the next shipment
  AD-1005 - do not ship on this declaration -- get the exporter's price records and the authority's valuation reconciled before the goods move, because the authority will not accept the declaration
  AD-1001 - set aside 11,880.00 for the part of the assessment the deposit does not reach, and ask the exporter to confirm the price basis before the next shipment
  AD-1002 - set aside 20,000.00 for the part of the duty the deposit does not reach, and check the declared value against the authority's before the next shipment, because the duty is assessed on the larger number

WHAT THE STATUSES MEAN
  repricing            the authority's value is so far above the declaration that the declaration cannot be used
  exposure             the money put up against the duty does not reach the assessment
  under_deposited      the money put up against the duty mostly reaches it, but the base is wrong
  clear                the money put up against the duty reaches it and the base is right
  unknown              not enough is known to say

WHAT THE SEVERITIES MEAN
  critical             the business is about to be presented with a bill it has not budgeted for
  high                 the exposure has to be set aside
  medium               worth watching
  low                  worth knowing, not worth acting on
  none                 nothing here is wrong
```

Every shipment in full:

```
THE SHIPMENT  AD-1003
  AD-1003  Thai Hom Mali rice
    the 165,000.00 put up against the final duty of 364,000.00 does not cover it, so 199,000.00 is still owed. 2,000 units are under the cap of 10,000 and 4,000 are over it, so the two are charged at different rates
    status                     exposure
    severity                   critical
    declared value                 3,000,000.00
    authority value                3,120,000.00
    authority over declared               1.04x
    cash deposit at 5.0%             150,000.00
    duty under the cap at 5.0%        52,000.00
    duty over the cap at 15.0%       312,000.00
    final duty                       364,000.00
    deposit already paid              15,000.00
    put up against it                165,000.00
    still owed                       199,000.00
    the duty is covered by                45.3%
    under the cap                      2,000.00 units
    over the cap                       4,000.00 units
    units                              6,000.00
    our Thai rice line
    WHAT TO DO  set aside 199,000.00 for the part of the assessment the deposit does not reach, and ask the exporter to confirm the price basis before the next shipment

THE SHIPMENT  AD-1005
  AD-1005  cold rolled steel plate
    the authority has valued the goods at 320,000.00 against a declared 200,000.00, which is 1.60 times the declaration, so the declaration cannot be used
    status                     repricing
    severity                   critical
    declared value                   200,000.00
    authority value                  320,000.00
    authority over declared               1.60x
    cash deposit at 15.0%             30,000.00
    final duty                       144,000.00
    deposit already paid                   0.00
    put up against it                 30,000.00
    still owed                       114,000.00
    the duty is covered by                20.8%
    units                                200.00
    the plate for our frames
    WHAT TO DO  do not ship on this declaration -- get the exporter's price records and the authority's valuation reconciled before the goods move, because the authority will not accept the declaration

THE SHIPMENT  AD-1001
  AD-1001  stainless steel butt weld fittings
    the 2,400.00 put up against the final duty of 14,280.00 does not cover it, so 11,880.00 is still owed.
    status                     exposure
    severity                   critical
    declared value                    24,000.00
    authority value                   34,000.00
    authority over declared               1.42x
    cash deposit at 10.0%              2,400.00
    final duty                        14,280.00
    deposit already paid                   0.00
    put up against it                  2,400.00
    still owed                        11,880.00
    the duty is covered by                16.8%
    units                              4,000.00
    the fittings we build frames with
    WHAT TO DO  set aside 11,880.00 for the part of the assessment the deposit does not reach, and ask the exporter to confirm the price basis before the next shipment

THE SHIPMENT  AD-1002
  AD-1002  aluminium sheet coils
    the 100,000.00 put up against the duty of 120,000.00 leaves 20,000.00 still owed, and the authority has valued the goods at 600,000.00 against a declared 500,000.00, which is 1.20 times the declaration, so the duty will be assessed on the larger base
    status                     under_deposited
    severity                   high
    declared value                   500,000.00
    authority value                  600,000.00
    authority over declared               1.20x
    cash deposit at 8.0%              40,000.00
    final duty                       120,000.00
    deposit already paid              60,000.00
    put up against it                100,000.00
    still owed                        20,000.00
    the duty is covered by                83.3%
    units                                500.00
    our roofing line
    WHAT TO DO  set aside 20,000.00 for the part of the duty the deposit does not reach, and check the declared value against the authority's before the next shipment, because the duty is assessed on the larger number

THE SHIPMENT  AD-1004
  AD-1004  frozen concentrated orange juice
    the 216,000.00 put up against the final duty of 216,000.00 covers it in full.
    status                     clear
    severity                   none
    declared value                 3,600,000.00
    authority value                3,600,000.00
    authority over declared               1.00x
    cash deposit at 6.0%             216,000.00
    final duty                       216,000.00
    deposit already paid                   0.00
    put up against it                216,000.00
    still owed                             0.00
    the duty is covered by               100.0%
    units                              2,000.00
    our orange juice programme
    WHAT TO DO  nothing to do
```

## The statuses

| status | what it means |
|---|---|
| `repricing` | the authority's value is so far above the declaration that the declaration cannot be used |
| `exposure` | the money put up against the duty does not reach the assessment |
| `under_deposited` | the money put up against the duty mostly reaches it, but the base is wrong |
| `clear` | the money put up against the duty reaches it and the base is right |
| `unknown` | not enough is known to say |

The severities run from `none` through `low`, `medium` and `high` to
`critical` — a business about to be presented with a bill it has not
budgeted for.

## How it is checked

The tests are not a description of the code; they are the reason the
code is believed.

```
python3 -m pytest           # 98 tests
python3 check_add_regressions.py   # 26 defects, each one put back on purpose
python3 check_add_readme.py        # the README quotes the demo's own output
```

`check_add_regressions.py` is the one that matters. It puts each of the
26 defects back into the source, one at a time, and insists that the
test suite **fails**. A defect that the suite does not notice is a
defect that is still there.

Several of those defects were found by reading the demo's output rather
than the code. The report said "the deposit covers the duty" on a
shipment with money still owed. The report labelled a capped duty with
one rate when it was two. An order the authority had not valued was
assessed at no duty at all. Each of those is now a test.

## Using it

```python
from datetime import date

from add import Order, Policy, Shipment, assess

order = Order(
    order_id="AD-1",
    description="stainless butt weld fittings",
    origin_country="China",
    tariff_code="7307.29",
    cash_deposit_rate=0.10,
    final_rate=0.42,
    authority_unit_value=8.50,
    period_start=date(2026, 1, 1),
    period_end=date(2026, 12, 31),
)

shipment = Shipment(
    order=order,
    quantity=4_000.0,
    declared_unit_value=6.00,
    deposit_paid=0.0,
    note="the fittings we build frames with",
)

policy = Policy(
    repricing_threshold=1.10,
    cover_threshold=0.80,
    credibility_threshold=1.50,
    de_minimis_value=1_000.0,
)

book = assess((shipment,), policy)

for exposure in book.exposures:
    print(exposure.order.order_id, exposure.status.value, exposure.shortfall)
```

## The policy

| setting | what it decides |
|---|---|
| `repricing_threshold` | how far the authority's value may sit above the declaration before it is called a repricing risk (1.10 by default) |
| `cover_threshold` | how much of the duty the money put up has to reach before the shipment is worth acting on (0.80) |
| `credibility_threshold` | how far above the declaration the authority's value has to be before the shipment has to be held back (1.50) |
| `de_minimis_value` | the value of the goods at or below which the authority will not investigate (0.0) |
