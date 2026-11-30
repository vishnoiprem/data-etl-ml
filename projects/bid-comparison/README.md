# Bid Comparison

Compare supplier quotes for the same purchase and work out which
supplier to use.

A buyer asks three suppliers to quote for the same thing, and gets
three prices back. The obvious thing is to pick the lowest one. It is
also usually wrong, and the reason is worth stating plainly:

**The three numbers are not the same thing.**

One supplier quotes a price for 200 boxes delivered to the door. Another
quotes the same price ex-works, so the buyer has to arrange and pay for
the transport. A third quotes a lower price but without tax. Comparing
8,400 with 8,100 with 6,750 compares three different things, and the
lowest of them is not the cheapest purchase.

So every quote has to be **put on a common basis** before anything can
be said about it: the same quantity, tax included, delivered, paid for
on the same terms. Once that is done the quotes can be compared, and
the comparison has to include the things that are not the price.

## What it finds

- **The landed cost** of every quote: the price, with the tax on it if
  the supplier left it off, plus the delivery, plus what the payment
  terms cost.
- **A score** out of 100 for each quote, made up of the price, the
  lead time, the payment terms, the quality, the reliability and the
  sustainability, weighted by the buyer's own judgement.
- **A recommendation**, with the margin against the runner-up shown in
  both points and money, so that a decision won by a hair is visible
  as one.
- **The things to check** before signing: a quote for the wrong
  quantity, a quote that leaves out the tax, a quote that arrives after
  the goods are needed.

## How it works

1. **The quotes are put on a common basis.** The same quantity, tax
   handled the same way, delivered to the same place, and the money
   that the payment terms cost added on.
2. **Each thing is scored** out of 100, so the weights can be applied
   to them together. The price is scored against the cheapest quote on
   the common basis, so the scores describe the spread between these
   quotes rather than an absolute number that only means something for
   this purchase.
3. **The scores are weighted** with the buyer's own weights to give
   one number out of 100 per quote.
4. **The quotes are ranked** by that number, and the recommendation
   says what it is worth against the supplier currently in use.

## The rules that are easy to get wrong

**A quote without tax is not a cheaper quote.** 6,750.00 without tax is
8,100.00 with it. The tax is added before anything is compared, so a
quote that leaves the tax out cannot win on the price.

**An ex-works quote is not a delivered quote.** The transport is part
of the purchase, and a quote with 620.00 of freight against it is not
the same purchase as one without.

**The payment terms are measured against the target, not against day
zero.** Charging for the whole payment term would make every quote
with payment terms look worse than a cash-on-delivery one, when in
fact terms are a benefit to the buyer and only a cost when they are
worse than what the buyer expects. A supplier offering 90 days when
the buyer asked for 30 earns a credit, because the buyer keeps the
cash for longer.

**The incumbent is not penalised for being the incumbent.** The
comparison says who is in use, because that is a reason to change that
a buyer should be able to see, but it does not take points off the
supplier already in use.

**The scorecard is one row per supplier.** Laid out the other way
round, with the suppliers across the top, it runs out of page as soon
as there are more than three of them, and the names have to be cut off
to fit. A scorecard you cannot read is no use for working out why one
quote was chosen over another.

## The output

```
==============================================================================
  WHICH SUPPLIER TO USE
==============================================================================

  As at 30 Nov 2026
  For 200 boxes of plasterboard

  THE RECOMMENDATION
----------------------------------------------------------------------------
  Marchmont Contracts
  8,400.00 for 200 boxes of plasterboard
  42.00 a unit, delivered and paid for
  Score 96.8 out of 100

    Marchmont Contracts is already in use, and stays the best choice.

    The lowest price on its own is Bexley Foundry at 8,100.00. It is not the
    recommendation, because the supplier is more reliable and the quality is
    better.

    That is 0.6 points ahead of Bexley Foundry, who is on 8,100.00, which is
    300.00 more.
      That is a narrow margin, and the weightings are what decide it. If the
      buyer puts more weight on price, the recommendation changes.

  WHY
----------------------------------------------------------------------------
    Marchmont Contracts scores 96.8 out of 100. The next best is
    Bexley Foundry at 96.2.

    price               96.3 out of 100
    lead time          100.0 out of 100
    payment terms      100.0 out of 100
    quality             92.0 out of 100
    reliability         95.0 out of 100

    Nothing flagged on this quote.
```

The quotes, all on the same basis. This is where the three numbers
that looked different turn into three comparable ones: Bexley's 6,750.00
is 8,100.00 with the tax, Redfern's 8,100.00 is 8,720.00 with the
transport, and Whitlock's 8,100.00 is 8,233.15 once the cost of paying
in 90 days is added.

