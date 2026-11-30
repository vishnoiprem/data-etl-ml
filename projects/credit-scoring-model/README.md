# SME Credit Scoring Model

Score a business for credit — and say when the model itself has stopped working.

## The problem this solves

A bank's credit scoring model turns a set of facts about a business into a score, a grade, a probability of default and a decision. Getting the score right is only half of it. The other half is knowing whether the score still means anything.

A scorecard is calibrated on a population: the mix of leverage, cover, margin and trading history the bank saw when the bands were written. Score the same business a year later and it is a different population — the economy moved, the bank's book grew, the sector mix shifted — and the number the model produces no longer says what it said.

Most models find this out from the losses, which arrive eighteen months late. This one checks the inputs instead, every time the book is run, and says whether the model can still be trusted.

So: two things, in one project.

**The score.** A scorecard with written-down bands, a grade scale, a probability of default, a lending decision and a facility limit. Every band is a judgement written in plain language so it can be challenged — "leverage above 100% is worth nothing" is an argument anyone can have an opinion about; a score is not.

**The model health.** Population Stability Index on every feature the model reads. A leading indicator: it says the model has drifted before the defaults arrive.

```
==============================================================================
  CREDIT SCORING RESULT
  SME-004 -- score 260, grade D
==============================================================================

------------------------------------------------------------------------------
  THE RESULT
------------------------------------------------------------------------------
  Score                       260
  Grade                       D (Weak)
  Probability of default      31.55%
  Decision                    ACCEPT WITH CONDITIONS
  Requested                   300,000
  Maximum facility            300,000

------------------------------------------------------------------------------
  HOW THE SCORE WAS BUILT
------------------------------------------------------------------------------
  leverage             10 points   Debt is over three quarters of the assets
  coverage             45 points   Earnings cover the interest one and a half to three times
  margin               35 points   Profit margin between 3% and 8%
  trading_history      55 points   Trading for three to five years
  documentation        70 points   Audited accounts, cash flow statements, management accounts and trade references
  sector               45 points   Medium risk sector

  ..................  260 points

------------------------------------------------------------------------------
  WHY IT SCORED THAT WAY
------------------------------------------------------------------------------
  - Debt is over three quarters of the assets
  - Profit margin between 3% and 8%
  - Earnings cover the interest one and a half to three times

------------------------------------------------------------------------------
  WHAT HAS TO BE TRUE OF THE FACILITY
------------------------------------------------------------------------------
  1. The facility must be secured by a first charge over the business assets.
```

## What it does

**Scores the ability to repay, not the character.** A company with a strong balance sheet and a short trading history is not a bad risk; it is an unfamiliar one. A profitable trading company with three years of losses is a bad risk however comfortable its owner looks.

**Measures interest cover the way the accounts allow.** Where the interest cannot be derived — no debt, or a business founded last year — the ratio is treated as unlimited rather than as zero. Zero would say "no cover at all", which is the opposite of the truth.

**Separates numeric factors from categorical ones.** Leverage, cover, margin and trading history are looked up by value. Sector risk is looked up by name, because a sector is not a ratio and there is no threshold to fall either side of. Trying to force both into one band shape is what produces bands with identical bounds — a band that cannot be looked up, and a band the model itself rejects.

**Does not call the sector a weakness.** Every borrower is in a sector. Telling the best borrower in the book that the problem is that it is in a sector says nothing about whether it should be lent to. The sector affects the score; it is not a finding about this borrower.

**Pins the probability curve to the calibration score.** At the calibration score of 400 the probability of default is 5%, which is roughly what a well-run SME book looks like. A D grade reads around 25–35%, an F above 90%. The curve is calibrated against the grade boundaries, not picked.

**Asks a sole trader for a personal guarantee, not a charge over business assets.** A sole trader has no shares and no company assets to charge. The security is the person.

**Counts the bank's own exposure against the cap, and only the bank's.** Suppliers, landlords and factoring companies are not this bank's exposure. Treating them as such would refuse lending to almost every business with working capital facilities.

**Offers nothing to a business with no room.** A borrower who passes on score but has no exposure headroom is declined, not accepted with conditions and a nil facility.

**Watches the population, not just the book.** PSI on every feature, with the bins cut at the baseline's own quantiles. The two populations are binned against the same edges and merged symmetrically, so the measure is a real distance rather than an artefact of two differently shaped bin structures.

## The scorecard

| Factor | How it is looked up | Weakest | Strongest |
|---|---|---|---|
| `leverage` | debt over assets | 0 | 90 |
| `coverage` | earnings over interest | 0 | 90 |
| `margin` | profit over revenue | 0 | 80 |
| `trading_history` | years trading | 0 | 90 |
| `documentation` | count of documents | 0 | 70 |
| `sector` | by name | 10 | 80 |

