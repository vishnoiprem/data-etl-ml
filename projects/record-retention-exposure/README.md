# Record Retention Exposure

Whether the records behind each import entry are still on file, and
what it costs when the authority asks for them and they are not.

## What it does

An import entry is made once. The records behind it -- the
declaration, the invoice, the transport document -- are supposed to
be kept for years, because the authority can ask for any of them at
any time inside that window.

The records get moved to a warehouse, or scanned and deleted, or filed
under a name nobody can find. Nothing happens at the time. The
business hears about it years later, when the authority asks for the
records of an entry it made in 2019 and there is nothing to give it.

This tool takes a book of import entries and says:

- which entries can no longer be **defended**,
- **why** each one cannot,
- what to do about each one,
- how much duty is **at risk** if the authority asks and the records
  are not there,
- how much it would cost to **put the records back**,
- and which records should be **disposed of deliberately** because the
  entry is out of time and cannot be challenged any more.

It does not talk to the authority and it does not file anything. It
reads the records the business says it still holds and tells it what
is missing.

## The checks

| the check | what it catches |
|---|---|
| a record the entry needs is not on file | the authority asks and there is nothing to give it |
| a record the business says is gone | the business knows it cannot produce it |
| the entry relied on a binding ruling that is not held | the one record that cannot be rebuilt |
| the entry is close to the end of its retention window | the records are about to stop being worth keeping |
| the entry is out of time | it cannot be challenged, and the records should go |
| the entry is still open | the authority has not finished with it |

**A record that has fallen out of the window is not a problem.** The
authority cannot ask for the records of an entry that is out of time,
so a missing invoice on a five-year-old entry costs nothing. Reporting
it as money at risk would send the business to work on an entry
nobody can touch.

**A ruling cannot be reconstructed.** The authority issues rulings, so
a lost ruling has to be found or replaced -- not rebuilt. The tool
says so rather than offering to rebuild it.

## What the tool decides

1. **Which entries are exposed.** Each of the checks above produces a
   risk, and each risk says what is wrong and what to do about it.
2. **What the exposure is.** The penalty the authority charges when
   the records cannot be produced, multiplied by the chance that it
   asks. The hardest missing record sets the penalty: one missing
   invoice is worse than one missing packing list.
3. **What the records are worth putting back.** The cost of
   reconstructing them. This is money the business spends on work, not
   money the authority takes, so the two figures are kept apart and
   never added together.
4. **How much is actually at stake.** An entry that is out of time
   carries no exposure at all, however large it is.
5. **How urgent each entry is.** Severity follows the money at stake
   rather than the size of the entry. An expired entry on the biggest
   shipment in the book has nothing at stake on it, and must not
   outrank an entry with a missing invoice.
6. **Which entries to open first.** Ranked by severity, and the
   figure on each row is the money at stake, so the row reconciles
   with the headline.

## The output

<!--BOOK-->

