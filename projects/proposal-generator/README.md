# Proposal Generator

Turn a scoped project into a priced proposal — and check that the price
is actually safe before you send it.

## The problem this solves

Most proposals are wrong in the same three places, and none of them are
visible if you only look at the document:

- **The margin is thinner than it looks.** Once you add overhead
  (sales, admin, tools) and contingency (the things nobody thought of),
  the 45% you had in mind is a lot less. The contingency hours are
  billed but never worked — so the real hourly rate is well below the
  headline rate.
- **The schedule is impossible.** A task depends on something scheduled
  for the next milestone. Easy to miss by eye, embarrassing when the
  client reads it.
- **You are funding the project.** Work happens weekly; payment arrives
  at milestones. If the payment schedule trails the work, you are out of
  pocket for weeks.

This costs the proposal properly, checks all three, and tells you what
to change before you send anything.

## The core idea

```
cost   =  (hours × cost per hour)  ×  (1 + contingency)  ×  overhead
price  =  cost ÷ (1 − target margin)
```

Two rates come out of that, and they are not the same number:

| Rate | What it means |
|---|---|
| **Naive rate** | `price ÷ base hours` — the headline number you would quote |
| **Effective rate** | `price ÷ (base + contingency hours)` — what you actually earn |

The gap between them is the **rate drag**. Quoting the naive rate to
yourself is how a 45%-margin project quietly becomes a 25%-margin one.

## What it checks

| Check | Severity when it fires |
|---|---|
| Price is below cost | critical — do not send |
| Margin too thin to survive a bad month | critical |
| Impossible dependency (task needs a later milestone) | critical |
| Payment shares do not add up to 100% | critical |
| Margin below target | warning |
| One task is most of the project | warning |
| You fund the project out of your own pocket | warning |
| Contingency is cutting your rate | info |
| Long project | info |
| Too many tasks to manage | info |

Every finding carries the numbers behind it, so you can check the
reasoning rather than take it on trust.

## Quick start

```bash
../../.venv/bin/python scripts/run_demo.py
```

The demo prints three documents: the internal cost breakdown, the
client-facing proposal, and a short scope email.

## Usage

```python
from proposal_generator import (
    Milestone, Proposal, RateCard, Task, estimate, render_proposal,
)

proposal = Proposal(
    title="Retail data platform build",
    client="Meridian Retail Group",
    summary="We will build a data platform that ...",
    milestones=(
        Milestone(
            name="Discovery",
            description="We review your systems and agree the data model.",
            share_of_payment=0.20,
            due_days=14,
            tasks=(
                Task(name="Stakeholder interviews", description="Two sessions",
                     estimated_hours=12, role="delivery"),
            ),
        ),
        Milestone(...),
    ),
    rate_card=RateCard(
        cost_by_role={"engineering": 95.0, "delivery": 70.0},
        overhead_multiplier=1.35,
    ),
    target_margin=0.45,
)

est = estimate(proposal)
print(render_proposal(est))
```

## The two documents

`render_proposal` is what the client sees. It shows the scope, the
milestones, the tasks, the fee and the payment schedule — and
deliberately **not** the cost, the margin, or the overhead.

`render_internal` is the cost breakdown for you. It never leaves the
building.

## Project layout

| File | Purpose |
|---|---|
| `src/proposal_generator/model.py` | Proposal, milestones, tasks, the rate card |
| `src/proposal_generator/estimate.py` | The costing arithmetic and the checks |
| `src/proposal_generator/render.py` | The three documents |
| `scripts/run_demo.py` | A worked example |
| `tests/` | Unit tests |

## Tests

```bash
../../.venv/bin/python -m pytest
```

## Assumptions

- Contingency is a flat percentage on hours, which is crude but
  predictable and easy to argue about with a client.
- Overhead is a flat multiplier on direct cost. Real overhead does not
  scale linearly with headcount, but the flat version is the one
  clients can check.
- Each milestone's hours are treated as landing on that milestone's
  date, and payment is collected on the same date. This assumes each
  milestone's work is finished when it is invoiced.
- The peak-exposure figure assumes you pay costs as they land and
  receive milestone payments on the due date.
