# Duty Drawback Recovery

A business imports goods, pays duty on them, and exports them. The
duty it paid is, in principle, **refundable**. Nobody refunds it
automatically: it has to be **claimed**, against the right import, on
the right evidence, and **within a window**.

Every one of those can go wrong, and each one costs money in a
different way:

- a claim that was **never made** is money that was overpaid and never
  collected;
- a claim that was made and **refused** is money at risk, and it can
  usually be appealed;
- a claim made on the **wrong import**, or for more than the duty
  actually paid, does not simply come back less — it comes back
  **nothing**, because the whole claim is wrong; and
- a claim made **too late** is money the business will never see
  again, and the window closes without saying so.

This tool works out, for each export, what duty was paid on the import
behind it, how much of that duty the export is entitled to claim back,
whether that claim is still worth making, and what to do about it.

## What it does

Give it a book of exports and it says:

- what duty was **paid** on the import, and how much of that import
  **went into** this export;
- how much duty the export is **entitled to claim**, under which of
  the three drawback schemes;
- whether the claim has been **made**, **allowed**, **refused**, or
  **appealed**;
- whether the **window has closed**, and when it closed;
- how much of the duty has been **claimed more than once** — which is
  the figure that gets a whole claim refused, so it is reported rather
  than quietly trimmed;
- how much comes back after the **cost of claiming** and the **share of
  claims that succeed**; and
- whether the money is **worth chasing**, given the business's own
  threshold.

## The three schemes

Three schemes, and they do not refund the same proportion of the duty:

| scheme | what it is | what comes back |
|---|---|---|
| unused merchandise | the imported goods were exported **unused** | 99% of the duty paid |
| manufacturing | the imported goods were **used to make** the exported goods | the duty actually paid |
| substitution | the exported goods **replace** the imported ones commercially | the duty actually paid |

The unused merchandise scheme keeps a **retention**. It refunds most of
the duty, not all of it, and a tool that reports 100% over-promises by
that margin on every claim it makes under that scheme.

## What the tool decides

Six questions, in this order, because the order matters:

1. **Is there an import behind this export?** Goods that were never
   imported have no duty to draw back.
2. **Was duty actually paid on it?** An import that carried no duty
   has nothing to refund, whatever the rate says it should have been.
3. **Is the window still open?** The window runs from the export date.
   A claim filed after it is not entertained at all, and an export
   whose window has closed and was never claimed is money the business
   will never see again.
4. **How much of the duty may this export claim?** The duty paid on
   the import, times the share of that import that went into this
   export — never more than the duty actually paid.
5. **Has the duty been claimed twice?** The duty on an import can only
   be drawn back **once**. Two exports drawing on one import between
   them claim the same money twice, and a claim that does not add up is
   refused in full. The excess is reported, not trimmed.
6. **Is it worth chasing?** The business's own threshold decides this,
   and only this.

## The output

This is the tool's own output, copied from `scripts/run_demo.py`:

DUTY DRAWBACK RECOVERY

  9 exports in the book
  4 of them worth acting on
  the worst of them is high
  15,560.00 of duty can still be drawn back
  3,120.00 has been claimed and is in flight
  34,700.00 of duty has been claimed in total
  1,500.00 of duty has been claimed more than once

WHAT NEEDS ATTENTION
  DDR-1  1,184.00  recoverable  low
  DDR-3  3,800.00  recoverable  medium
  DDR-4  5,936.00  appealable  high
  DDR-8  4,640.00  appealable  medium

WHAT TO DO
  DDR-1  File the unused merchandise drawback claim and set aside 1,184.00 if it is allowed. The duty being claimed is 2,000.00.
  DDR-3  File the manufacturing drawback claim and set aside 3,800.00 if it is allowed. The duty being claimed is 5,250.00.
  DDR-4  Appeal the refusal of the drawback claim, and gather the import and export evidence the appeal will ask for.
  DDR-8  Appeal the refusal of the drawback claim, and gather the import and export evidence the appeal will ask for.

WHAT THE STATUSES MEAN
  recovered             the drawback was claimed and allowed -- the money is back
  recoverable           the goods were exported and the duty can be claimed back
  recoverable_claimed   the drawback can be claimed and a claim has been filed
  appealable            the claim was filed and refused -- it can be appealed
  appealable_appealed   the refusal has been appealed and the appeal is in flight
  no_source_import      there is no import to draw back against
  no_duty_paid          the import was dutiable but no duty was paid on it
  expired               the claim was filed too late to be entertained
  unknown               not enough is known to say

