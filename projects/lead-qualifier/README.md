# Lead Qualifier

Decide which leads are worth a salesperson's time — and say why.

## The problem this solves

A lead list is a list of names. What you need to know is which of
those names to call on Monday, and which to leave alone.

Two things get confused in most lead-scoring tools:

- **Fit** — is this the kind of company that needs what you sell?
- **Intent** — has this person shown signs of actively looking?

A perfect-fit company with no intent is a company to nurture. A
company with urgent intent that does not need your product is a
company to leave alone. Scoring them on one axis gets it wrong in
both directions, so this scores them separately and requires both to
clear a threshold.

## Usage

```python
from lead_qualifier import FitProfile, FitSignal, IntentSignal, Lead, run, render_report

profile = FitProfile(
    target_industries=frozenset({"saas", "fintech"}),
    min_size=CompanySize.SMB,
)

leads = [
    Lead(
        lead_id="L-001",
        company="Brightpay",
        contact_name="Dana Ortiz",
        industry="fintech",
        size=CompanySize.MID_MARKET,
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset({IntentSignal.REQUESTED_DEMO}),
        deal_size=96_000,
    ),
]

result = run(leads, profile)
print(render_report(leads, result, profile))
```

```
Leads        : 7
Contact now  : 3
Contact soon : 0
Nurture     : 1
Left alone   : 2
Dropped     : 1
Pipeline    : $264,000
Expected    : $210,041 (weighted by score)
```

## What the report gives you

**Two pipeline numbers, not one.**

- `Pipeline` — the revenue of every lead worth talking to. What you
  might close if everything worked.
- `Expected` — that revenue weighted by how likely each lead is to
  close. What you should actually expect.

Reporting only the first is how sales forecasts end up wrong. A
pipeline that reads $264,000 when the realistic number is $210,000 is
a pipeline someone will plan a hire against.

**Conflicting signals.** A lead who requested a demo while already
using a competitor is worth knowing about before you call.

```
CONFLICTING SIGNALS
  Orbit Analytics
      - uses both a relevant stack and a competitor's stack
      - is a competitor customer and is evaluating alternatives
```

**Every lead's score, broken into fit and intent**, so a score of 54
is explainable rather than a black box.

## Design notes

**Fit and intent are normalised, then added.** Each is scaled onto its
own 40-point scale and combined with a base of 20. Adding the raw sums
sent every good lead past the 100 cap — three leads in the demo all
scored exactly 100, so the score could not tell a $96k deal from a
$48k one.

**The scaling is proportional, not a clip.** Clipping at the ceiling
gave a lead with 72 raw fit points and one with 40 both 40 after
clipping. Scaling by a realistic headroom keeps the ordering.

**The headroom is the top three weights**, not every positive
weight. A lead cannot fire every signal in the table, and using the
full sum gave a ceiling nothing could reach — no lead scored above 69.

**The base is not zero.** A lead with no signals is a lead nobody has
looked at yet, not a lead worth zero.

**Negative signals subtract, and the score can go negative.** Flooring
at zero made a lead whose only signals were negative look identical to
a lead with no signals — the one distinction the negative weights
exist to make.

**Revenue changes the priority, not the decision.** A $500k deal
moves up the queue. It does not get contacted on its own, and it does
not get contacted while the fit is wrong.

**Both gates must open.** Strong intent with a poor fit is
`leave_alone`. A good fit with no intent is `nurture`.

## Layout

```
src/lead_qualifier/
  model.py     leads, signals, disqualifiers, the profile
  score.py     signal weights, normalisation, conflicts, bands
  action.py    what to do, and the pipeline numbers
  pipeline.py  orchestration
  report.py    text rendering
tests/         32 tests
```
