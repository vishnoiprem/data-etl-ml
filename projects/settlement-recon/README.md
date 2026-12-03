# settlement-recon

Reconcile a card scheme's settlement file against the merchant's own
ledger, and say what is worth chasing.

The scheme sends a file every day saying what it settled. The merchant
keeps a ledger saying what it booked. The two should agree. When they
do not, the difference is a **break**, and the finance team has to know
which breaks are real errors and which are just the two sides not
having met yet.

Most breaks are timing. The scheme settles on the day of the
transaction and the merchant posts it a few days later, so a sale on
the last day of the month is a break that resolves itself. A
reconciliation that reports those as errors is one nobody reads.

## What it does

- matches the two files on the merchant's own reference, then falls
  back to the amount and the date for whatever is left over
- classifies what does not match, with a reason for each break
- decides what should be done about each break, from a policy the
  finance manager sets
- reports the breaks by what needs doing, by reason, and by age

## The four reasons a break exists

| Reason | What it means |
| --- | --- |
| `missing_from_ledger` | The scheme settled it and the ledger has no record of it. |
| `missing_from_scheme` | The ledger has it and the scheme settled nothing. |
| `amount_mismatch` | Both sides have it, but one of the amounts is wrong. |
| `date_mismatch` | Both sides have it, but the money landed on different days. |

The last two are the interesting ones, because they are the cases where
both files found the transaction and still disagree. A scheme record of
64.20 and a ledger entry of 58.00 for the same order are not two
missing records — they are one transaction with a mistyped amount, and
reporting them as two tells the reader nothing about what to do.

## Running it

```bash
make demo     # the scenario below
make test     # the test suite
```

## The scenario

An online retailer with a card scheme that settles daily. The scheme
file covers three months, so the ageing report has something to say.
There is a sale the ledger never recorded, a sale the scheme never
settled, a fee the ledger recorded that was never charged, a chargeback
on both sides, a sale with a mistyped amount, and one sale the ledger
posted eleven days after the scheme settled it.

## The output

### The summary

```text
==============================================================================
  SETTLEMENT RECONCILIATION
  30 Nov 2026
```

### The breaks

```text
==============================================================================
  BREAKS
==============================================================================

  ID              REASON                ACTION               AMOUNT      AT RISK
  ----------------------------------------------------------------------------
  SCH-1013        missing_from_ledger   Escalate             418.75       418.75
  SCH-1017        missing_from_ledger   Escalate             295.60       295.60
  SCH-1015        missing_from_ledger   Escalate              61.40        61.40
  SCH-1008        missing_from_ledger   Investigate        2,340.00     2,340.00
  SCH-1019        missing_from_ledger   Investigate          512.30       512.30
  SCH-1012        date_mismatch         Investigate          327.40       327.40
  LDG-2008        missing_from_scheme   Investigate          156.75       156.75
  SCH-1011        missing_from_ledger   Investigate           64.20        64.20
  LDG-2014        missing_from_scheme   Write off              9.25         9.25
  LDG-2010        missing_from_scheme   Write off              8.50         8.50
  SCH-1016        amount_mismatch       Write off              6.20         6.20
  SCH-1010        missing_from_ledger   Write off              3.75         0.00
  SCH-1014        missing_from_ledger   Write off             18.00         0.00
  SCH-1018        missing_from_ledger   Write off             22.10         0.00

  WHY EACH BREAK IS WHAT IT IS
  ----------------------------------------------------------------------------
    SCH-1013        The scheme has it and the ledger does not.
    SCH-1017        The scheme has it and the ledger does not.
    SCH-1015        The scheme has it and the ledger does not.
    SCH-1008        The scheme has it and the ledger does not.
    SCH-1019        The scheme has it and the ledger does not.
    SCH-1012        Both sides have it but on different days.
    LDG-2008        The ledger has it and the scheme does not.
    SCH-1011        The scheme has it and the ledger does not.
    LDG-2014        The ledger has it and the scheme does not.
    LDG-2010        The ledger has it and the scheme does not.
    SCH-1016        Both sides have it but the amounts differ.
    SCH-1010        The scheme has it and the ledger does not.
    SCH-1014        The scheme has it and the ledger does not.
    SCH-1018        The scheme has it and the ledger does not.

  TO DO
  ----------------------------------------------------------------------------
    SCH-1008            2,340.00 at risk,     2,340.00 recoverable
                    The scheme settled this and the ledger has no record of it.
    SCH-1019              512.30 at risk,       512.30 recoverable
                    The scheme settled this and the ledger has no record of it.
    SCH-1013              418.75 at risk,       418.75 recoverable
                    The scheme settled this and the ledger has no record of it.
    SCH-1012              327.40 at risk,         0.00 recoverable
                    Both sides have it, but the dates differ by 11 days.
    SCH-1017              295.60 at risk,       295.60 recoverable
                    The scheme settled this and the ledger has no record of it.
    LDG-2008              156.75 at risk,       156.75 recoverable
                    The ledger has this and the scheme has settled nothing.
    SCH-1011               64.20 at risk,        64.20 recoverable
                    The scheme settled this and the ledger has no record of it.
    SCH-1015               61.40 at risk,        61.40 recoverable
                    The scheme settled this and the ledger has no record of it.
```