```
RECORD RETENTION EXPOSURE

  14 entries in the book
  5 of them cannot be defended as they stand
  the worst of them is critical
  19,449.50 is at risk if the authority asks for the records and they are not there
  38,899.00 is what it would cost to put the missing records back

WHAT NEEDS ATTENTION
  CE-2023-0555  14,400.00  critical  records_missing
  CE-2021-0442  2,468.00  critical  records_missing, near_expiry
  CE-2024-0271  1,285.00  critical  records_missing
  CE-2024-0388  924.00  high  records_missing
  CE-2025-0071  372.50  high  records_missing, ruling_not_held
  CE-2018-0233  0.00  low  expired
  CE-2019-0114  0.00  low  expired
  CE-2020-0287  0.00  low  expired
  CE-2021-0192  0.00  low  near_expiry
  CE-2025-0330  0.00  low  entry_open

WHAT TO DO
  CE-2023-0555
    Reconstruct the missing records for this entry (invoice) and file them, or write off the entry as undefendable if they cannot be rebuilt.
  CE-2021-0442
    Reconstruct the missing records for this entry (packing_list) and file them, or write off the entry as undefendable if they cannot be rebuilt.
    Keep this entry's records for another 79 days, then dispose of them deliberately rather than letting them drift.
  CE-2024-0271
    Reconstruct the missing records for this entry (packing_list) and file them, or write off the entry as undefendable if they cannot be rebuilt.
  CE-2024-0388
    Reconstruct the missing records for this entry (transport) and file them, or write off the entry as undefendable if they cannot be rebuilt.
  CE-2025-0071
    Find or replace the records for this entry (ruling), which cannot be rebuilt.
    Find the binding ruling this entry relied on, or get a new one and file the entry under the code it gives.
  CE-2018-0233
    Dispose of this entry's records now that they are out of time.
  CE-2019-0114
    Dispose of this entry's records now that they are out of time.
  CE-2020-0287
    Dispose of this entry's records now that they are out of time.
  CE-2021-0192
    Keep this entry's records for another 341 days, then dispose of them deliberately rather than letting them drift.
  CE-2025-0330
    Close this entry and file its records.

WHAT THE RISKS MEAN
  records_missing              the records for the entry are not on file
  near_expiry                  the records come out of time soon
  expired                      the entry is out of time and cannot be challenged
  ruling_not_held              the ruling the entry relied on is gone
  entry_open                   the entry is still open

WHAT THE SEVERITIES MEAN
  critical     a lot of duty is behind this entry
  high         a meaningful amount is behind this entry
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

<!--SHIP-->

```
THE ENTRIES
  CE-2023-0555
    entered on         2023-05-02
    duty paid          640,000.00
    days remaining     881
    at risk            14,400.00
    to put it right    28,800.00
    risk                records_missing
      The records for this entry are not on file (invoice). The authority can ask for them for another 881 days, and there is nothing to give it.
      WHAT TO DO        Reconstruct the missing records for this entry (invoice) and file them, or write off the entry as undefendable if they cannot be rebuilt.

  CE-2021-0442
    entered on         2021-02-19
    duty paid          246,800.00
    days remaining     79
    at risk            2,468.00
    to put it right    4,936.00
    risk                records_missing
      The records for this entry are not on file (packing_list). The authority can ask for them for another 79 days, and there is nothing to give it.
      WHAT TO DO        Reconstruct the missing records for this entry (packing_list) and file them, or write off the entry as undefendable if they cannot be rebuilt.
    risk                near_expiry
      The records for this entry come out of the retention window in 79 days. After that the entry cannot be challenged, so the records stop being worth keeping.
      WHAT TO DO        Keep this entry's records for another 79 days, then dispose of them deliberately rather than letting them drift.

  CE-2024-0271
    entered on         2024-06-17
    duty paid          128,500.00
    days remaining     1293
    at risk            1,285.00
    to put it right    2,570.00
    risk                records_missing
      The records for this entry are not on file (packing_list). The authority can ask for them for another 1293 days, and there is nothing to give it.
      WHAT TO DO        Reconstruct the missing records for this entry (packing_list) and file them, or write off the entry as undefendable if they cannot be rebuilt.

  CE-2024-0388
    entered on         2024-10-09
    duty paid          46,200.00
    days remaining     1407
    at risk            924.00
    to put it right    1,848.00
    risk                records_missing
      The records for this entry are not on file (transport). The authority can ask for them for another 1407 days, and there is nothing to give it.
      WHAT TO DO        Reconstruct the missing records for this entry (transport) and file them, or write off the entry as undefendable if they cannot be rebuilt.

  CE-2025-0071
    entered on         2025-02-06
    duty paid          74,500.00
    days remaining     1527
    at risk            372.50
    to put it right    745.00
    risk                records_missing
      The records for this entry are not on file (ruling). The authority can ask for them for another 1527 days, and there is nothing to give it.
      WHAT TO DO        Find or replace the records for this entry (ruling), which cannot be rebuilt.
    risk                ruling_not_held
      This entry was filed under a binding ruling that the business no longer holds. The authority issues rulings, so this record cannot be rebuilt -- it has to be found.
      WHAT TO DO        Find the binding ruling this entry relied on, or get a new one and file the entry under the code it gives.

  CE-2018-0233
    entered on         2018-05-30
    duty paid          97,600.00
    days remaining     -917
    at risk            0.00
    risk                expired
      This entry fell out of the retention window 917 days ago. It can no longer be challenged.
      WHAT TO DO        Dispose of this entry's records now that they are out of time.

  CE-2019-0114
    entered on         2019-04-11
    duty paid          184,500.00
    days remaining     -601
    at risk            0.00
    risk                expired
      This entry fell out of the retention window 601 days ago. It can no longer be challenged.
      WHAT TO DO        Dispose of this entry's records now that they are out of time.

  CE-2020-0287
    entered on         2020-08-03
    duty paid          61,200.00
    days remaining     -121
    at risk            0.00
    risk                expired
      This entry fell out of the retention window 121 days ago. It can no longer be challenged.
      WHAT TO DO        Dispose of this entry's records now that they are out of time.

  CE-2021-0192
    entered on         2021-11-08
    duty paid          15,400.00
    days remaining     341
    at risk            0.00
    risk                near_expiry
      The records for this entry come out of the retention window in 341 days. After that the entry cannot be challenged, so the records stop being worth keeping.
      WHAT TO DO        Keep this entry's records for another 341 days, then dispose of them deliberately rather than letting them drift.

  CE-2025-0330
    entered on         2025-10-14
    duty paid          31,200.00
    days remaining     1777
    at risk            0.00
    risk                entry_open
      This entry is still open, so the authority has not finished with it and the clock has not started.
      WHAT TO DO        Close this entry and file its records.

  CE-2022-0611
    entered on         2022-07-06
    duty paid          38,400.00
    days remaining     581
    at risk            0.00
    risk                none

  CE-2023-0098
    entered on         2023-01-24
    duty paid          512,000.00
    days remaining     783
    at risk            0.00
    risk                none

  CE-2024-0155
    entered on         2024-03-12
    duty paid          143,900.00
    days remaining     1196
    at risk            0.00
    risk                none

  CE-2024-0402
    entered on         2024-09-27
    duty paid          22,800.00
    days remaining     1395
    at risk            0.00
    risk                none