WHAT THE SEVERITIES MEAN
  critical     a lot of money can be drawn back
  high         a meaningful amount can be drawn back
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong

<!--SHIP-->
THE EXPORTS
  DDR-1  cotton shirts, 4,000 units
    status              recoverable
    severity            low
    basis               unused_merchandise
    destination         United States
    export value        180,000.00
    import              cotton fabric, greige
    tariff code         5208.32
    origin              India
    import value        50,000.00
    share used          40.0%
    refund rate         99.0%
    duty paid on import 5,000.00
    duty claimed        2,000.00
    duty allowed        2,000.00
    duty recoverable    1,980.00
    net recovery        1,184.00
    The goods were exported and the duty paid on the import was 5,000.00. 40.0 per cent of the import went into this export, so the claim is made on that share of the duty.
    WHAT TO DO          File the unused merchandise drawback claim and set aside 1,184.00 if it is allowed. The duty being claimed is 2,000.00.

  DDR-2  assembled control boards
    status              recovered
    severity            none
    basis               manufacturing
    destination         Germany
    export value        420,000.00
    import              circuit boards, unpopulated
    tariff code         8534.00
    origin              Taiwan
    import value        200,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 16,000.00
    duty claimed        16,000.00
    duty allowed        16,000.00
    duty recoverable    16,000.00
    net recovery        12,400.00
    The drawback was claimed and allowed. The duty has been refunded and there is nothing to get back.
    WHAT TO DO          Nothing to do. Keep the claim on file in case the refund is checked.

  DDR-3  stamped steel brackets
    status              recoverable
    severity            medium
    basis               manufacturing
    destination         Vietnam
    export value        95,000.00
    import              industrial press, 200 tonne
    tariff code         8462.30
    origin              Germany
    import value        300,000.00
    share used          25.0%
    refund rate         100.0%
    duty paid on import 21,000.00
    duty claimed        5,250.00
    duty allowed        5,250.00
    duty recoverable    5,250.00
    net recovery        3,800.00
    The goods were exported and the duty paid on the import was 21,000.00. 25.0 per cent of the import went into this export, so the claim is made on that share of the duty.
    WHAT TO DO          File the manufacturing drawback claim and set aside 3,800.00 if it is allowed. The duty being claimed is 5,250.00.

  DDR-4  filled beverage cans
    status              appealable
    severity            high
    basis               unused_merchandise
    destination         Philippines
    export value        64,000.00
    import              aluminium cans
    tariff code         7612.10
    origin              Malaysia
    import value        80,000.00
    share used          100.0%
    refund rate         99.0%
    duty paid on import 8,000.00
    duty claimed        8,000.00
    duty allowed        8,000.00
    duty recoverable    7,920.00
    net recovery        5,936.00
    The drawback was claimed and refused, so it can be appealed. The refusal was: the export entry did not reference the import entry
    WHAT TO DO          Appeal the refusal of the drawback claim, and gather the import and export evidence the appeal will ask for.

  DDR-5  hand sanitiser, 12,000 bottles
    status              appealable_appealed
    severity            medium
    basis               substitution
    destination         Singapore
    export value        72,000.00
    import              isopropyl alcohol, 99.8%
    tariff code         2905.11
    origin              Germany
    import value        40,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 4,400.00
    duty claimed        4,400.00
    duty allowed        4,400.00
    duty recoverable    4,400.00
    net recovery        3,120.00
    The drawback was claimed and refused. The refusal has been appealed and the appeal is in flight.
    WHAT TO DO          Chase the appeal already made. Set aside 3,120.00 if it is allowed.

  DDR-6  remelted aluminium billet
    status              no_duty_paid
    severity            none
    basis               manufacturing
    destination         Vietnam
    export value        118,000.00
    import              recycled aluminium ingot
    tariff code         7601.10
    origin              Indonesia
    import value        120,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 0.00
    duty claimed        0.00
    duty allowed        0.00
    duty recoverable    0.00
    No duty was paid on the import of recycled aluminium ingot, so there is nothing to draw back.
    WHAT TO DO          Nothing to do. No duty was paid on the import, so there is nothing to draw back.

  DDR-7  household furniture, flat packed
    status              no_source_import
    severity            none
    basis               unused_merchandise
    destination         United Kingdom
    export value        210,000.00
    share used          100.0%
    refund rate         99.0%
    duty paid on import 0.00
    duty claimed        0.00
    duty allowed        0.00
    duty recoverable    0.00
    This export does not name an import, so there is no duty to draw back against.
    WHAT TO DO          Nothing to do. There is no duty to draw back.

  DDR-8  gearbox housings, cast iron
    status              appealable
    severity            medium
    basis               manufacturing
    destination         Poland
    export value        140,000.00
    import              tapered roller bearings
    tariff code         8482.10
    origin              Japan
    import value        90,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 6,300.00
    duty claimed        6,300.00
    duty allowed        6,300.00
    duty recoverable    6,300.00
    net recovery        4,640.00
    The drawback was claimed and refused, so it can be appealed. The refusal was: the export entry was not linked to the import entry
    WHAT TO DO          Appeal the refusal of the drawback claim, and gather the import and export evidence the appeal will ask for.

  DDR-9  cotton shirts, 6,000 units
    status              expired
    severity            none
    basis               unused_merchandise
    destination         Canada
    export value        270,000.00
    import              cotton fabric, greige
    tariff code         5208.32
    origin              India
    import value        50,000.00
    share used          90.0%
    refund rate         99.0%
    duty paid on import 5,000.00
    duty claimed        4,500.00
    over-claimed        1,500.00
    duty allowed        3,000.00
    duty recoverable    2,970.00
    The window for claiming this drawback closed on 2025-11-30 and no claim was made, so the duty cannot be drawn back.
    WHAT TO DO          Nothing to do. The window for claiming this drawback has closed, and no claim was made in time.

