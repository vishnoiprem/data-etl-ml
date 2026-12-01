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
    revenue_by_segment={
        Segment.SMB: 96_000,
        Segment.MID_MARKET: 72_000,
        Segment.ENTERPRISE: 17_000,
    },
    win_rate=0.28,
    our_share_of_market=0.18,
)

print(render_report(changes, position, plan))
```

## What the report gives you

**Where we sit, per segment** — our price against the cheapest
competitor and the middle of the market. **Threats, priced** — each
threat says what they did, where we sit against them, and what it
could cost. **Opportunities, separately** — a competitor raising their
price is never filed as a threat.

```
==============================================================================
COMPETITOR PRICE MONITOR
==============================================================================
Snapshot     : 2026-11-30
Changes seen : 7
Our price index: 0.98x the market average
Revenue at risk: $1,457 per month (mid_market only)

------------------------------------------------------------------------------
WHERE WE SIT
------------------------------------------------------------------------------
  segment          our price    cheapest     gap   market mid  competitors
  mid_market            249$        149$    +67%         179$            3
    cheapest: Dataflow   our plan: Growth
  smb                    49$         39$    +26%          64$            2
    cheapest: Dataflow   our plan: Starter

------------------------------------------------------------------------------
THREATS
------------------------------------------------------------------------------
  [CRITICAL] Dataflow -- Team
      cut their price by 25% ($199 -> $149); we are 67% above the cheapest in mid_market
      action: review_pricing
      revenue at risk: $1,457 per month

  [MEDIUM] Loopware -- Pro (new)
      launched a new plan at $179 per month
      action: review_pricing

  [MEDIUM] Metrik -- Enterprise
      launched a new plan at $1,199 per month
      action: review_pricing

------------------------------------------------------------------------------
OPPORTUNITIES
------------------------------------------------------------------------------
  Metrik -- Starter
      raised their price by 51% ($59 -> $89)

------------------------------------------------------------------------------
EVERY CHANGE
------------------------------------------------------------------------------
  Dataflow        Team                decrease        $199 -> $149      -25%
  Metrik          Starter             increase         $59 -> $89       +51%
  Loopware        Pro (new)           new               -- -> $179      +100%
  Metrik          Enterprise          new               -- -> $1,199    +100%
