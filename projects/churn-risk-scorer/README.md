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
score          = base rate + Σ(signal weights) + adjustments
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

## The book

```
  CHURN RISK SUMMARY
======================================================================

  Accounts                         10
  Total MRR                $  101,275
  MRR at risk              $   78,680
  Revenue at risk          $1,869,520
  Share of MRR at risk         77.7%
  Concentration               53.9%

  ------------------------------------------------------------------
  band              accounts
  ------------------------------------------------------------------
  healthy                  2
  watch                    3
  at_risk                  2
  critical                 1
  severe                   2
  ------------------------------------------------------------------

======================================================================
```

## Two decisions, not one

The score says who is at risk. The **intervention** says who is worth
contacting. They are different lists, and conflating them is the usual
mistake.

| | Rule |
|---|---|
| **Do not contact** | A healthy account is never contacted, whatever it is worth. There is no point offering a save plan to a customer who is happy. |
| **Escalate on revenue** | Once there is a real risk signal, the size of the revenue sets the level of the intervention. A $480k account gets an executive escalation at a middling score; a $180 account gets a check-in email at a high one. |
| **Explicit intent wins** | A customer who has said they are cancelling is at risk whatever the weighted score came out at. The score is a heuristic; the customer telling you is not. |

## The ranking

```
  ACCOUNTS BY RISK
======================================================================

  account                score  band               MRR        at risk
  --------------------------------------------------------------------
  Stark Industrial          90  severe         $28,000       $672,000
  Fenwick Studio            88  severe            $180         $2,520
  Meridian Retail Group     79  critical       $42,000     $1,008,000
  Redwood Manufacturing     58  at_risk         $8,500       $187,000
  Vantage Events            43  at_risk         $2,400        $26,400
  Northwind Logistics       36  watch              $45           $135
  Bluecrest Media           30  watch             $900         $7,200
  Pinnacle Foods            22  watch             $750         $3,750
  Halden Analytics           0  healthy        $12,000       $228,000
  Kestrel Partners           0  healthy         $6,500       $156,000
  --------------------------------------------------------------------

======================================================================
```

The list of who to contact is **not** the risk table. It is ordered by
what each intervention returns per hour of effort, so it routinely
disagrees with the score order, and it says so when it does.

## Who to contact, and why

```
  WHO TO CONTACT
======================================================================

  account                score  intervention                 at risk         saves
  --------------------------------------------------------------------
  Meridian Retail Group     79  executive_escalation      $1,008,000      $600,264
  Stark Industrial          90  executive_escalation        $672,000      $403,200
  Redwood Manufacturing     58  executive_escalation        $187,000       $93,687
  Vantage Events            43  save_offer                   $26,400       $10,491
  Pinnacle Foods            22  email_checkin                 $3,750          $750
  Bluecrest Media           30  success_manager_call          $7,200        $2,880
  Fenwick Studio            88  email_checkin                 $2,520          $504
  --------------------------------------------------------------------

  Meridian Retail Group:
    Executive escalation: $1,008,000 at stake, about 4.0 hours of effort, roughly a 60% chance of saving it -- about $600,264 expected back.
  Stark Industrial:
    Executive escalation: $672,000 at stake, about 4.0 hours of effort, roughly a 60% chance of saving it -- about $403,200 expected back.
  Redwood Manufacturing:
    Executive escalation: $187,000 at stake, about 4.0 hours of effort, roughly a 50% chance of saving it -- about $93,687 expected back.
  Vantage Events:
    Save offer: $26,400 at stake, about 2.0 hours of effort, roughly a 40% chance of saving it -- about $10,491 expected back.
  Pinnacle Foods:
    Email checkin: $3,750 at stake, about 0.2 hours of effort, roughly a 20% chance of saving it -- about $750 expected back.
  Bluecrest Media:
    Success manager call: $7,200 at stake, about 1.0 hours of effort, roughly a 40% chance of saving it -- about $2,880 expected back.
  Fenwick Studio:
    Email checkin: $2,520 at stake, about 0.2 hours of effort, roughly a 20% chance of saving it -- about $504 expected back.

  Note: Stark Industrial has the highest risk score (90) but is not at the top of this list, because only $672,000 is at stake. Meridian Retail Group is worth $1,008,000. This list is ranked by what each intervention returns per hour spent, not by risk score.

======================================================================
```

