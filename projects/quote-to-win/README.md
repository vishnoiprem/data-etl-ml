# quote-to-win

**A price is already on the table. Accept it, counter it, or walk away?**

A seller who has quoted a price does not have a pricing problem. The
pricing is done. What they have is a *decision*, and the decision has
three answers, and two of them lose money in ways that look fine on
the page.

This project takes a quote that has been sent — the price, the work
behind it, what it costs, how likely the deal is to close, what has
already been spent trying to win it — and says which of the three
answers to give, with the numbers behind it.

It is the missing half of `proposal-generator`, which works out what
price to charge. This one starts where that one stops: the price is
on the table, and now what.

## What it gets wrong that a margin calculation gets right

A margin calculator on a quote says "18% margin, accept". That number
is wrong in the way that matters, and wrong in five other ways too.
The engine is built around six judgements, each of which produces a
plan that reads sensibly and loses money.

**One. A discount is not free money — it is a bet on the win
probability.** The quoted price is what the client pays *if you win*.
A discount is what you gave away to raise the chance of that. So a
discount sometimes *loses* expected value, and the tool has to say
so, because the seller's instinct is exactly wrong here:
discounting feels like progress and it is a bet.

**Two. The risk lives in the price, so it is subtracted before the
margin is measured.** A quote that leaves twenty percent on paper and
lands at six percent after an overrun and a change request is not a
good deal. The paper margin is the number on the proposal; the risk is
the number that decides whether taking it was worth it.

**Three. A change request eats scope, and scope is priced.** The
allowance is the expected cost of the changes, weighted by how
changeable the work actually is. A flat percentage charges the same
amount for a stable hardware delivery and a bespoke build, which is
wrong in both directions at once.

**Four. Walking away is not free.** The estimate is written, the demo
is built, the pilot is done. That money is gone unless the deal
closes. A quote that clears the floor on margin can still be the
better deal. This is the judgement that most often loses money,
because the walk-away is always felt and the sunk cost is always
forgotten.

**Five. The counter is bounded by the client's budget, not just the
floor.** A counter above what the client will pay is not a counter,
it is a refusal with extra steps. And when the client's budget cannot
reach the floor at all, there is nothing to negotiate — the deal is a
walk away, not a conversation.

**Six. A quote that is not executable is not a quote.** The line items
have to add up to the headline. A price under the cost is a loss, not
a low-margin deal. A discount past the policy maximum and a win
probability under the minimum both need a person, not a margin
calculation.

## The demo

Five quotes, each a different trap. Every scenario here is a case
where the obvious calculation gives the wrong answer, and the point
of the tool is that the wrong answer is the expensive one.

```bash
python scripts/run_demo.py
```

```
QUOTE LIST

client                   ref           quoted        floor         margin    decision
------------------------------------------------------------------------------------------
Bright & Co              Q-2026-016    $7,400.00     $7,133.82     18.1%     walk away
Cobalt Health            Q-2026-018    $312,000.00   $198,161.76   46.0%     walk away
Halcyon Foods            Q-2026-015    $23,006.00    $23,276.75    14.0%     counter
Ridgeway Dental Group    Q-2026-014    $63,102.00    $61,617.65    17.0%     counter
Meridian Freight         Q-2026-017    $27,000.00    $27,742.65    12.7%     accept

floor is the lowest price the deal can be sold at and still clear the floor margin
margin is what the deal leaves after the cost and the risk in the quote
```

Read that list again. **Cobalt Health has the best margin on the
table — 46%, against a target of 35% — and it is a walk away.** Its
chance of closing is 6%. Accepting it commits twelve hundred and fifty
hours of work to a deal that will almost certainly not happen, and the
capacity is worth more elsewhere. The margin is the best on the page
and the answer is no.

And **Meridian Freight has a margin under the floor — 12.7% — and it
is an accept.** The naive tool walks away from it. But a pilot has
already been built and an estimate already written, and $2,940 of that
cannot be recovered either way, so walking away means spending it for
nothing. The deal is $478.75 better than the walk-away, and that is
the only reason to take it.

### What the refusal says

The warning at the bottom of the summary quotes the *reason*, not just
the numbers. A quote refused for the discount, with a price above the
floor, has to be refused for the discount — "quoted $7,400 against a
floor of $7,133" tells the reader nothing about why it is on the list
at all.

```
SUMMARY
============================================================

  quotes reviewed    5
  accept             1
  counter            2
  walk away          2
  value on the table $23,361.66

  WARNING: 2 quote(s) should not be accepted:
    - Bright & Co: the discount is past what the policy allows (quoted $7,400.00 against a floor of $7,133.82)
    - Cobalt Health: the chance of closing is under the minimum (quoted $312,000.00 against a floor of $198,161.76)
```

### One quote in full

```
DECISION: Meridian Freight (Q-2026-017)
============================================================

  decision          accept
  quoted price      $27,000.00
  floor price       $27,742.65
  client budget     $28,000.00

COST
  direct            $9,625.00
  overhead          $12,993.75
  contingency       $962.50
  overrun           $0.00
  change requests   $0.00
  total cost        $23,581.25

MARGIN
  before the risk   12.7%
  after the risk    12.7%
  expected value    $2,790.54
  vs walking away   $478.75

WHY
  - the price is under the 27742.65 floor, but the deal is 478.75 better than walking away once the 2940.00 of sunk cost that cannot be recovered is counted
  - the margin of 12.7% is below the 35.0% target, and it was taken anyway because the sunk cost made it the better deal
  - the client's budget of 28000.00 leaves 257.35 of room above the floor price
  - the deal is worth 2790.54 in expectation at a 82% chance of closing
```