### The breaks by reason

```text
==============================================================================
  BREAKS BY REASON
==============================================================================

  REASON                       COUNT           VALUE
  ----------------------------------------------------------------------------
  missing_from_ledger              9        3,736.10
                            The scheme has it and the ledger does not.
  missing_from_scheme              3          174.50
                            The ledger has it and the scheme does not.
  amount_mismatch                  1            6.20
                            Both sides have it but the amounts differ.
  date_mismatch                    1          327.40
                            Both sides have it but on different days.
```

### The ageing

```text
==============================================================================
  BREAK AGEING
==============================================================================

  AGE                   BREAKS           VALUE         AT RISK
  ----------------------------------------------------------------------------
  up to 7 days               6        2,900.60        2,896.85
  8 to 30 days               1          512.30          512.30
  31 to 90 days              5          751.90          729.80
  over 90 days               2           79.40           61.40

    2 break(s) are over 90 days old, worth 79.40. These have stopped
    being a reconciliation problem and become a write-off.
```

## The match rate has to agree with the numbers above it

The headline is the match rate, and it is a fraction of the scheme
records printed directly above it. A reader dividing the two numbers on
the page has to get the number that is on the page.

They did not.

The denominator used to be the number of matches plus the number of
breaks that carried a scheme record. A **date mismatch** break carries
a scheme record that is *already* in the matches — the two sides were
found, they were just dated differently. So that record was counted
twice, and the denominator came to 20 for 19 records. The rate read
**45.0%** where 9 out of 19 is **47.4%**.

The scheme records are now counted once each, wherever they ended up,
and the headline prints the same population the rate is a fraction of:

```text
    Scheme records                      19
    Ledger entries                      13
    Matched                              9
    Breaks                              14
    Match rate                       47.4%
```

## A break that nobody is chasing is a break that is never chased

The policy has an `escalation_days` setting, and it was dead. It was
set to 30 in the demo and read by nothing, so a break that had been
open for four months came out of the report as an ordinary
investigation, sitting next to one opened this morning.

Now a break that has been open longer than the escalation window is
**escalated**, and it is listed first, whatever its size. A stale
break is a worse problem than a big fresh one, because the big fresh
one is being worked on.

The escalation is a separate resolution rather than a note, because
the reader has to tell the two apart at a glance. The three oldest
breaks in the demo are the escalated ones, and they are at the top of
the table:

```text
  ID              REASON                ACTION               AMOUNT      AT RISK
  ----------------------------------------------------------------------------
  SCH-1013        missing_from_ledger   Escalate             418.75       418.75
  SCH-1017        missing_from_ledger   Escalate             295.60       295.60
  SCH-1015        missing_from_ledger   Escalate              61.40        61.40
```

## A small break is written off before it is escalated

The order of the two rules matters. The merchant is not going to spend
a morning on a fee of three pounds, however long it has been open. So
a break below the write-off threshold is written off whatever its age,
and only a break worth chasing is ever escalated.

## How the matching works

The merchant's own reference is the only join key both sides agree on,
so it is used first. It is unique per transaction, and it cannot go
wrong.