## The rules that decide it

Each intervention has a floor: the revenue at risk below which it is
not worth its own effort. These live in `INTERVENTION_MIN_REVENUE`.

| Intervention | Effort | Success rate | Revenue floor |
|---|---|---|---|
| `monitor` | 0.0 h | 0% | $0 |
| `email_checkin` | 0.25 h | 20% | $500 |
| `success_manager_call` | 1.0 h | 40% | $5,000 |
| `save_offer` | 2.0 h | 55% | $20,000 |
| `executive_escalation` | 4.0 h | 60% | $50,000 |

Three rules govern the choice:

**Revenue sets the level.** An account gets the most expensive
intervention whose floor its revenue at risk clears.

**Explicit intent promotes by one step — and no further.** A customer
who has said they are cancelling gets one step up the list, but never
past what the money justifies. A customer paying $180 a month does not
get an hour of a success manager's time, even when they ask to leave.
The old code ignored the floor entirely and gave exactly that account
a call, at four times the effort for less return per hour.

**Explicit intent is never ignored.** An account that has told you it
is leaving is never left on `monitor`, however small it is.

## The rationale has to add up

Every recommendation is a sentence explaining itself, and the chance it
quotes is the same chance the expected saving was computed from. A save
offer on a middling-risk account is worth much less than its headline
55%, and the sentence says so.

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

## How it is checked

```
python3 -m pytest                # the suite
python3 check_cr_regressions.py   # every defect is guarded by a test
python3 check_cr_readme.py       # every output block is what the demo prints
```

`check_cr_regressions.py` puts each of the 12 defects back into
the code and checks that the suite fails. A defect the suite still
passes is a defect nothing is guarding, and the fix is always to write
the missing test — never to weaken the assertion.

`check_cr_readme.py` checks that every block of report output quoted
above is what the demo actually prints, character for character.

The defects worth knowing about:

- **The published thresholds were never read.** `INTERVENTION_MIN_REVENUE`
  was defined, exported and never used, while the numbers it held were
  written out inline in the function that picks the intervention. A
  reader who changed a floor in that table would have seen no effect
  and no error.
- **Explicit intent overrode the thresholds rather than shifting them.**
  An account with $500 at stake and an explicit churn signal was given
  a one-hour success-manager call, though the table says that call
  needs $5,000. The promotion was value-destroying: at the published
  success rates the call returned $200 per hour against the email's
  $400.
- **The rationale quoted the wrong chance.** The urgency discount was
  applied to the arithmetic and not to the sentence, so a save offer
  was described as a "55% chance" while the figure printed beside it
  came from 40%. Three of the seven accounts in the demo were
  misstated, the worst by 15 percentage points.
- **The ranking key was described as something it was not.** The
  module said the list was ordered by revenue at risk discounted by
  how likely the intervention was to work. It is actually that, divided
  by the hours the intervention costs — a cost adjustment the
  description omitted entirely.
- **A settled account scored as no risk at all.** An account with no
  signals was given the population base rate of 22, because a score of
  0 would mean "this account is safe", which is a much stronger claim
  than "we have not seen anything".
- **The revenue at risk ignored the length of the relationship.** A
  customer who leaves after six months costs six months of revenue,
  not twelve.

## Assumptions

- Signal weights are hand-set from experience, not learned. Every one
  is in `SIGNAL_WEIGHTS` and can be adjusted.
- Expected lifetime uses tenure as a proxy, capped at 24 months. A real
  deployment should use a fitted churn curve.
- Intervention success rates and effort hours are estimates. They are
  ordered sensibly, but they are guesses.
- The urgency discount on save offers assumes a save offer works
  better on a genuinely at-risk account than a mildly unhealthy one.
