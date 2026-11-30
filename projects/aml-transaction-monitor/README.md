# AML Transaction Monitor

Watch a stream of transactions for the patterns that suggest money laundering — and say what has to happen about them.

## The problem this solves

An AML analyst's day is a queue. Overnight, the bank runs transaction
monitoring across the whole book, and the output is a list of accounts
that look wrong. Every alert that lands has to be worked through by a
person who has to decide: is this a customer with a legitimate reason,
or is this a report?

Most monitoring systems give you a score and leave you there. This gives
you the score, the patterns that produced it, the evidence behind each
one in the numbers that were observed, and the specific steps the
analyst has to take.

The design decision that makes it work: **a pattern is only interesting
against a baseline.** A deposit of 9,000 is not remarkable. Nine of them
in a week, from an account that normally sees two transactions a month,
is. So every customer has a behavioural profile and every typology is
measured against it.

```
============================================================================
  AML MONITORING RESULT -- AML-002
============================================================================

----------------------------------------------------------------------------
  THE RESULT
----------------------------------------------------------------------------
  Transactions reviewed        16
  Volume reviewed          93,000
  Patterns found                3
  Score                       125
  Disposition            FILE A SAR

  16 transactions reviewed, 93,000 in volume. 3 patterns found: cash heavy, structuring, velocity spike.

----------------------------------------------------------------------------
  THE ALERTS
----------------------------------------------------------------------------
  [HIGH] Cash deposits just below the reporting threshold  (+55)
          8 cash deposits totalling 75,200 over 7 days, each between 8,500 and the 10,000 reporting threshold (100% of cash deposits in the window).
          Typology: structuring
  [HIGH] Activity well above the customer's normal  (+40)
          In the last 90 days the account showed 93,000 against an expected 12,000 -- 7.8 times its normal value.
          Typology: velocity_spike
  [MED] Most of the activity is in cash  (+30)
          91% of 93,000 was handled in cash, against a usual 15%. Cash cannot be traced back to a source.
          Typology: cash_heavy

----------------------------------------------------------------------------
  WHAT TO DO
----------------------------------------------------------------------------
  1. File a suspicious activity report with the financial crime team.
  2. Do not tell the customer that a report has been filed.
  3. Request the source of the cash deposits and whether the deposits were made in person.
  4. Establish what changed in the customer's circumstances to produce the increase in activity.
  5. Establish the nature of the business and how the cash is generated.

============================================================================
```

## What it does

**Looks for structuring near the threshold, not merely below it.** Three
cash deposits of 5,400 a day is a cafe. Three cash deposits of 9,500 a
day is someone avoiding the reporting threshold. The rule has a band,
and how close to the line counts as "just under" is a policy setting
because it is a judgement the bank makes.

**Measures round amounts against the customer's own typical transaction.**
3,200 is a multiple of 100, and so is every ordinary transaction in a
bank's book. What makes round amounts interesting is the combination:
round *and* large relative to what this customer normally transacts. A
payroll of 2,450 a month is a payroll.

**Treats cash-heavy as a change, not a level.** A cash-heavy business
is legitimate. A customer whose cash ratio has jumped from 15% to 91% is
not the same as a customer who has always been in cash.

**Anchors the window to the run date.** The lookback is the last 90
days of the bank's calendar, not the last 90 days of whatever data was
handed over. A customer whose only activity was seven months ago does
not get that activity treated as recent.

**Files a SAR on a sanctions touch whatever the score says.** A
transaction with a sanctioned jurisdiction is not a matter of degree.

**Does not make the analyst do the same thing six times.** Five findings
of one typology produce one instruction, not five.

## The typologies

| Typology | What it looks for |
|---|---|
| `structuring` | Cash deposits in the band just below the reporting threshold |
| `rapid_movement` | Money that leaves within days of arriving, without settling |
| `velocity_spike` | Activity far above the customer's own baseline |
| `round_amounts` | Large, exactly round amounts against a normal typical transaction |
| `funnel` | Many separate senders converging on one account |
| `dormant_burst` | A quiet account that suddenly wakes up |
| `cash_heavy` | A jump in the cash share of activity |
| `high_risk_counterparty` | Money to or from a counterparty on the bank's watch list |
| `cross_border` | Money sent to countries the account has not used before |
| `sanctions_touch` | A transaction with a sanctioned jurisdiction |

## The dispositions

| Disposition | When |
|---|---|
| `CLOSE` | Nothing worth reviewing |
| `REVIEW` | A pattern that needs a decision but nothing serious |
| `ESCALATE` | The score is above the analyst's appetite |
| `FILE_SAR` | The score is high, or a sanctions touch — report it |

## Install

```bash
cd projects/aml-transaction-monitor
pip install -r requirements.txt
```

## Use it

```python
from datetime import date, timedelta
from aml_transaction_monitor import (
    BehaviourProfile, Channel, Policy, Transaction, TransactionType,
    monitor, render,
)

BASE = date(2026, 3, 31)

transactions = [
    Transaction(
        transaction_id=f"S{i}",
        customer_id="AML-002",
        date=BASE - timedelta(days=10 - i),
        amount=9_500.0,
        txn_type=TransactionType.CASH_DEPOSIT,
        channel=Channel.CASH,
        counterparty="Cash deposit",
        counterparty_country="GB",
    )
    for i in range(1, 5)
]

profile = BehaviourProfile(
    customer_id="AML-002",
    expected_monthly_transactions=6,
    expected_monthly_volume=4_000,
    average_cash_ratio=0.15,
    months_active=24,
    usual_counterparty_countries=("GB",),
)

result = monitor("AML-002", transactions, profile, Policy(), as_of=BASE)
print(render(result, Policy()))
```

`result.score`, `result.alerts`, `result.disposition`,
`result.transactions_reviewed`, `result.total_volume` and
`result.summary` are all available directly for a service that drives a
worklist rather than printing a report.

`monitor_batch` runs the whole book in one call, and `render_queue`
produces the analyst's worklist ordered by seriousness.

## Run the demo

```bash
make demo
```

Six accounts: a salary account that does exactly what it says, a
structurer, a pass-through that is also a funnel, an account that woke
up after two years of silence, a cash business, and a payment to a
sanctioned jurisdiction.

```
  AML-003           155       4  FILE A SAR
  AML-006           155       3  FILE A SAR
  AML-002           125       3  FILE A SAR
  AML-004            75       2  ESCALATE TO THE FINANCIAL CRIME TEAM
  AML-005            30       1  REVIEW
  AML-001             0       0  CLOSE -- no further action
```

## Tests

```bash
make test
```

102 tests. Several are regression tests for defects found by running the
demo and reading what it produced — including a detector that crashed
on an empty transaction list, a lookback window anchored to the data
rather than to the run date, and a structuring rule that flagged an
ordinary cash business.

## Layout

```
src/aml_transaction_monitor/
  model.py       the dataclasses, enums and policy
  typologies.py  the ten detectors
  pipeline.py    score, disposition, batch monitoring
  report.py      the report, the queue and the actions
scripts/
  run_demo.py    six accounts
tests/
  test_aml_model.py
  test_aml_typologies.py
  test_aml_pipeline.py
```

## Extending it

Add a detector in `typologies.py`, add it to `DETECTORS` in
`pipeline.py`, and add its action in `required_actions` in
`report.py`. Every threshold, window, band and ratio lives in `Policy`,
so a different bank's appetite is a different `Policy` object rather
than a code change.

This is a demonstration project. It is not a production monitoring
system: the thresholds are placeholders, and a real deployment would
need scenario-based tuning against historic case data, name screening,
and a case management workflow.