Note that the counter is *not* printed here — there is no counter to
make. And note the "margin below target" line: it does not read as a
reason not to take the deal, because the deal was taken and the
sentence says so.

## How the numbers are worked out

**The cost** is built from the line items. A line's direct cost is its
materials plus its hours times what an hour costs *directly* — the
salary and the tools. The overhead multiplier covers the rest of
running the business: sales, admin, rent, the software. The
contingency covers the things nobody thought of.

Putting a *billable* rate into `hourly_cost` instead of a direct cost
counts the overhead twice and prices every quote out of the market.
That is the single most expensive mistake available in this code, and
the model says so in the field's own documentation.

**The risk** is two allowances. The overrun allowance is charged only
on fixed-price lines, because a time-and-materials line's overrun is
invoiced — charging for it would price the safest lines on a quote as
though they were the riskiest. The change-request allowance is a share
of the quoted price, scaled by the cost-share-weighted change risk of
the lines, so a quote where nothing is marked changeable gets nothing
at all.

Both allowances are **already inside the total cost**, and they are
counted there once. The segment weight is a *multiplier on the risk* —
a budget client's risk is worth a fifth more than a mid-market
client's, an enterprise client's a quarter less — so it **replaces**
the risk inside the cost rather than sitting on top of it. Adding the
weighted risk on top of a cost that already carries the unweighted
risk charges the risk twice, and it charges it twice in the one place
the reader cannot check: the margin. Halcyon Foods comes out at 10%
margin that way. It is 14%.

That was a real defect in this project, and it is worth naming because
it is the kind that survives a review. The code read:

```
risk_adjusted_cost = cost.total_cost + risk_weight * (overrun + change)
```

which looks like prudence — "add a bit of extra risk for the risky
clients" — and is arithmetically a double count. The fix is to take
the unweighted risk back out and put the weighted risk in:

```
risk_adjusted_cost = cost.total_cost - base_risk + risk_weight * base_risk
```

**The floor price** is the risk-adjusted cost divided by one minus the
floor margin. It is the lowest price the deal can be sold at and still
clear the floor margin, with the risk already taken off the top. The
floor and the margin are worked out from the *same* cost, so a quote
can never clear one and fail the other.

**The win probability** moves with the price. A lower price closes
more often, and how much more depends on the segment: a budget client
changes their mind about a price far more readily than an enterprise
one. The expected value is the margin weighted by the chance of
closing.

**The sunk cost** is not added to the cost of the work — it is the
cost of *trying* to win the deal, not of delivering it. Adding it
makes the floor too high and every quote look worse than it is. It
counts once, in the comparison against walking away: only the
unrecoverable share is charged against the walk-away, because that is
the part that is gone either way.

**The counter** claims a share of the headroom between the floor price
and the client's budget, and leaves the rest as room to concede. Where
the budget is unknown it falls back to the floor plus a little, and
the report says the counter is a guess.

## Layout

```
src/quote_to_win/
├── model.py     -- the data behind a quote, and the seller's policy
├── engine.py    -- the judgement: cost, risk, floor, probability, decision
└── report.py    -- what the seller sees
scripts/run_demo.py
tests/test_qtw_engine.py
tests/test_qtw_report.py
```

`model.py` holds inputs and policy only. `engine.py` holds the
judgement and the result objects, each of which carries the reasons
for its own verdict. `report.py` renders; it is never imported from
`__init__.py`.

## Running it

```bash
pip install -r requirements.txt
python -m pytest          # 95 tests
python scripts/run_demo.py
python check_qtw_regressions.py
python check_qtw_readme.py
```

### The regression checker

`check_qtw_regressions.py` is the part that matters. It puts each of
the 30 defects found while building this project back into the source,
one at a time, and checks that the test suite notices. A defect the
suite still passes is not guarded by anything.

```
30 of 30 defects are guarded by a test
every defect found while building this is guarded by a test
```

Six of those passed silently on the first run. Each one was a
fixture that did not isolate the rule it was supposed to be testing:
a test for the overhead that used a line with no materials on it, so
charging the overhead on the wrong base looked the same; a test for
the risk weight on a mid-market client, whose weight is exactly one,
so counting the risk twice looked the same. The fix was always the
fixture, never the assertion.

The last defect found here was in that second family, and it is the
reason this checker exists. The test that guarded the risk weight was
*named* for the right rule and *commented* for the right rule — "the
risk is already inside the total cost, so taking it off again on top
would count it twice" — and then asserted the double count. A test
that reads correctly and asserts the bug is worse than no test at all,
because it looks like the guard is there.

### The README checker

`check_qtw_readme.py` checks that every block of output in this file
is what the demo actually prints — character for character, on
normalised whitespace, because the report pads its table cells and
markdown cannot be relied on to keep trailing spaces. A README that
shows made-up output is worse than one that shows nothing.
