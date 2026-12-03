# Invoice Reminder Service

Work out what you are owed, chase it in the right order, and know what
you can actually count on.

## The problem this solves

Most businesses have the same receivables problem, and it is never a
"write more emails" problem:

- **The most overdue invoices are the ones nobody touches.** Automation
  ladders stop sending at some point, and whatever sits past that point
  falls through the cracks — which is exactly where the money you are
  most worried about ends up.
- **Not every overdue invoice deserves your time.** A $12,000 invoice 5
  days late and a $200 invoice 90 days late look identical in a list.
  One is worth an email; the other is probably never going to be paid.
- **A reminder that does not say what happens next is just an
  annoyance.** The tone has to escalate, and the final one has to be
  true.
- **Disputed invoices must never get a collection email.** Sending one
  makes the dispute worse and can lose the account.

This service handles all four: it ranks what to chase by expected
recovery per hour of effort, escalates the tone honestly, holds
disputes back for a human, and never silently drops an invoice.

## Quick start

```bash
../../.venv/bin/python scripts/run_demo.py
```

## The core idea

```
expected recovery   =   amount   ×   probability of collection
───────────────────────────────────────────────────────────────
value per hour      =   expected recovery   ÷   hours to chase
```

The probability of collection falls as an invoice ages — that is what
makes a 5-day-late invoice worth more attention than a 150-day-late one
of the same size. Dividing by effort then makes a $12,000 invoice at
the "second reminder" stage beat a $200 invoice at the escalation
stage, even though the second one is older.

Not-yet-due invoices sort last. There is no chasing to prioritise them
for, and reporting a huge "value per hour" for one would put it at the
top of the chase list, which is exactly backwards.

## The reminder ladder

| Stage | Fires at | Tone | What it tells the customer |
|---|---|---|---|
| Early | N days before due | Heads-up | No action needed if scheduled |
| Courtesy | grace + 1 day | Friendly | Pay online, or tell us what's wrong |
| Second | grace + 7 days | Firm | Payment is needed; give us a date |
| Final | grace + 21 days | Formal | Collections in 7 days; disputes pause it |
| Escalation | grace + 45 days | Internal handoff | *Not sent* — a note to a person |

The escalation stage is deliberately **not** an email. Once an invoice
passes the auto-send stage it needs a human decision — call, payment
plan, or write-off. Dropping it silently is the classic receivables
leak.

## Usage

```python
from invoice_reminder_service import (
    DunningPolicy, Invoice, Portfolio, analyse, render_full,
)

portfolio = Portfolio(
    invoices=[...],
    policy=DunningPolicy(
        grace_days=3,
        stop_at_stage=ReminderStage.FINAL,
        early_reminder_days=7,
    ),
    collected_on=date(2026, 11, 30),
)

report = analyse(portfolio)
print(render_full(report))
```

### What the report tells you

| Output | Meaning |
|---|---|
| `cash.outstanding` | Everything still owed |
| `cash.overdue` | How much of that is late |
| `cash.expected_next_30_days` | What to plan on landing in 30 days |
| `cash.at_risk` | Overdue value that is unlikely to be collected |
| `cash.weighted_days_outstanding` | How old the money is, weighted by value |
| `collection_rate` | Share of invoiced value collected |
| `on_time_rate` | Share of paid invoices paid by the due date |
| `overdue_by_bucket` | Outstanding value per age band |

### Chasing priorities

`report.recoveries` is the ranked chase list. Each entry carries the
amount, the estimated collection probability, the expected recovery,
the estimated hours to chase, the value per hour, and a plain-English
reason for its position.

## Project layout

| File | Purpose |
|---|---|
| `src/invoice_reminder_service/model.py` | Invoices, statuses, the dunning policy, the portfolio |
| `src/invoice_reminder_service/reminders.py` | Builds the reminders, one stage at a time |
| `src/invoice_reminder_service/forecast.py` | Recovery estimates and the cash position |
| `src/invoice_reminder_service/report.py` | Text rendering |
| `scripts/run_demo.py` | A sample receivables book, analysed end to end |
| `tests/` | Unit tests |

## Tests

```bash
../../.venv/bin/python -m pytest
```

## Assumptions

- Collection probability is modelled by stage, from a `PaymentCurve`.
  The default curve is a guess; replace it with your own history.
- Effort per stage is a rough hour estimate, not a measurement.
- "Expected in 30 days" counts overdue invoices with a collection
  probability of 15% or better — escalated invoices are excluded
  because they are not landing this month.
- Reminders are generated, not sent. Wiring this to an email provider
  is a separate concern and deliberately out of scope.
