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
| `ACCEPT_WITH_CONDITIONS` | At or worse than the policy's security threshold |
| `REFER` | The bottom of the C grade: close enough to the line that a credit officer should look |
| `ACCEPT` | Everything else |

The referral threshold and the grade boundaries have to sit in different grades. Put them on the same number and one of the four outcomes can never happen — an accept-with-conditions case that no score can produce.

## The policy decides, not the model

The scorecard says how many points a factor is worth. The policy says what the bank does with the total, and every one of its settings is read rather than assumed.

| Setting | What it decides |
|---|---|
| `minimum_score` | The score below which no credit is offered |
| `decline_score` | The score below which the application is declined outright, and the reason given |
| `refer_score` | The score below which a credit officer looks at the file |
| `security_required_above` | The grade at which collateral or a guarantee is needed |
| `max_advance_rate` | The largest share of turnover or assets a facility may be |
| `max_repayment_ratio` | The largest share of turnover the annual repayments may be |
| `minimum_interest_cover` | The cover an unsecured facility needs |
| `max_exposure_multiple` | The bank's total exposure as a multiple of turnover |

Three of these were, until recently, decoration. `security_required_above` was read as a hardcoded D no matter what the policy said, so a bank that wanted security only on the very worst grades got it on every D as well. `max_repayment_ratio` was never read at all — a facility was checked against the turnover it could be drawn on, but never against the repayments it had to service. And `min_bin_share` in the monitoring policy was validated and then ignored, so a bin holding half a percent of the population was measured on its own and could carry the whole answer.

## Four ceilings on the facility

The largest facility the policy allows a borrower is the **lowest** of four ceilings.

- **Turnover.** What the revenue supports at the advance rate.
- **Exposure.** The bank's total exposure as a multiple of turnover, less what the bank is already owed. Only this bank's lending counts: suppliers and landlords are not this bank's exposure.
- **Assets.** What the balance sheet supports, at a lower rate if the facility has to be secured.
- **Servicing.** What the turnover can actually repay.

The fourth is the one that makes the term matter. A facility of F repaid over T months costs F × 12 ÷ T a year, and the policy says that may be at most `max_repayment_ratio` of the turnover. The same business asking for the same money over sixty months and over six months is not the same request, and a ceiling that ignored the term would wave through the six-month version.

## The monitoring

| PSI | Reading |
|---|---|
| below 0.10 | Stable. The model is still calibrated. |
| 0.10 to 0.25 | Moderate shift. Worth a look, recorded so the reason exists. |
| above 0.25 | Significant. The model has to be recalibrated before its scores are used again. |

### A bin that is too small to measure

The measure compares the share of the population in each bin against the share in the same bin of the other population, and multiplies the difference by the logarithm of the ratio. A bin that holds the same share in both contributes nothing; a bin that holds ten times the share contributes a lot.

That makes a nearly empty bin dangerous. A bin holding half a percent of the population, compared against a baseline bin holding a tenth of it, produces a ratio large enough to dominate the answer. Five applications out of a thousand, landing in the same band by accident, would be read as a change in the book.

So a bin below the policy's `min_bin_share` is **merged into its neighbour** rather than measured on its own, exactly as an empty one is. The merge is symmetric: the same pair of bins is merged in both populations, because a share compared across two different ranges is worse than no number at all. A bin that is unreliable at the end of the distribution merges backwards, so the two populations are always measured over the same ranges.

The floor is not a blanket. A genuine shift of half the book is still caught — the demo's leverage figure below is 1.147, which is a book that has levered up across the board.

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
==============================================================================
  CREDIT BOOK
  6 borrowers
```

The second half of the demo is the point of the project. The model was
calibrated on last year's population of two hundred borrowers. This year's
book has drifted — more leverage, thinner cover, thinner margin — and the
monitoring says so before any of it defaults.

```
==============================================================================

------------------------------------------------------------------------------
  THE RESULT
------------------------------------------------------------------------------
  Score                       465
  Grade                       B (Good)
  Probability of default      1.89%
  Decision                    ACCEPT
  Requested                   500,000
  Maximum facility            775,000


------------------------------------------------------------------------------
  HOW THE SCORE WAS BUILT
------------------------------------------------------------------------------
  leverage             90 points   Debt is a quarter of the balance sheet or less
  coverage             90 points   Earnings cover the interest more than six times
  margin               80 points   Profit margin of 15% or better
  trading_history      90 points   Trading for ten years or more
  documentation        70 points   Audited accounts, cash flow statements, management accounts and trade references
  sector               45 points   Medium risk sector

  ..................  465 points

------------------------------------------------------------------------------
  WHY IT SCORED THAT WAY
------------------------------------------------------------------------------
  No weak factors. The borrower scored well on every factor.

------------------------------------------------------------------------------
  WHAT HAS TO BE TRUE OF THE FACILITY
------------------------------------------------------------------------------
  No conditions. The facility can be offered as it stands.
```

```
==============================================================================

------------------------------------------------------------------------------
  THE RESULT
------------------------------------------------------------------------------
  Features checked             5
  Features that have moved      3
  Model status                  NEEDS ATTENTION


------------------------------------------------------------------------------
  THE FEATURES
------------------------------------------------------------------------------
  leverage             PSI   1.147   SIGNIFICANT
      The population has shifted significantly: PSI 1.147, above the 0.25 threshold. The model has to be recalibrated before its scores are used again.
  coverage             PSI   0.260   SIGNIFICANT
      The population has shifted significantly: PSI 0.260, above the 0.25 threshold. The model has to be recalibrated before its scores are used again.
  margin               PSI   0.907   SIGNIFICANT
      The population has shifted significantly: PSI 0.907, above the 0.25 threshold. The model has to be recalibrated before its scores are used again.
  trading_history      PSI   0.021   STABLE
      The population has not moved: PSI 0.021, below the 0.10 threshold.
  documentation        PSI   0.026   STABLE
      The population has not moved: PSI 0.026, below the 0.10 threshold.

------------------------------------------------------------------------------
  NOTES
------------------------------------------------------------------------------
  - 3 feature(s) have shifted enough that the model needs recalibrating: leverage, coverage, margin.
```

Leverage has moved so far that the model has to be recalibrated. Margin has
moved almost as much. Coverage has just crossed the line. The trading history
and the documentation have not really moved at all, and the report says so
rather than padding the list.

## Tests

```bash
make test
```

137 tests. Several are regression tests for defects found by running the demo
and reading what it produced — a probability curve that was inverted at both
ends, a decline that still reported a facility limit, an accept-with-conditions
outcome no score could produce, a "no profit" band that was unreachable, PSI
bins that did not line up between the two populations, a security threshold
the policy set and the model ignored, a repayment ratio that was never read,
and a monitoring bin that could carry the whole answer on the strength of five
records.

## How it is checked

```bash
make check
```

Two checkers, and the build is not finished until both pass.

`check_cs_regressions.py` breaks the code on purpose — one defect at a time,
each one a real mistake that was found by running the thing and reading the
output — and runs the suite after each break. A defect the suite still passes
is not guarded by anything, and the guard has to be written before the project
is done. All 28 have to be caught.

`check_cs_readme.py` runs the demo and checks that every block of output in
this README is what the demo actually prints, character for character. A
README that quotes made-up output is worse than one that quotes none: it
tells the reader the tool produces numbers it does not produce.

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