500 points is the ceiling. The score is mapped onto six grades and then onto four decisions.

## The grades and the decisions

| Grade | Score | Meaning |
|---|---|---|
| A | 480+ | Strong |
| B | 400+ | Good |
| C | 320+ | Acceptable |
| D | 250+ | Weak |
| E | 180+ | Poor |
| F | below 180 | Very high risk |

| Decision | When |
|---|---|
| `DECLINE` | Below the minimum score, or no room to lend |
| `ACCEPT_WITH_CONDITIONS` | A D grade: security, guarantees, monthly management accounts |
| `REFER` | The bottom of the C grade: close enough to the line that a credit officer should look |
| `ACCEPT` | Everything else |

The referral threshold and the grade boundaries have to sit in different grades. Put them on the same number and one of the four outcomes can never happen — an accept-with-conditions case that no score can produce.

## The monitoring

| PSI | Reading |
|---|---|
| below 0.10 | Stable. The model is still calibrated. |
| 0.10 to 0.25 | Moderate shift. Worth a look, recorded so the reason exists. |
| above 0.25 | Significant. The model has to be recalibrated before its scores are used again. |

## Install

```bash
cd projects/credit-scoring-model
pip install -r requirements.txt
```

## Use it

```python
from credit_scoring_model import (
    Borrower, Financials, Industry, Policy, score_borrower, render_result,
)

borrower = Borrower(
    company_id="SME-001",
    trading_name="Halden Precision Engineering",
    industry=Industry.MANUFACTURING,
    years_trading_numeric=18.0,
    financials=Financials(
        revenue=4_200_000,
        profit=840_000,
        total_assets=3_100_000,
        total_debt=620_000,
        cash=410_000,
        interest_charged=48_000,
        depreciation=210_000,
    ),
    requested_amount=500_000,
)

result = score_borrower(borrower, Policy())
print(render_result(result))
```

`result.score`, `result.grade`, `result.band`, `result.probability_of_default`,
`result.max_facility`, `result.facility_shortfall`, `result.factors`,
`result.reasons` and `result.conditions` are all available directly.

`monitor_population` takes a baseline and a current population as mappings
from feature name to values, and returns a `MonitoringReport`. `render_queue`
produces the credit book ordered by how much it needs attention.

## Run the demo

```bash
make demo
```

Six borrowers and a model health check: a strong engineering business, a new
sole trader, a distressed construction firm, a marine services company
carrying more debt than the policy allows, a caterer, and a wholesaler.

```
  ID            SCORE  GRADE  DECISION                     MAX FACILITY
  ------------------------------------------------------------------------
  SME-003         225      E  DECLINE                                 0
  SME-005         320      C  REFER TO A CREDIT OFFICER          77,500
  SME-004         260      D  ACCEPT WITH CONDITIONS            300,000
  SME-002         290      D  ACCEPT WITH CONDITIONS              2,700
  SME-006         385      C  ACCEPT                            525,000
  SME-001         465      B  ACCEPT                            775,000
```

The second half of the demo is the point of the project. The model was
calibrated on last year's population. This year's book has drifted — more
leverage, thinner cover — and the monitoring says so before any of it
defaults.

```
  leverage             PSI   0.936   SIGNIFICANT
  coverage             PSI   0.676   SIGNIFICANT
  margin               PSI   0.439   SIGNIFICANT
  trading_history      PSI   0.110   MODERATE
  documentation        PSI   0.000   STABLE
```

## Tests

```bash
make test
```

106 tests. Several are regression tests for defects found by running the demo
and reading what it produced — a probability curve that was inverted at both
ends, a decline that still reported a facility limit, an accept-with-conditions
outcome no score could produce, a "no profit" band that was unreachable, and
PSI bins that did not line up between the two populations.

## Layout

```
src/credit_scoring_model/
  model.py      the dataclasses, enums and policy
  scorecard.py  the bands and their points
  scoring.py    factors, grades, decisions, facilities
  psi.py        population stability monitoring
  report.py     the reports
scripts/
  run_demo.py   six borrowers and a model health check
tests/
  test_cs_model.py
  test_cs_scoring.py
  test_cs_psi.py
  test_cs_report.py
```

## Extending it

Every band, threshold, grade boundary and policy limit is in `DEFAULT_SCORECARD`
or `Policy`, so a different appetite is a different object rather than a code
change. To add a factor, add its bands to the scorecard, add an extractor in
`FEATURE_EXTRACTORS`, and score it in `score_factors`.

This is a demonstration project. It is not a production model: the bands and
the probability curve are placeholders, and a real deployment would need
calibration against historic outcome data, a grade review process, challenger
models, and IFRS 9 treatment. The monitoring shown here is the shape of what
a bank does; the thresholds are not the ones a bank would use.
