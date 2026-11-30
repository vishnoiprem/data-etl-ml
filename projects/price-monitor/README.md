# Competitor Price Monitor

Watch what competitors charge — and say what to do about it.

## The problem this solves

A price monitor that says "Dataflow cut their price by 25%" is a
notification service. It pushes the problem at you and leaves you to
work out whether it matters.

Most of the time it does not. They cut their price in a segment you
do not sell into. They are 2% of the market. They are already more
expensive than you. They removed a feature, which is a downgrade
rather than a cut. Or they raised their price, which is good news and
should never be on the same list as a threat.

This one sorts the changes into threats and opportunities, prices the
threats, and tells you what to do about each.

## Usage

```python
from price_monitor import OurPlan, PricePoint, Segment, run, render_report

our_plans = [
    OurPlan(
        plan_name="Growth",
        segment=Segment.MID_MARKET,
        price=249,
        features=frozenset({"sso", "audit_log", "api_access"}),
    ),
]

changes, position, plan = run(
    previous_snapshot,
    current_snapshot,
    our_plans,
    snapshot_date=today,
    monthly_revenue=185_000,
    win_rate=0.28,
    our_share_of_market=0.18,
)

print(render_report(changes, position, plan))
```

## What the report gives you

**Where we sit, per segment** — our price against the cheapest
competitor and the middle of the market.

```
  segment          our price    cheapest     gap   market mid  competitors
  mid_market            249$        149$    +67%         179$            3
    cheapest: Dataflow   our plan: Growth
```

**Threats, priced.** Each threat says what they did, where we sit
against them, and what it could cost.

```
  [CRITICAL] Dataflow -- Team
      cut their price by 25% ($199 -> $149); we are 67% above the cheapest in mid_market
      action: review_pricing
      revenue at risk: $3,129 per month
```

**Opportunities, separately.** A competitor raising their price is
never filed as a threat.

**Changes that need no action, and why** — so you can see the monitor
looked at them.

## Design notes

**A move smaller than $1 is noise.** Billing systems round. Reporting
those as price changes trains people to ignore the monitor.

**A rename is not a new plan.** "Pro" becoming "Pro (new)" at the same
price is the same plan. A competitor launching a cheaper tier
alongside their existing one *is* a new plan. The price is what tells
them apart.

**A missing feature list is not a feature removal.** If the new
snapshot records no features, the features were not removed — they
were not recorded. Treating that as a removal made every
un-recorded snapshot look like a competitor stripped their plan.

**A downgrade is reported even when the price did not move.** The
feature check runs before the "unchanged" test, because losing a
feature at the same price is exactly the case where nothing about the
number changed and something important did.

**The risk uses the gap that exists after their cut.** Their cut has
already happened; the question is what it does to us. Applying the
size of the cut on top of a gap that already reflected it counted the
same thing twice and made the number a quarter of what it should
have been.

**The risk is per segment.** A competitor who cut their price in one
segment only threatens that segment. Running the whole-book figure
diluted the threat by averaging it with segments where nothing
happened.

**A plan with no feature list is excluded from the feature
comparison.** It would look infinitely expensive per feature, which is
the wrong direction to be wrong in.

**A big cut from a tiny competitor is not critical.** Severity is
capped when the competitor has a small share of the market.

## Layout

```
src/price_monitor/
  model.py     competitors, plans, price points, changes
  detect.py    comparing two snapshots
  position.py  where we sit against the market
  respond.py   what to do about it
  report.py    text rendering
tests/         32 tests
```