What is left over is matched on the amount and the date. The amounts
have to be within a tenth of each other, because a sale can differ by a
rounding error or a currency conversion at a slightly different rate,
and a reconciliation that calls those breaks is one nobody reads. The
dates have to be within five days, because the merchant posts later
than the scheme settles.

What is still left over after that is paired a second time. Two
records of the same type, close in date and within a fifth of each
other in amount, are the same transaction with the wrong amount on one
side of it. Everything else becomes a missing record.

## How a break is classified

The policy holds the finance manager's decisions, not the engine's:

| Setting | Default | What it decides |
| --- | --- | --- |
| `timing_tolerance_days` | 1 | How old a break may be and still be timing. |
| `posting_lag_days` | 2 | How far apart two sides may be dated and still be a posting lag. |
| `write_off_threshold` | 10.00 | Breaks smaller than this are written off rather than chased. |
| `escalation_days` | 30 | A break this old has to be escalated rather than merely looked at. |
| `maximum_break_to_chase` | 50,000.00 | The largest single break worth chasing at all. |

The two tolerance settings are separate on purpose.
`timing_tolerance_days` says how long a break may have been open and
still be too soon to call. `posting_lag_days` says how far apart the two
sides may be dated. A sale that settled on the 19th and posted on the
30th is not a timing difference whatever the age of the break — the
late posting is itself the finding.

## What a break is worth

The amount of a break and the money at stake are not the same thing, and
the difference matters.

A sale the merchant has recorded and the scheme has not settled is
money the merchant is owed and has not received. That is the case where
the reconciliation is worth most, and it is worth exactly the amount of
the sale.

A fee the scheme charged and the ledger never recorded is money the
scheme took. The merchant is not owed it, so nothing is at risk.

A date mismatch is worth the money that landed on the wrong day, not
zero. The two sides agree on the amount; what differs is the date.

## What a break costs to chase

Not every break is worth the merchant's time. The report separates what
is at risk from what can actually be got back, so a fee of 3.75 and a
sale of 2,340 sit next to each other and the reader can see they are
not the same proposition.

## Layout

```text
settlement-recon/
├── Makefile
├── README.md
├── check_sr_readme.py
├── check_sr_regressions.py
├── pyproject.toml
├── pytest.ini
├── requirements.txt
├── scripts/
│   └── run_demo.py
├── src/
│   └── settlement_recon/
│       ├── __init__.py
│       ├── engine.py
│       ├── model.py
│       └── report.py
└── tests/
    ├── test_recon_engine.py
    ├── test_recon_model.py
    └── test_recon_report.py
```

## How it is checked

97 tests over the model, the engine and the reports.

Every defect found while building this was reverted one at a time and
the suite was run against it, to check the tests could actually fail on
the broken code. A test that cannot fail is not guarding anything.
`check_sr_regressions.py` does that for all 31 defects and prints how
many are guarded; it has to be all of them.

The defects the suite now guards against:

- breaks dated by the run date instead of the transaction, which made
  every break zero days old and every break timing
- a sale the scheme had not paid worth nothing at risk
- a date mismatch reported with an amount of zero
- the timing tolerance applied to the age of the break rather than to
  the gap between the two sides
- the leftover pairing looking only at the front of each list, so a
  real mismatch further down was reported as two missing records
- the work queue in whatever order the breaks happened to come in
- the match rate counting a date-mismatch record twice, so the report
  said 45.0% where 9 out of 19 records is 47.4%
- the headline printing the length of the file rather than the
  population the match rate was a fraction of
- the escalation setting being read by nothing, so a break open for
  four months came out as an ordinary investigation
- the escalation not being listed first
- a small break being escalated rather than written off
- the ageing table's two money columns being the same figure

Nine of the thirty-one reverts passed silently on the first run. Two
were no-ops — the code they broke was already unreachable — and the
cure was to rewrite the revert so it broke something real. The rest
were fixtures that did not isolate the rule: the breaks table test
happened to be in the right order already, and the headline count test
used a file whose length happened to equal the number of records
covered. The fix was a fixture that separates them, never a weaker
assertion.

## Running the tests

```bash
make test
make check      # the regression checker and the README checker
```
