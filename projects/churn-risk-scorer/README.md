# Churn Risk Scorer

Find the accounts about to leave, rank them by what it is worth to save
them, and say what to do about each one.

## The problem this solves

Churn dashboards usually answer a question nobody can act on: "how many
customers left last month". What a customer-success team needs is
different:

- **Which accounts are about to leave?** A list of every account with
  a churn signal, scored and explained.
- **Who should we contact first?** Not the highest risk — the one where
  the intervention returns the most per hour spent. A $180/month
  account at risk score 88 is not worth an afternoon; a $42,000/month
  account at score 79 absolutely is.
- **What should we say?** An account that has explicitly asked to
  cancel needs a save conversation. An account with unused licences
  needs a check-in.

This scores every account from behavioural signals, ranks the
interventions by expected return per hour, and explains every decision.

## The core idea

```
score       = base rate + Σ(signal weights) + adjustments
revenue at risk = MRR × expected lifetime
value per hour  = (revenue at risk × success rate) ÷ hours of effort
```

Two rules keep the score honest:

**The base rate is the real base rate.** An account with no signals
scores 22, not 0. A score of 0 would mean "this account is safe",
which is a much stronger claim than "we have not seen anything".

**Nothing lowers the priority.** Signals raise the score; the
protective signals offset it. A ticket that looks small but is a
security problem should never be filed as low risk.

## The signals

| Raises risk | Points | | Lowers risk | Points |
|---|---|---|---|---|
| Churn intent signal | +26 | | Expansion | −12 |
| Contract not renewing | +20 | | High engagement | −10 |
| Usage declining | +16 | | Champion identified | −8 |
| Downgrade inquiry | +15 | | New features adopted | −7 |
| Login frequency declining | +14 | | Long tenure | −6 |
| Support tickets rising | +12 | | | |
| Key person left | +11 | | | |
| Billing complaint | +8 | | | |
| NPS detractor | +7 | | | |

Adjustments that are not behavioural signals — seat utilisation, renewal
proximity, account size — are recorded under their own keys in the
contribution breakdown. Filing a size adjustment under "high
engagement" would claim the account is engaged when all we know is that
it is big.

## Two decisions, not one

The score says who is at risk. The **intervention** says who is worth
contacting. They are different lists, and conflating them is the usual
mistake.

| | Rule |
|---|---|
| **Do not contact** | A healthy account is never contacted, whatever it is worth. There is no point offering a save plan to a customer who is happy. |
| **Escalate on revenue** | Once there is a real risk signal, the size of the revenue sets the level of the intervention. A $480k account gets an executive escalation at a middling score; a $180 account gets a check-in email at a high one. |
| **Explicit intent wins** | A customer who has said they are cancelling is at risk whatever the weighted score came out at. The score is a heuristic; the customer telling you is not. |

## Portfolio concentration

`concentration` is the share of at-risk revenue sitting in the top 10%
of at-risk accounts. A high number means a handful of big accounts
dominate the problem — a completely different job from many small
accounts drifting away quietly.

## Quick start

```bash
../../.venv/bin/python scripts/run_demo.py
```

## Usage

```python
from churn_risk_scorer import (
    Account, Segment, Signal, build_portfolio, render_full,
)

accounts = [
    Account(
        account_id="A-1002",
        name="Meridian Retail Group",
        segment=Segment.ENTERPRISE,
        mrr=42000.0,
        tenure_months=26,
        seats=300,
        active_seats=140,
        renewal_date=date(2026, 12, 20),
        signals=frozenset({
            Signal.USAGE_DECLINING,
            Signal.SUPPORT_TICKETS_RISING,
            Signal.LOGIN_FREQUENCY_DECLINING,
        }),
    ),
]

portfolio = build_portfolio(accounts, today=date(2026, 11, 30))
print(render_full(portfolio))
```

### What you get

| Output | Meaning |
|---|---|
| `portfolio.scores` | Every account scored, most at risk first |
| `portfolio.actions` | Recommended interventions, best value first |
| `portfolio.mrr_at_risk` | Monthly revenue on accounts above the threshold |
| `portfolio.revenue_at_risk` | Lifetime revenue on those accounts |
| `portfolio.concentration` | How concentrated the risk is |
| `score.contribution` | The per-signal breakdown, so the score can be checked |
| `score.rationale` | Plain-English explanation |

## Project layout

| File | Purpose |
|---|---|
| `src/churn_risk_scorer/model.py` | Accounts, signals, weights |
| `src/churn_risk_scorer/score.py` | The scoring arithmetic |
| `src/churn_risk_scorer/intervene.py` | Intervention choice and the portfolio view |
| `src/churn_risk_scorer/report.py` | Text rendering |
| `scripts/run_demo.py` | A worked example |
| `tests/` | Unit tests |

## Tests

```bash
../../.venv/bin/python -m pytest
```

## Assumptions

- Signal weights are hand-set from experience, not learned. Every one
  is in `SIGNAL_WEIGHTS` and can be adjusted.
- Expected lifetime uses tenure as a proxy, capped at 24 months. A real
  deployment should use a fitted churn curve.
- Intervention success rates and effort hours are estimates. They are
  ordered sensibly, but they are guesses.
- The urgency discount on save offers assumes a save offer works
  better on a genuinely at-risk account than a mildly unhealthy one.
