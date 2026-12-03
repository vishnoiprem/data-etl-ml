# Hire Assessment

Assess a candidate for a six-figure AI role on what they have actually
done, and say plainly what is missing.

A role at a million dollars a year is not decided on a resume. It is
decided on three things, and they are three different things:

- **Money moved.** How much of the business's money this person has been
  trusted with, and what came of it. This is the scale question.
- **Systems shipped.** What actually went live, and who used it. This is
  the delivery question.
- **People led.** How many people worked for this person, and how far the
  team went. This is the leverage question.

A fourth thing is not on the resume at all and decides more than the
other three: **judgement**. Has this person been wrong in public, and what
did they do about it? Anyone can have a good year. What separates a
candidate for this job from a candidate for a good job is what happened
the time their judgement was tested.

## The idea

Six bars, judged **separately**:

| Bar | What it asks |
| --- | --- |
| money moved | how much budget were you trusted with |
| value created | how much did the business gain or save |
| people reached | how many real users used your work |
| team led | how many people worked for you |
| things shipped | how many separate things went live |
| in production | how long has something of yours been running |

Three rules do the real work.

**1. The verdict is decided by the weakest bar, not the average.** A
candidate who clears five of six bars comfortably has a problem, and an
average would say they are fine. The average of six things hides the one
that is missing, and the one that is missing is the reason the hire is
risky.

**2. Scale and scope are different axes.** A person who ran two hundred
million of budget inside a five-thousand-person company has not done
what a person who ran two million of budget and owned the whole roadmap
for it has done. The first has managed scale. The second has had the
whole thing. A candidate is strong if they have done both, and the
assessment says which one is missing rather than averaging them into a
number that hides it.

**3. Evidence somebody merely *used* is not evidence they did anything.**
A candidate who was present for a product that a million people used has
not reached a million people. Counting it would let a bystander pass for
an author. The report says what was not counted, by name.

Spend is not value either. A candidate who spent a hundred million
well has not demonstrated a hundred million of value, so budget and
value are kept apart.

## Running it

```bash
make demo          # four candidates, worked through
make test          # the tests
make regressions   # break the code on purpose, check the tests notice
make readme        # check this file quotes the demo's own output
```

## The output

The hire:

```
==============================================================================
  VP OF AI  -  Priya Raghunathan
==============================================================================

  THE VERDICT
----------------------------------------------------------------------------
    Strong hire. Priya Raghunathan clears every bar with room to spare, and
    the strongest is people reached, at 410 times the bar (410,000). The
    evidence here is theirs - things they built and owned, running in
    production, reaching real users.

  THE BARS
----------------------------------------------------------------------------
    ok    money moved     $42,000,000           well clear
    ok    value created   $93,000,000           well clear
    ok    people reached  410,000               well clear
    ok    team led        28                    well clear
    ok    things shipped  3                     well clear
    ok    in production   34 months             well clear

  THE NUMBERS
----------------------------------------------------------------------------
  Bars cleared                                  6 of 6
  Value created                            $93,000,000
  Largest budget trusted                   $42,000,000
  Judgement under pressure                      100/100
```

The near-miss. Clears five of six bars, and the one that falls furthest
short is named — not buried under an average:

```
==============================================================================
  VP OF AI  -  Daniel Okonkwo
==============================================================================

  THE VERDICT
----------------------------------------------------------------------------
    Not ready for this role. Daniel Okonkwo clears 5 of the 6 bars, and the
    one that falls furthest short is money moved - $1,500,000 against a bar of
    $10,000,000 of budget trusted. The gap is in something they have done only
    at a much smaller scale, and no good first six months turns that into
    this.

  THE BARS
----------------------------------------------------------------------------
    MISS  money moved     $1,500,000            MISSED
    ok    value created   $40,200,000           well clear
    ok    people reached  1,400,000             well clear
    ok    team led        14                    cleared
    ok    things shipped  3                     well clear
    ok    in production   41 months             well clear

  THE NUMBERS
----------------------------------------------------------------------------
  Bars cleared                                  5 of 6
  Value created                            $40,200,000
  Largest budget trusted                    $1,500,000
  Judgement under pressure                       70/100
```

And the bystander, whose numbers are large but not his:

```
==============================================================================
  VP OF AI  -  Marcus Lindqvist
==============================================================================

  THE VERDICT
----------------------------------------------------------------------------
    Not ready for this role. Marcus Lindqvist clears 2 of the 6 bars, and the
    one that falls furthest short is money moved - $500,000 against a bar of
    $10,000,000 of budget trusted. The gap is in something they have done only
    at a much smaller scale, and no good first six months turns that into
    this.

  THE BARS
----------------------------------------------------------------------------
    MISS  money moved     $500,000              MISSED
    MISS  value created   $2,400,000            MISSED
    ok    people reached  60,000                well clear
    MISS  team led        4                     MISSED
    MISS  things shipped  1                     MISSED
    ok    in production   52 months             well clear

  THE NUMBERS
----------------------------------------------------------------------------
  Bars cleared                                  2 of 6
  Value created                             $2,400,000
  Largest budget trusted                      $500,000
  Judgement under pressure                      100/100
```