<!--SHIP-->
THE EXPORTS
  DDR-1  cotton shirts, 4,000 units
    status              recoverable
    severity            low
    basis               unused_merchandise
    destination         United States
    export value        180,000.00
    import              cotton fabric, greige
    tariff code         5208.32
    origin              India
    import value        50,000.00
    share used          40.0%
    refund rate         99.0%
    duty paid on import 5,000.00
    duty claimed        2,000.00
    duty allowed        2,000.00
    duty recoverable    1,980.00
    net recovery        1,184.00
    The goods were exported and the duty paid on the import was 5,000.00. 40.0 per cent of the import went into this export, so the claim is made on that share of the duty.
    WHAT TO DO          File the unused merchandise drawback claim and set aside 1,184.00 if it is allowed. The duty being claimed is 2,000.00.

  DDR-2  assembled control boards
    status              recovered
    severity            none
    basis               manufacturing
    destination         Germany
    export value        420,000.00
    import              circuit boards, unpopulated
    tariff code         8534.00
    origin              Taiwan
    import value        200,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 16,000.00
    duty claimed        16,000.00
    duty allowed        16,000.00
    duty recoverable    16,000.00
    net recovery        12,400.00
    The drawback was claimed and allowed. The duty has been refunded and there is nothing to get back.
    WHAT TO DO          Nothing to do. Keep the claim on file in case the refund is checked.

  DDR-3  stamped steel brackets
    status              recoverable
    severity            medium
    basis               manufacturing
    destination         Vietnam
    export value        95,000.00
    import              industrial press, 200 tonne
    tariff code         8462.30
    origin              Germany
    import value        300,000.00
    share used          25.0%
    refund rate         100.0%
    duty paid on import 21,000.00
    duty claimed        5,250.00
    duty allowed        5,250.00
    duty recoverable    5,250.00
    net recovery        3,800.00
    The goods were exported and the duty paid on the import was 21,000.00. 25.0 per cent of the import went into this export, so the claim is made on that share of the duty.
    WHAT TO DO          File the manufacturing drawback claim and set aside 3,800.00 if it is allowed. The duty being claimed is 5,250.00.

  DDR-4  filled beverage cans
    status              appealable
    severity            high
    basis               unused_merchandise
    destination         Philippines
    export value        64,000.00
    import              aluminium cans
    tariff code         7612.10
    origin              Malaysia
    import value        80,000.00
    share used          100.0%
    refund rate         99.0%
    duty paid on import 8,000.00
    duty claimed        8,000.00
    duty allowed        8,000.00
    duty recoverable    7,920.00
    net recovery        5,936.00
    The drawback was claimed and refused, so it can be appealed. The refusal was: the export entry did not reference the import entry
    WHAT TO DO          Appeal the refusal of the drawback claim, and gather the import and export evidence the appeal will ask for.

  DDR-5  hand sanitiser, 12,000 bottles
    status              appealable_appealed
    severity            medium
    basis               substitution
    destination         Singapore
    export value        72,000.00
    import              isopropyl alcohol, 99.8%
    tariff code         2905.11
    origin              Germany
    import value        40,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 4,400.00
    duty claimed        4,400.00
    duty allowed        4,400.00
    duty recoverable    4,400.00
    net recovery        3,120.00
    The drawback was claimed and refused. The refusal has been appealed and the appeal is in flight.
    WHAT TO DO          Chase the appeal already made. Set aside 3,120.00 if it is allowed.

  DDR-6  remelted aluminium billet
    status              no_duty_paid
    severity            none
    basis               manufacturing
    destination         Vietnam
    export value        118,000.00
    import              recycled aluminium ingot
    tariff code         7601.10
    origin              Indonesia
    import value        120,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 0.00
    duty claimed        0.00
    duty allowed        0.00
    duty recoverable    0.00
    No duty was paid on the import of recycled aluminium ingot, so there is nothing to draw back.
    WHAT TO DO          Nothing to do. No duty was paid on the import, so there is nothing to draw back.

  DDR-7  household furniture, flat packed
    status              no_source_import
    severity            none
    basis               unused_merchandise
    destination         United Kingdom
    export value        210,000.00
    share used          100.0%
    refund rate         99.0%
    duty paid on import 0.00
    duty claimed        0.00
    duty allowed        0.00
    duty recoverable    0.00
    This export does not name an import, so there is no duty to draw back against.
    WHAT TO DO          Nothing to do. There is no duty to draw back.

  DDR-8  gearbox housings, cast iron
    status              appealable
    severity            medium
    basis               manufacturing
    destination         Poland
    export value        140,000.00
    import              tapered roller bearings
    tariff code         8482.10
    origin              Japan
    import value        90,000.00
    share used          100.0%
    refund rate         100.0%
    duty paid on import 6,300.00
    duty claimed        6,300.00
    duty allowed        6,300.00
    duty recoverable    6,300.00
    net recovery        4,640.00
    The drawback was claimed and refused, so it can be appealed. The refusal was: the export entry was not linked to the import entry
    WHAT TO DO          Appeal the refusal of the drawback claim, and gather the import and export evidence the appeal will ask for.

  DDR-9  cotton shirts, 6,000 units
    status              expired
    severity            none
    basis               unused_merchandise
    destination         Canada
    export value        270,000.00
    import              cotton fabric, greige
    tariff code         5208.32
    origin              India
    import value        50,000.00
    share used          90.0%
    refund rate         99.0%
    duty paid on import 5,000.00
    duty claimed        4,500.00
    over-claimed        1,500.00
    duty allowed        3,000.00
    duty recoverable    2,970.00
    The window for claiming this drawback closed on 2025-11-30 and no claim was made, so the duty cannot be drawn back.
    WHAT TO DO          Nothing to do. The window for claiming this drawback has closed, and no claim was made in time.