```
==============================================================================
  THE QUOTES ON THE SAME BASIS
==============================================================================

  200 boxes of plasterboard

  SUPPLIER                        UNIT         TOTAL     FINANCE        LANDED
  ----------------------------------------------------------------------------
  Marchmont Contracts *          42.00      8,400.00        0.00      8,400.00
  Bexley Foundry                 40.50      8,100.00        0.00      8,100.00
  Redfern Hardware               43.60      8,720.00        0.00      8,720.00
  Whitlock Fixings               40.50      8,100.00      133.15      8,233.15

  ----------------------------------------------------------------------------
    * the supplier currently in use

  Every figure above is for the same quantity, delivered,
  tax included, and paid for on the same day.
```

And the scorecard that produced the ranking:

```
==============================================================================
  THE SCORECARD
==============================================================================

  SUPPLIER                PRICE   LEAD  TERMS   QUAL  RELIA   TOTAL
  ----------------------------------------------------------------------------
  Marchmont Contracts *    96.3  100.0  100.0   92.0   95.0    96.8
  Bexley Foundry          100.0  100.0  100.0   80.0   82.0    96.2
  Redfern Hardware         92.3  100.0  100.0   90.0   88.0    94.0
  Whitlock Fixings         98.4    0.0  100.0   88.0   90.0    77.0
  ----------------------------------------------------------------------------
  WEIGHT                     50     20     10     10     10     100

    PRICE  the landed cost against the cheapest quote
    LEAD   the days to arrive against the target
    TERMS  the days to pay against the target
    QUAL   the supplier's own quality score
    RELIA  the supplier's own reliability score

    * the supplier currently in use

  The weightings are the buyer's own, and they are what
  the recommendation is made on. Change them and the
  recommendation may change with them.
```

## The policy

The buyer's own rules live in `PurchasePolicy`:

| Setting | What it decides |
| --- | --- |
| `price_weight` | How much the landed cost matters, out of 100. |
| `lead_time_weight` | How much the days to arrive matter. |
| `payment_terms_weight` | How much the days to pay matter. |
| `quality_weight` | How much the supplier's quality score matters. |
| `reliability_weight` | How much the supplier's reliability score matters. |
| `sustainability_weight` | How much sustainability matters. |
| `cost_of_cash` | The cost of the cash for a year, used to value the payment terms. |
| `target_lead_time_days` | The longest the buyer is prepared to wait. |
| `target_payment_days` | The payment terms the buyer would be happy with. |

The weights have to come to 100, or the scores are not comparable to
anything.

## Using it

```python
from datetime import date
from bid import PurchasePolicy, Quote, Requirement, compare

requirement = Requirement("plasterboard", 200, "boxes", needed_by=date(2026, 12, 20))
policy = PurchasePolicy(price_weight=50.0, lead_time_weight=20.0)

result = compare(requirement, quotes, policy=policy, as_of=date(2026, 11, 30))
print(result.best.supplier)
```

`compare()` returns a `BidComparison` with the quotes on a common
basis, the ranking, the recommendation, the cheapest quote on its own
and the saving against the incumbent.

The three reports are `render_recommendation`, `render_comparison` and
`render_scorecard`. Each one fits a 78-column page.

## Running it

```
make test     # run the tests
make demo     # run the demo
make lint     # check the style
```

## The tests

The suite is 51 tests, and every defect found while building this is
guarded by one of them. `check_bid_regressions.py` proves it: it breaks
the source in each of the nineteen ways it was broken while being
built, and checks that the suite catches every one.

```
$ python check_bid_regressions.py
baseline: suite passes
  caught      the tax is not added to a quote that left it out again
  caught      the delivery is left out of the landed cost again
  caught      the cost of the payment terms is measured from day zero again
  caught      a quote that arrives too late is not flagged again
  caught      the price is scored without reference to the cheapest quote again
  caught      a score can go above a hundred again
  caught      the lead time is not scored against the target again
  caught      the ranking is by price again
  caught      the weights are not applied again
  caught      the incumbent is penalised for being the incumbent again
  caught      the saving is measured against the cheapest quote again
  caught      the scorecard is laid out with the suppliers across the top again
  caught      the report is wider than the page again
  caught      the reasons the cheapest was not taken are left out again
  caught      the reason names the wrong thing again
  caught      the margin against the runner up is left out again
  caught      the margin does not say what the extra money costs again
  caught      a narrow margin is not called narrow again
  caught      the margin line runs off the edge of the page again

every defect found while building this is guarded by a test
```

A test that cannot fail on the broken code is not guarding anything, so
each of those reverts is checked to actually change the behaviour. Three
of them were caught red-handed doing nothing. The test for the reasons
the cheapest was not taken passed with the reasons removed, because
the words "reliability" and "quality" also appear in the score
breakdown below it. The test for the incumbent not being penalised
passed with the penalty in place, because it compared two separate
comparisons and never asked the code who the incumbent was. And the
revert for the narrow margin removed a branch that the scenario never
reached. All three were rewritten so that they reach the code they are
meant to be guarding.
