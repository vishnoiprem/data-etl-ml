# Export Document Gaps

Find the paperwork behind an export that the authority will refuse a
duty claim for, and say what it is worth getting fixed before the
window shuts.

## What it does

An exporter pays duty on the goods it imports. When those goods go out
again, the duty can be drawn back — but only if the file behind the
export stands up. The customs authority refuses a claim for reasons
that are all about paperwork: no export entry, no exit confirmation, a
description that does not match the import entry, a quantity that says
more went out than came in.

This tool takes a book of exports and the duty behind each one, and
says:

- which files will not support a claim, and **why**,
- what to do about each one,
- how much duty is behind the gaps,
- how much of it is **work waiting to be done** and how much is **gone
  for good**,
- and which files to open first.

It does not file anything and it does not talk to the authority. It
reads the file you already have and tells you what is wrong with it.

## The checks

The checks run in authority order — the first thing that is wrong
stops the rest, because a claim that has no export entry cannot be
wrong in its description.

| the check | what it catches |
|---|---|
| the export entry exists | the export was never declared |
| the export entry has a number | the entry cannot be referred to |
| the export entry names the import entry | the claim cannot be tied to the duty paid |
| the exit confirmation is held | there is no evidence the goods left |
| the transport document is held | there is no evidence of carriage |
| the two descriptions agree | the authority cannot tell these are the same goods |
| the quantity is within the import | more cannot have gone out than came in |
| the export is dated after the import | the goods cannot have left before they arrived |
| the export is inside the claim window | the window for claiming has closed |
| the certificate of origin is held where the scheme needs one | the claim cannot be made without it |
| the two documents agree on the destination | the paperwork contradicts itself |

**Exactly one of these cannot be fixed.** A closed claim window is
gone; no document and no amendment brings it back. Every other gap is
a document to go and get, or an entry to go and have amended.

## What the tool decides

1. **Which files are complete.** A file is complete when every check
   passes. A closed window is not a hole in the file — the paperwork
   is fine, the timing is not. The report says so, because "your file
   is wrong" and "you were late" call for different work.
2. **What the duty at stake is on each file.** This is told to the
   tool, because what was paid on an import is a fact about the
   business's books, not something derivable from a file of documents.
3. **Whether the money is still there.** Duty behind a fixable gap is
   money the business can still claim, once the gap is closed. Duty
   behind a closed window is money the business will never see again.
   The report keeps those two apart, because calling recoverable money
   "blocked" tells a business to stop working on money it can still
   get.
4. **What the work is worth.** The duty at stake, less the cost of
   doing the work, at the rate of claims that succeed. A business
   sets all three; none of them is the tool's guess.
5. **Which files are worth acting on.** The business's own threshold
   on the size of the file. A small file with a gap is still a gap and
   is still reported — it is just not worth the morning.
6. **Which files to open first.** Ranked by severity, and severity
   follows the money, except that a closed window is never rated below
   high: money that is gone for good is worse than money that is
   behind a fixable gap, whatever the sums.

## The output