## What the statuses mean

| status | what it means |
|---|---|
| `recovered` | the drawback was claimed and allowed — the money is back |
| `recoverable` | the goods were exported and the duty can be claimed back |
| `recoverable_claimed` | the drawback can be claimed and a claim has been filed |
| `appealable` | the claim was filed and refused — it can be appealed |
| `appealable_appealed` | the refusal has been appealed and the appeal is in flight |
| `no_source_import` | there is no import to draw back against |
| `no_duty_paid` | the import was dutiable but no duty was paid on it |
| `expired` | the claim was filed too late to be entertained |
| `unknown` | not enough is known to say |

## What the severities mean

The severities are about the **money that can actually be recovered**,
not the gross figure. A duty of eight thousand that costs seven
thousand to chase is worth less than a duty of one thousand that costs
nothing, and the page should say so.

| severity | what it means |
|---|---|
| `critical` | a lot of money can be drawn back |
| `high` | a meaningful amount can be drawn back |
| `medium` | worth working towards |
| `low` | worth knowing, not worth the work |
| `none` | nothing here is wrong |

## What the numbers mean

| figure | what it is |
|---|---|
| duty paid on import | a fact about what happened |
| duty claimed | the duty this export asks for, before the cap |
| over-claimed | the part of the claim that exceeds what is left on the import |
| duty allowed | the duty that may actually be claimed, after the cap |
| duty recoverable | what comes back after the scheme's rate |
| net recovery | what the business can bank, after the cost of claiming and the failure rate |

## Running it

```bash
pip install -r requirements.txt
python3 -m pytest              # the tests
python3 scripts/run_demo.py    # the output above
python3 check_ddr_regressions.py   # every defect is guarded by a test
python3 check_ddr_readme.py        # this README quotes the demo's own output
```

The date the book is judged as at is the business's to set, on the
`Policy`. It defaults to the day the tool is asked for, so the answer
does not quietly change with the wall clock — but set it explicitly if
you are reading the report later, because whether a window is open
depends on it.