He sat in a company whose pricing platform reached 900,000 people and
was worth sixty-eight million. None of that is his. The report says so:

```
  WHY  -  Marcus Lindqvist
----------------------------------------------------------------------------

    - people reached is well clear: 60,000 against 1,000 real users
    - in production is well clear: 52 months against 6+ months live
    - money moved falls short: $500,000 against a bar of $10,000,000 of budget
    trusted
    - value created falls short: $2,400,000 against a bar of $5,000,000
    created or saved
    - team led falls short: 4 against a bar of 10+ people
    - things shipped falls short: 1 against a bar of 2+ shipped in production
    - judgement under pressure has been tested and they came through it
    - not counted as their own work: the pricing platform, the data warehouse
```

## Can the gap close?

The question that decides whether this is a hire or a development. A gap
closes when the candidate has done **that thing** at a scale within one
step of the bar — half of it. Somebody who has led nine people is a
plausible lead of twelve. Somebody who has led four is not, and no good
first six months turns four into twelve.

So a gap is closeable when the candidate's own evidence reaches half the
bar for that bar, and not closeable otherwise. Below half it is a
different job.

## The first ninety days

Built from the gaps, not from a template. A candidate who is strong on
delivery and weak on the money gets a different plan from one who is the
other way round, because the gaps are what the ninety days have to be
spent on.

For somebody who is **not ready**, the plan is retitled, because a hiring
manager should not read it as a recommendation:

```
==============================================================================
  WHAT WOULD HAVE TO HAPPEN FIRST  -  Daniel Okonkwo
==============================================================================

  This is not a plan for the job. It is what would have to be
  true first if the role were to be given to them anyway.

  Days 1-30
    get the budget and the mandate in writing, because nothing else can start
    without them

  Days 31-60
    agree what success looks like, in numbers, with the people who will be
    judged on it

  Days 61-90
    put one number on the board that this role is responsible for, and show
    whether it is moving
```

Every gap gets a place in the plan. A candidate who is short on money,
on value and on people gets all three in the first phase, because
dropping two of the three would be telling the hiring manager they do
not matter:

```
  Days 1-30
    get the budget and the mandate in writing, because nothing else can start
    without them; find the two places where the money is, and prove the size
    of each before proposing anything; meet every person who would report to
    this role, one to one, before making any promises to any of them
```

## The judgement score

Out of 100, and it is not on the resume:

| | Points |
| --- | --- |
| made a call at all | 40 |
| owned it when it was wrong | 30 |
| had something they were responsible for fail | 30 |

The third is worth the most, because it is the one nobody volunteers. A
candidate who has never had a project fail has not been tested, and that
is not evidence they are careful — it is evidence they have not yet been
in a position where it could show.

## The library

```python
from decimal import Decimal
from hire_assessment import (
    Candidate, Evidence, EvidenceKind, JudgementCall, RoleProfile, assess,
)

role = RoleProfile(
    title="VP of AI",
    budget_required=Decimal("10000000"),
    value_required=Decimal("5000000"),
    users_required=1000,
    team_required=10,
    shipped_required=2,
    months_live_required=6,
)

candidate = Candidate(
    name="Priya Raghunathan",
    current_role="Head of AI",
    years_in_ai=9,
    evidence=[
        Evidence(
            title="credit decisioning engine",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("47000000"),
            budget_owned=Decimal("42000000"),
            users=410000,
            shipped=True,
            months_live=34,
            team_size=28,
        ),
    ],
    judgement_calls=[JudgementCall("shipped it", "it worked")],
    owned_a_mistake=True,
    has_fired=True,
)

a = assess(candidate, role)
print(a.verdict)        # not ready / ready / strong hire
print(a.missed)         # the bars that were not cleared
print(a.could_close)    # whether the gap is closeable
print(a.strongest)      # the thing to lead with
```

The reports are in `hire_assessment.report`: `render_summary`,
`render_evidence`, `render_gaps`, `render_plan`, `render_reasons` and
`render_role`.

## How it is tested

71 tests, and a regression checker that puts every defect found while
building this back into the code and checks that the suite fails.

```
26 of 26 defects are guarded by a test
every defect found while building this is guarded by a test
```

That is the part that matters. A passing test suite does not prove a
project works, and a test that cannot fail on the broken code is not
guarding anything. Each of the 26 defects was found by running the demo
and reading the output — the "Ready, though not by much" verdict for a
candidate who cleared every bar by 4x to 410x, the $93,000,000 with a
space after the dollar sign, the 900,000 users credited from a product
the candidate had merely used, and the ninety-day plan that silently
threw away two of the six gaps.

The rule that keeps the checker honest: **a revert that changes no
behaviour passes the suite.** So does a test that asserts a figure
appears *somewhere*. Both are failures in the checker, not passes.