```
EXPORT DOCUMENT GAPS

  11 shipments in the book
  9 of them worth acting on
  the worst of them is critical
  53,560.00 of duty can still be drawn back
  52,100.00 of duty is behind paperwork that has to be put right first
  1,500.00 of duty can no longer be claimed at all

WHAT NEEDS ATTENTION
  EDG-4  21,000.00  critical  wrong_import_linkage, no_exit_confirmation, description_mismatch
  EDG-7  1,500.00  high  outside_claim_window
  EDG-3  8,000.00  medium  no_import_linkage
  EDG-2  6,300.00  medium  no_exit_confirmation
  EDG-5  5,000.00  medium  quantity_exceeds_import
  EDG-6  4,000.00  medium  export_before_import
  EDG-8  3,200.00  medium  no_export_entry
  EDG-9  2,500.00  medium  missing_certificate_of_origin
  EDG-10  1,200.00  low  destination_mismatch
  EDG-11  900.00  low  description_mismatch

WHAT TO DO
  EDG-4  Check which import the goods really came in on. The export entry and the claim have to name the same import.
  EDG-4  Get the exit confirmation from the carrier. Without it the export entry is a declaration, not evidence that the goods left.
  EDG-4  Get the export entry's description amended to match the import entry. The authority has to be able to tell the goods are the same ones.
  EDG-7  Nothing to do. The window has closed and the duty cannot be claimed back.
  EDG-3  Get the export entry amended to reference the import entry IMP-4502. This is the most common reason a claim is refused.
  EDG-2  Chase the exit confirmation. Without it the export entry is a declaration, not evidence that the goods left.
  EDG-5  Check the quantities on the two entries. More cannot have gone out than came in, and a claim that says otherwise will be refused.
  EDG-6  Check the dates on the two entries. A claim built on an export that precedes its import cannot stand.
  EDG-8  File the export entry. Nothing can be claimed on an export that was never declared.
  EDG-9  Get the certificate of origin from the supplier. The claim cannot be made without it.
  EDG-10  Check the destination on the export entry against the transport document. The two have to agree.
  EDG-11  Get the export entry's description amended to match the import entry. The authority has to be able to tell the goods are the same ones.

WHAT THE GAPS MEAN
  no_export_entry              the export was never declared
  no_export_entry_number       the export entry cannot be referred to
  no_exit_confirmation         there is no evidence the goods left
  no_transport_document        there is no evidence of carriage
  no_import_linkage            the export entry does not name the import
  wrong_import_linkage         the export entry names a different import
  description_mismatch         the two entries do not describe the same goods
  quantity_exceeds_import      more left than came in
  export_before_import         the goods left before they arrived
  outside_claim_window         the window for claiming has closed
  missing_certificate_of_origin the scheme needs one and it is not held
  destination_mismatch         the two documents disagree on the destination

WHAT THE SEVERITIES MEAN
  critical     a lot of duty is behind this file
  high         a meaningful amount is behind this file
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

```
THE SHIPMENTS

  EDG-4  stamped steel brackets, painted
    destination         Vietnam
    exported on         2025-09-20
    quantity            1,500.00
    import              stamped steel brackets
    import entry        IMP-4517
    imported on         2025-06-14
    export entry        EXP-9031
    claim window closes 2026-09-20
    duty at stake       21,000.00
    net recovery        16,600.00
    file                NOT COMPLETE
    gap                 wrong_import_linkage
      The export entry references import entry IMP-4000, not IMP-4517.
      WHAT TO DO        Check which import the goods really came in on. The export entry and the claim have to name the same import.
    gap                 no_exit_confirmation
      There is no exit confirmation, so there is no evidence the goods left.
      WHAT TO DO        Get the exit confirmation from the carrier. Without it the export entry is a declaration, not evidence that the goods left.
    gap                 description_mismatch
      The export entry describes the goods as 'stamped steel brackets, painted' but the import entry describes them as 'stamped steel brackets', so it is not clear they are the same goods.
      WHAT TO DO        Get the export entry's description amended to match the import entry. The authority has to be able to tell the goods are the same ones.

  EDG-7  tapered roller bearings
    destination         Poland
    exported on         2024-11-30
    quantity            500.00
    import              tapered roller bearings
    import entry        IMP-4390
    imported on         2024-09-02
    export entry        EXP-9063
    claim window closes 2025-11-30
    duty at stake       1,500.00
    file                COMPLETE, TOO LATE TO CLAIM
    gap                 outside_claim_window
      The window for claiming closed on 2025-11-30 and no claim was made, so the duty cannot be drawn back.
      WHAT TO DO        Nothing to do. The window has closed and the duty cannot be claimed back.

  EDG-3  aluminium cans
    destination         Philippines
    exported on         2025-07-08
    quantity            60,000.00
    import              aluminium cans
    import entry        IMP-4502
    imported on         2025-05-20
    export entry        EXP-9022
    claim window closes 2026-07-08
    duty at stake       8,000.00
    net recovery        6,200.00
    file                NOT COMPLETE
    gap                 no_import_linkage
      The export entry does not reference the import entry IMP-4502, so the authority cannot tell which import the claim is against.
      WHAT TO DO        Get the export entry amended to reference the import entry IMP-4502. This is the most common reason a claim is refused.

  EDG-2  tapered roller bearings
    destination         Poland
    exported on         2025-09-02
    quantity            3,000.00
    import              tapered roller bearings
    import entry        IMP-4488
    imported on         2025-04-02
    export entry        EXP-9014
    claim window closes 2026-09-02
    duty at stake       6,300.00
    net recovery        4,840.00
    file                NOT COMPLETE
    gap                 no_exit_confirmation
      The exit confirmation has been asked for but has not arrived.
      WHAT TO DO        Chase the exit confirmation. Without it the export entry is a declaration, not evidence that the goods left.

  EDG-5  cotton fabric, greige
    destination         Canada
    exported on         2025-08-30
    quantity            25,000.00
    import              cotton fabric, greige
    import entry        IMP-4471
    imported on         2025-03-10
    export entry        EXP-9044
    claim window closes 2026-08-30
    duty at stake       5,000.00
    net recovery        3,800.00
    file                NOT COMPLETE
    gap                 quantity_exceeds_import
      25,000.00 was exported but only 20,000.00 was imported, so more left than came in.
      WHAT TO DO        Check the quantities on the two entries. More cannot have gone out than came in, and a claim that says otherwise will be refused.

  EDG-6  aluminium cans
    destination         Singapore
    exported on         2025-05-01
    quantity            40,000.00
    import              aluminium cans
    import entry        IMP-4502
    imported on         2025-05-20
    export entry        EXP-9050
    claim window closes 2026-05-01
    duty at stake       4,000.00
    net recovery        3,000.00
    file                NOT COMPLETE
    gap                 export_before_import
      The export is dated 2025-05-01 but the import is dated 2025-05-20, so the goods were exported before they arrived.
      WHAT TO DO        Check the dates on the two entries. A claim built on an export that precedes its import cannot stand.

  EDG-8  remelted aluminium billet
    destination         Vietnam
    exported on         2025-10-05
    quantity            18,000.00
    import              aluminium cans
    import entry        IMP-4502
    imported on         2025-05-20
    export entry        none
    claim window closes 2026-10-05
    duty at stake       3,200.00
    net recovery        2,360.00
    file                NOT COMPLETE
    gap                 no_export_entry
      There is no export entry, so the export was never declared.
      WHAT TO DO        File the export entry. Nothing can be claimed on an export that was never declared.

  EDG-9  cotton fabric, greige
    destination         United Kingdom
    exported on         2025-10-18
    quantity            5,000.00
    import              cotton fabric, greige
    import entry        IMP-4471
    imported on         2025-03-10
    export entry        EXP-9077
    claim window closes 2026-10-18
    duty at stake       2,500.00
    net recovery        1,800.00
    file                NOT COMPLETE
    gap                 missing_certificate_of_origin
      There is no certificate of origin, and the scheme needs one.
      WHAT TO DO        Get the certificate of origin from the supplier. The claim cannot be made without it.

  EDG-10  stamped steel brackets
    destination         Vietnam
    exported on         2025-10-28
    quantity            900.00
    import              stamped steel brackets
    import entry        IMP-4517
    imported on         2025-06-14
    export entry        EXP-9085
    claim window closes 2026-10-28
    duty at stake       1,200.00
    net recovery        760.00
    file                NOT COMPLETE
    gap                 destination_mismatch
      The export entry says the goods went to 'Vietnam' but the transport document says they went somewhere else.
      WHAT TO DO        Check the destination on the export entry against the transport document. The two have to agree.

  EDG-11  cotton greige fabric
    destination         United States
    exported on         2025-11-04
    quantity            3,000.00
    import              cotton fabric, greige
    import entry        IMP-4471
    imported on         2025-03-10
    export entry        EXP-9092
    claim window closes 2026-11-04
    duty at stake       900.00
    net recovery        520.00
    file                NOT COMPLETE
    gap                 description_mismatch
      The export entry describes the goods as 'cotton greige fabric' but the import entry describes them as 'cotton fabric, greige', so it is not clear they are the same goods.
      WHAT TO DO        Get the export entry's description amended to match the import entry. The authority has to be able to tell the goods are the same ones.

  EDG-1  cotton fabric, greige
    destination         United States
    exported on         2025-08-15
    quantity            12,000.00
    import              cotton fabric, greige
    import entry        IMP-4471
    imported on         2025-03-10
    export entry        EXP-9001
    claim window closes 2026-08-15
    duty at stake       18,000.00
    net recovery        14,200.00
    file                COMPLETE
