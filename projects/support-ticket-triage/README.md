# Support Ticket Triage

Classify every ticket, route it to the right team, and know which ones
will breach their SLA before they do.

## The problem this solves

A support inbox does not fail because nobody reads the tickets. It
fails because three things happen at once:

- **Keywords misfile the urgent tickets.** "Site is down for everyone"
  contains "log in", so it gets filed as a password problem and sent to
  the account queue — where it sits. A ticket describing a data leak
  mentions webhooks, so it goes to the integration team, who cannot act
  on it.
- **Priority is one number for two different things.** A single user
  cannot log in is *low severity* and *high priority* — one person, but
  they are blocked. A server outage is both. Most triage systems
  conflate them.
- **SLA breaches are discovered after they happen.** By the time a
  ticket is flagged, the target has passed and there is nothing to do
  about it.

This classifies and routes on the signals that actually matter, and
predicts breaches while there is still time to act.

## The core idea

Three independent signals, each able to raise the priority on its own.
**Nothing lowers it** — a ticket that looks small but is a security
problem should not be filed as P4.

| Signal | Rule |
|---|---|
| **Blast radius** | 100+ affected users → P1; 10+ → P2 |
| **Money** | $10k+ revenue at risk → P1; $1k+ → P2 |
| **Gravity** | Security or data loss → P1; full outage → P1; one user blocked → P2 |

## Classification overrides

The keyword vote gets three cases wrong in ways that matter, so
explicit overrides run first:

| Override | Why |
|---|---|
| **Security** | A leak is a security ticket even if it mentions webhooks or invoices. Routing it to the integration team wastes the time of people who cannot act on it. |
| **Outage** | "The site is down for everyone" contains "log in". Filing a full outage as a password problem is how an outage goes unnoticed for an hour. |
| **Churn threat** | "This is unacceptable, we are cancelling our subscription" mentions "subscription". That is a retention conversation, not a billing question. |

## Breach forecasting

A ticket's countdown is not just its age. It is:

```
margin = hours left on the target
         − hours waiting in the queue
         − hours of work left
```

The queue wait is counted **within each queue**, not across the whole
desk. Each queue gets an equal share of capacity, because work is done
queue by queue. Counting across the whole desk would make a ticket in a
busy queue look more endangered than it is and one in an empty queue
look safer than it is.

## Quick start

```bash
../../.venv/bin/python scripts/run_demo.py
```

## Usage

```python
from support_ticket_triage import (
    Category, Desk, Priority, RoutingRule, Ticket, triage, render_full,
)

desk = Desk(
    tickets=[...],
    staffed_hours_per_day=8.0,
    headcount=3,
    tickets_per_agent_hour=2.0,
)

rules = (
    RoutingRule(
        name="security to security team",
        category=Category.OTHER,
        queue="security",
        priority=Priority.P1,
        tag="security",
        keywords=("data leak", "breach", "compromised"),
    ),
    RoutingRule(name="billing", category=Category.BILLING, queue="billing"),
)

result = triage(desk, rules)
print(render_full(result))
```

### Routing rules

Rules are evaluated in order and the first match wins. A rule can match
on category, on keywords, and on account tier. Rules tagged `security`
are checked **first** and match on content alone, so a leak reaches the
security team regardless of how it was categorised.

### What every assignment carries

The category, the priority, the queue, any tags, a plain-English
rationale, and the full set of signals behind the decision — so a
support lead can disagree with it and see exactly why.

## Project layout

| File | Purpose |
|---|---|
| `src/support_ticket_triage/model.py` | Tickets, categories, priorities, routing rules, SLAs |
| `src/support_ticket_triage/classify.py` | Category and priority classification |
| `src/support_ticket_triage/sla.py` | SLA status and breach forecasting |
| `src/support_ticket_triage/triage.py` | The whole desk in one pass |
| `src/support_ticket_triage/report.py` | Text rendering |
| `scripts/run_demo.py` | A worked example |
| `tests/` | Unit tests |

## Tests

```bash
../../.venv/bin/python -m pytest
```

## Assumptions

- Classification is keyword-based, not learned. It is fast, needs no
  training data, and every decision is explainable — which matters more
  than accuracy for a support desk where a human can override.
- Effort per ticket is estimated from the queue position and priority,
  not measured. Replace `tickets_per_agent_hour` with your real number.
- Each queue gets an equal share of desk capacity. If one queue has two
  people on it and another has one, model that with separate `Desk`
  objects or adjust the capacity.
- The clock keeps running while a ticket is waiting on the customer.
  The `WAITING_ON_CUSTOMER` status is recognised, but no automatic
  pause is applied.