```

**Changes that need no action, and why** — so you can see the monitor
looked at them.

And one line for a log:

```
price index 0.98x, 3 threat(s), 1 opportunity(ies), $1,457/mo at risk (mid_market only)
```

## The price gap is not a share of revenue

The gap in the table above — **+67%** — says how much dearer we are
than the cheapest competitor. It is a **price ratio**. It is not the
share of our revenue that is at risk, and it is not a probability that
we lose a deal.

Multiplying revenue by it is the mistake this number is easiest to
make, and it is the mistake this tool used to make. `67%` of $92,500
is $62,000 of revenue supposedly evaporating because we are two-thirds
dearer than Dataflow. That is not what a price gap means.

What it does mean is: *how likely* is this gap to flip a deal. So it
enters as a **probability**, measured against our own price:

```
flip probability = price gap ÷ our price
```

We charge $249 and the cheapest is $149, so the gap is $100 and the
probability is 100/249 = 0.40. A gap equal to our whole price would
be a certain loss; a gap of a few dollars against a $249 plan is
almost nothing. Note the denominator: **our price**, not theirs. "We
are 67% dearer" is a statement about their price, and it says nothing
about how much of a deal we lose.

Then the three factors multiply, and they are three different kinds of
quantity:

```
revenue at risk = revenue × win rate × share lost to a cheaper rival × flip probability
```

The revenue that flips is the **whole** of it. If we lose the customer
we do not earn their $249 a month — we earn nothing. The gap says how
*likely* that is; it is not a fraction of the revenue that disappears.

On the demo's numbers, that is **$1,457 a month** rather than the
$3,129 the old code produced.

One more thing the gap is not: it is not measured against *their*
price. A competitor who cuts from $199 to $149 changes the gap by 25%
and changes the risk by nothing at all if we were already $100 above
them either way.

## The revenue is per segment, because the book cannot be split

The revenue at risk comes out of a segment's own revenue. The tool
asks for it that way — `revenue_by_segment={Segment.SMB: 96_000, ...}`
— rather than taking one total for the book and dividing it up itself.

It used to divide it up by **our unit prices**. A plan that costs
$1,000 a month got ten times the weight of one that costs $100, which
says nothing at all about how much revenue each segment brings. Two
segments with equal revenue at $1,000 and $100 came out at **$27,273**
where the truth was **$60,000** — 55% under.

That is not a rounding error, and no substitute weight fixes it,
because the problem is not the weight. Without knowing how the book's
revenue divides across the segments, there is no way to know which
segment's gap matters. Splitting the total **evenly** was measured as
well, and it is off by **279%** in the case that matters most: the
segment carrying the book has a small gap, and the segment with the
large gap carries almost none. The truth is $14,500 and every
total-only method says $55,000, which would send the pricing team to
fix the wrong thing.

So the tool asks. A segment that is not in the map has no risk
attached to it — we do not sell into it, so a price gap there cannot
cost us anything — and a caller who has no revenue map gets no figure
at all, which is better than a wrong one.

The figure also says what it covers:

```
Revenue at risk: $1,457 per month (mid_market only)
```

Because a figure that comes from one segment is not the whole book,
and only the second version can be checked.

## The inputs are shares, and a share outside zero to one is refused

`win_rate`, `share_lost_to_cheaper` and `our_share_of_market` are
shares of something. A win rate of 2.0 is not a win rate — it is a
mistake in the numbers.

Clamping it would produce a plausible-looking figure that came from
nowhere, and the reader would have no way of knowing. So the tool
refuses it:

```python
>>> revenue_at_risk(position, {Segment.MID_MARKET: 100_000}, 2.0)
ValueError: win_rate must be between 0 and 1, got 2.0
```

That also means the result cannot exceed the revenue: every factor is
a share, and a product of shares is a share.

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

**The whole book is the segments added up, each on its own revenue.** A
big gap in a small segment must not be averaged away by a small gap
in a big one, and a segment with no revenue must not carry anything.
Each segment's revenue and its own flip probability multiply
together, and the segments are then added up — rather than averaging
the gaps first and applying the result to everything.

**The figure says which segments it covers.** A figure that comes from
one segment is not the whole book, and only the version that says so
can be checked.

**A plan with no feature list is excluded from the feature
comparison.** It would look infinitely expensive per feature, which is
the wrong direction to be wrong in.

**A big cut from a tiny competitor is not critical.** Severity is
capped when the competitor has a small share of the market.

## How it is checked

`make regressions` breaks each of the thirty-one defects that were
found while building this, one at a time, and checks the test suite
fails every time. A defect the suite still passes is not guarded by
anything.

Two of them are worth naming here, because they produced numbers that
looked right and meant something else:

- The price gap was multiplied straight into the revenue, as though
  "we are 67% dearer" meant "67% of our revenue is at risk". The
  number came out at $3,129 a month for a threat that is worth
  $1,457. The gap is a price ratio; it belongs in the model as a
  probability, not as a share of revenue.
- The whole book's revenue was split across the segments by **unit
  price**, so a $1,000 plan got ten times the weight of a $100 one.
  Two segments with equal revenue came out at $27,273 where the truth
  was $60,000. The revenue is now asked for per segment, because the
  book cannot be split without guessing.

Several of the reverts passed silently on the first run, and in every
case the cause was the same: the fixture did not isolate the rule. A
test that used a price gap of 0.67 could not tell the correct
formula from the wrong one, because both of them multiplied by
something close to 0.67. A test that sorted an already-sorted list
could not tell a sort from no sort at all. The cure was to fix the
fixture, never to weaken the assertion.

One of them needed a fix to the checker itself. "A segment where we
are cheapest is not a risk" was guarded in **two** places — the
segment function filtered on the gap, and the flip probability
returned zero for a gap that was not positive — so breaking either
one on its own changed nothing and the revert passed silently. The
checker now takes a revert that touches two files and puts both
guards back at once, and the edits to one file accumulate rather than
overwriting each other.

## Layout

```
src/price_monitor/
  model.py     competitors, plans, price points, changes
  detect.py    comparing two snapshots
  position.py  where we sit against the market
  respond.py   what to do about it
  report.py    text rendering
tests/         76 tests
```
