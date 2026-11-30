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

  HEADLINE
    Scheme records                      19
    Ledger entries                      13
    Matched                              9
    Breaks                              14
    Match rate                       45.0%

    Scheme net                    5,984.29
    Ledger net                    2,449.49
    Difference                    3,534.80

  BY TRANSACTION TYPE
  ----------------------------------------------------------------------------
  TYPE                              SCHEME          LEDGER      DIFFERENCE
  chargeback                        -89.99          -89.99            0.00
  fee                               -56.25          -30.15          -26.10
  refund                            151.39           89.99           61.40
  sale                            5,979.14        2,479.64        3,499.50

    8 break(s) need somebody to look at them, worth 4,176.40.
```

### The breaks

```text
==============================================================================
  BREAKS
```

### The breaks by reason

```text
==============================================================================
  BREAKS BY REASON
```

### The ageing

```text
==============================================================================
  BREAK AGEING
```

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
| `escalation_days` | 30 | A break this old has to be escalated. |
| `recovery_rate_on_chargebacks` | 0.0 | How much of a chargeback the merchant gets back. |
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

## The tests

81 tests over the model, the engine and the reports.

Every defect found while building this was reverted one at a time and
the suite was run against it, to check the tests could actually fail on
the broken code. A test that cannot fail is not guarding anything.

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

## Running the tests

```bash
make test
```