```

## What the risks mean

```
records_missing              the records for the entry are not on file
near_expiry                  the records come out of time soon
expired                      the entry is out of time and cannot be challenged
ruling_not_held              the ruling the entry relied on is gone
entry_open                   the entry is still open
```

## What the severities mean

```
critical     a lot of duty is behind this entry
high         a meaningful amount is behind this entry
medium       worth working towards
low          worth knowing, not worth the work
none         nothing here is wrong
```

## What the numbers mean

- **duty paid** -- the duty on the entry.
- **days remaining** -- how long the authority can still ask for the
  records. It goes negative once the entry is out of time.
- **at risk** -- the penalty, multiplied by the chance the authority
  asks. This is what it would cost if it looked.
- **to put it right** -- what reconstructing the missing records
  costs. This is the business's own money, not a penalty.

## Running it

```bash
pip install -r requirements.txt
python3 -m pytest
python3 scripts/run_demo.py
```

The demo prints a book of fourteen import entries with eleven
different problems behind their records, and the report on them.

Two checkers guard the project:

```bash
python3 check_crw_regressions.py   # every defect found while building it is guarded
python3 check_crw_readme.py        # this README quotes the demo's own output
```

## Using it

```python
from datetime import date

from crw import Book, DocumentKind, Entry, Policy, assess, render_report

policy = Policy(
    retention_days=1825,
    challenge_rate=0.10,
    reconstruction_cost_rate=0.05,
    penalty_rate=0.25,
    as_at=date(2025, 12, 1),
)
book = Book(
    entries=(
        Entry(
            entry_number="CE-2024-0271",
            entered_on=date(2024, 6, 17),
            duty_paid=128_500.0,
            entry_value=1_285_000.0,
            held=frozenset(
                {DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}
            ),
            missing=frozenset({DocumentKind.PACKING_LIST}),
        ),
    ),
    policy=policy,
)
print(render_report(assess(book), policy))
```

A record the business has listed as `missing` counts even when the
entry did not strictly need it. The business has said the record is
gone, and a record it has told the tool about is one it cannot
produce.

The duty on each entry and which records it needs are told to the
tool rather than worked out, because they are facts about the
business's own books. Everything else -- the risks, the severity, the
money -- is worked out from the entries and the policy.