```

## What the gaps mean

```
no_export_entry              the export was never declared
no_export_entry_number       the export entry cannot be referred to
no_exit_confirmation         there is no evidence the goods left
no_transport_document        there is no evidence of carriage
no_import_linkage            the export entry does not name the import
wrong_import_linkage         the export entry names a different import
description_mismatch         the two entries do not describe the same goods
quantity_exceeds_import      more left than came in
export_before_import         the goods left before they arrived
outside_claim_window         the window for claiming has closed
missing_certificate_of_origin the scheme needs one and it is not held
destination_mismatch         the two documents disagree on the destination


## What the severities mean

```
critical     a lot of duty is behind this file
high         a meaningful amount is behind this file
medium       worth working towards
low          worth knowing, not worth the work
none         nothing here is wrong
```

## What the numbers mean

- **duty at stake** — the duty paid on the import the goods came in on.
- **net recovery** — what comes back if the gaps are closed: the duty
  at stake, less the cost of the work, at the rate of claims that
  succeed. Zero where the window has closed, because nothing comes
  back there.
- **the headline** — the total net recovery across the files worth
  acting on. It is the money the business can bank.
- **behind paperwork** — the duty behind gaps that can still be
  fixed. This is work waiting to be done, not money lost.
- **can no longer be claimed** — the duty behind a closed claim
  window. This is the only money that is truly gone.

## Running it

bash
pip install -r requirements.txt
python3 -m pytest
python3 scripts/run_demo.py


The demo prints a book of eleven exports with eleven different
problems behind them, and the report on them.

Two checkers guard the project:

bash
python3 check_edg_regressions.py   # every defect found while building it is guarded
python3 check_edg_readme.py        # this README quotes the demo's own output


## Using it

python
from edg import Import, Policy, Shipment, assess, render_report

policy = Policy(claim_window_days=365, minimum_file_value=1_000.0)
shipment = Shipment(
    shipment_id="EXP-0001",
    description="cotton fabric, greige",
    destination="United States",
    quantity=12_000.0,
    exported_on=date(2025, 8, 15),
    source_import=Import(
        description="cotton fabric, greige",
        entry_number="IMP-4471",
        quantity=20_000.0,
        imported_on=date(2025, 3, 10),
    ),
    export_entry_number="EXP-9001",
    linked_import_number="IMP-4471",
    documents=(...),
)
assessments = assess((shipment,), policy, {"EXP-0001": 18_000.0})
print(render_report(assessments, policy))


The duty is told to the tool rather than worked out, because it is a
fact about the books. Everything else — the gaps, the severity, the
money — is worked out from the file and the policy.
