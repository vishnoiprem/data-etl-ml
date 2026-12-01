# Returns and chargeback root-cause analyser

**Work out why things come back, and which reason is worth fixing
first.**

A business sells something. Some of it comes back. Some of it is
disputed on the card. Both look like "lost money" in a report, and both
get the same shrug — *returns are returns*.

They are not the same, and the difference is worth more than the refund.

- **A return is a customer changing their mind.** The goods come back
  and they go back on the shelf. The refund is not the cost — the cost
  is the handling, the postage, the inspection, the shelf space, and
  the margin on the second sale, which is usually worse than the first
  because the goods have been opened.
- **A chargeback is a customer saying they did not get it, or did not
  authorise it.** The money is taken back by the card scheme, the
  goods are *not* returned, and the business is left with the cost of
  the goods and no revenue at all. A chargeback is strictly worse than a
  return, and it is often invisible because it never appears in the
  returns count.
- **The reason decides who pays.** A return because the item was the
  wrong size is the business's problem. A return because the customer
  changed their mind is not. A chargeback because the goods never
  arrived is the courier's problem. Charging all of them to the same
  line hides the one that can actually be fixed.
- **Some of them cannot be recovered at all.** A return on a
  perishable, a chargeback past the scheme's deadline, a return on a
  hygiene item — the money is gone and it is gone.
- **And fixing them is not free.** Better packaging costs money. A
  better product description costs money. The tool has to say what the
  fix costs against what it saves.

So the tool answers, for one category of return or dispute: **what is
each one really costing, what reason is behind it, and which reason is
worth attacking first.**

## What it does

For each category it works out, for each reason:

- the **gross cost** — the money out of the door: the refund or the
  disputed amount, plus the handling, the postage, the inspection, the
  write-off of goods that cannot be sold again;
- the **net cost** — what it really costs the business, which for a
  return includes the **second sale** (goods that go back on the shelf
  sell again, and the margin on that sale is not the margin on the
  first), and for a chargeback includes **the whole cost of the goods,
  because nothing comes back**;
- the **recoverable part** — what the business gets back: a restocking
  fee, a carrier-claimed loss, a refund of the postage, or nothing;
- and then it **ranks the reasons by what fixing them is worth**.

Then it says one of three things:

| verdict | what it means |
|---|---|
| `fix` | this reason is costing enough to be worth putting right |
| `accept` | it is costing money, but not enough to be worth the fix |
| `ignore` | it costs nothing the business can do anything about |

The `ignore` verdict is the one most tools do not have. A business that
fights every return loses money on the returns it cannot win and
alienates the customers it cannot lose. Knowing which is which is
worth as much as knowing which is biggest.

## Running it

```bash
make demo      # the worked example
make test      # the test suite
make check     # the regression checker and the README checker
```

Or directly:

```bash
python3 scripts/run_demo.py
python3 -m pytest
```

## The worked example

Six categories of returns and disputes, and what each one really costs.

```
==========================================================================
  THE CATEGORIES
==========================================================================

  6 categories
  70,603.50 a period of losses on all of them
  847,242.00 compared over 12 periods
  218,031.64 would be saved by:
    furniture -> wrong item
    electronics -> fraud
    clothing -> wrong item
    subscription boxes -> arrived late
    cosmetics trade -> duplicate

==========================================================================
  EVERY CATEGORY
==========================================================================

    furniture
      FIX - wrong item is worth putting right, and it would save 156,564.00 over 12 periods
      costs 29,916.00 a period
    electronics
      FIX - fraud is worth putting right, and it would save 25,995.00 over 12 periods
      costs 20,487.50 a period
    grocery
      ACCEPT - nothing is worth putting right: the customer changed their mind, so there is no fix to make and the 10,920.00 a period is the cost of doing business
      costs 10,920.00 a period
    clothing
      FIX - wrong item is worth putting right, and it would save 23,417.60 over 12 periods
      costs 5,706.00 a period
    subscription boxes
      FIX - arrived late is worth putting right, and it would save 2,586.24 over 12 periods
      costs 1,806.00 a period
    cosmetics trade
      FIX - duplicate is worth putting right, and it would save 9,468.80 over 12 periods
      costs 1,768.00 a period

==========================================================================
  WHAT THE VERDICTS MEAN
==========================================================================

  fix             one reason is worth putting right
  accept          it costs money, but not enough to be worth the fix
  ignore          it costs money the business cannot do anything about
```

Each category then gets the full treatment.

### A category where the fix does not pay back

Furniture: the wrong item is worth 156,564 over the year, and the tool
says so. It also prices the *other* fix the business asked about --
rewriting the descriptions -- and turns it down, because 120,000 to
avoid 82,387.80 of loss is not a trade.

```
==========================================================================
furniture
  VERDICT      FIX
  WHY          wrong item is worth putting right, and it would save 156,564.00 over 12 periods

  THE CATEGORY
    returns, 3 reason(s)
    costs 29,916.00 a period
    358,992.00 over 12 periods
    the goods come back but cannot be sold again, so the cost of them is lost

  THE REASONS
      wrong item (28)
        the money back            11,760.00
        the goods, not recovered   5,040.00
        handling                  616.00
        postage                   980.00
        in total                 18,396.00
        whose fault                the business's
      not as described (11)
        the money back            4,620.00
        the goods, not recovered   1,980.00
        handling                  242.00
        postage                   385.00
        in total                 7,227.00
        whose fault                the business's
      damaged in transit (9)
        the money back            3,780.00
        the goods, not recovered   1,620.00
        handling                  198.00
        postage                   315.00
        claimed back              1,620.00
        in total                 4,293.00
        whose fault                the carrier's

  THE FIX
    wrong item
    it costs                   9,000.00
    it saves                   156,564.00 over 12 periods
    putting it right costs 9,000.00 and saves 156,564.00 over 12 periods

  THE FIXES THAT DO NOT PAY BACK
    not as described
      it would cost            120,000.00
      it would avoid            82,387.80 of loss over 12 periods,
      but it costs 120,000.00 to do it
      it would cost more than it saves, so it is not worth doing

  WHAT TO DO
    wrong item is worth putting right, and it would save 156,564.00 over 12 periods
    damaged in transit should be claimed from the carrier
```

### A category where the goods never come back

Electronics: every chargeback costs the business the goods and the
margin, and half of what was won back on appeal came off the cost.
The carrier's loss is not offered as a fix -- it is a claim, and the
report says so.

```
==========================================================================
electronics
  VERDICT      FIX
  WHY          fraud is worth putting right, and it would save 25,995.00 over 12 periods

  THE CATEGORY
    chargebacks, 2 reason(s)
    costs 20,487.50 a period
    245,850.00 over 12 periods
    the goods do not come back, so the cost of them is lost

  THE REASONS
      fraud (34)
        the money back            10,540.00
        the goods, not recovered   4,760.00
        the margin never earned   2,108.00
        won on appeal             4,743.00
        in total                 12,665.00
        whose fault                the card scheme's
      not received (21)
        the money back            6,510.00
        the goods, not recovered   2,940.00
        the margin never earned   1,302.00
        won on appeal             2,929.50
        in total                 7,822.50
        whose fault                the carrier's

  THE FIX
    fraud
    it costs                   12,000.00
    it saves                   25,995.00 over 12 periods
    the dispute was raised against the business with the card scheme, so it can only be fought, and a fraud check would pay for itself: it costs 12,000.00 and saves 25,995.00 over 12 periods

  WHAT TO DO
    fraud is worth putting right, and it would save 25,995.00 over 12 periods
    not received should be claimed from the carrier
```

### A category where the goods go back on the shelf

Clothing: the returns come back and most of them can be sold again, so
the goods are stock and the second sale is money earned, not money
lost. The tool shows both.

```
==========================================================================
clothing
  VERDICT      FIX
  WHY          wrong item is worth putting right, and it would save 23,417.60 over 12 periods

  THE CATEGORY
    returns, 3 reason(s)
    costs 5,706.00 a period
    68,472.00 over 12 periods
    the goods come back, so they are stock again

  THE REASONS
      wrong item (140)
        the money back            5,880.00
        the goods, back as stock   2,240.00
        handling                  350.00
        postage                   630.00
        the second sale           1,764.00
        in total                 2,856.00
        whose fault                the business's
      changed mind (95)
        the money back            3,990.00
        the goods, back as stock   1,520.00
        handling                  237.50
        postage                   427.50
        the second sale           1,197.00
        in total                 1,938.00
        whose fault                the customer's
      not as described (38)
        the money back            1,596.00
        the goods, back as stock   608.00
        handling                  95.00
        postage                   171.00
        the second sale           342.00
        in total                 912.00
        whose fault                the business's

  THE FIX
    wrong item
    it costs                   4,000.00
    it saves                   23,417.60 over 12 periods
    putting it right costs 4,000.00 and saves 23,417.60 over 12 periods

  THE OTHER FIXES THAT PAY BACK
    not as described
      it would cost            2,000.00
      it would save            7,849.60 over 12 periods

  WHAT TO DO
    wrong item is worth putting right, and it would save 23,417.60 over 12 periods
    changed mind is not a failure and should not be counted as one
```

### A category where there is nothing to fix

Grocery: every return is a change of mind. There is no fix to make, and
the report says that rather than sending somebody looking for one.

```
==========================================================================
grocery
  VERDICT      ACCEPT
  WHY          nothing is worth putting right: the customer changed their mind, so there is no fix to make and the 10,920.00 a period is the cost of doing business

  THE CATEGORY
    returns, 1 reason(s)
    costs 10,920.00 a period
    131,040.00 over 12 periods
    the goods come back but cannot be sold again, so the cost of them is lost

  THE REASONS
      changed mind (210)
        the money back            5,880.00
        the goods, not recovered   3,990.00
        handling                  378.00
        postage                   672.00
        in total                 10,920.00
        whose fault                the customer's

  WHAT TO DO
    nothing is worth putting right: the customer changed their mind, so there is no fix to make and the 10,920.00 a period is the cost of doing business
    changed mind is not a failure and should not be counted as one
```

## The rules it applies

These are the rules that make the tool worth more than a spreadsheet.
Each one was a mistake that had to be found, measured and fixed.

**A return's margin was already in the refund.** A return *had* a sale:
the margin was earned and then given back with the refund. Counting it
again as a separate loss would charge the business twice for the same
money. A chargeback never had a sale at all -- the scheme took the
money and the goods never came home -- so its margin was never earned
and has to be lost.

**A chargeback loses the goods; a return does not.** A return brings
the goods back. If they can be sold again, the cost of them becomes
stock and is not a cost; if they cannot -- a hygiene item, a
perishable -- the cost of them is lost just the same. Saying "the goods
come back, so they are stock again" about a category whose goods
cannot be sold again is a lie the arithmetic does not support.

**The second sale is a margin, and only a share of it.** Goods that go
back on the shelf sell again, and the business earns its margin on that
sale too -- but a share of it, because the goods have been opened and
usually sell at less. It is a margin and not a price, because what the
business earns on a sale is the margin.

**A recovery that has not been said is not counted.** A carrier claim or
a restocking fee the business has *named* comes straight off the cost.
One it has not named is a hope, and a hope is not a number. The tool
does not guess the refund back and call it a recovery.

**A recovery cannot be bigger than the loss it recovers.** A carrier
that pays more than the goods cost is a good outcome, but it is not a
*negative cost*. Letting the cost go negative would make the category
total smaller than its biggest single reason, and would let a claimable
loss drag a fixable one out of the ranking. The excess is kept, and
reported as a gain.

**A return is not appealed, because the refund has already been given.**
The appeal win rate is a chargeback rule. Applying it to a return
would count money the business has already handed back.

**Only the business's own failures can be fixed.** A carrier's failure
is claimed from the carrier, not put right by the business -- and
pricing a "fix" for it would rank a claimable loss above a loss the
business can actually stop. A fraud dispute is the exception, and only
when the business fights chargebacks: a fraud check is something the
business installs. The rule is written once and carried on the cost, so
the engine and the selector cannot disagree about it.

**A fix is a one-off and the saving is a run rate.** They are never
compared against each other. Everything is compared over the horizon the
business states -- a year, three years -- and the horizon is the
business's, not the tool's.

**A saving that comes out ahead by nothing is not a saving.** A fix
that saves 380 against a cost of 100 pays for itself on paper and is
still not worth doing, because the business has said it has to matter
by 500. It is shown and turned down with the reason, not dropped in
silence.

**A period figure is never labelled as a horizon figure.** A category
that costs 29,916 a period costs 358,992 over twelve periods, and the
report says which is which. The saving is on the horizon basis and is
compared against the horizon cost.

**Every fix the business asked about is answered.** A category can have
more than one fix that pays back. The tool names the best one, shows
the others, and shows the ones it turned down with the number and the
reason -- because the business asked what it would cost, and the answer
is not silence.

**A negative saving is not printed as a saving.** "It would save
-37,612.20" reads as "it saves nothing" when in fact it costs more
than it saves. It is shown as the loss the fix would avoid and the cost
of avoiding it.

## Using it

```python
from rrc import Case, Category, Policy, Reason, Reason_, plan, render_report

POLICY = Policy(
    material_amount=500.0,   # the difference by which it is worth acting
    horizon_months=12,       # how far ahead the business is thinking
    fights_chargebacks=True, # whether it is willing to pay to fight them
)

CLOTHING = Category(
    name="clothing",
    case=Case.RETURN,
    margin_per_sale=18.0,    # what one sale makes the business
    reasons=(
        Reason_(
            reason=Reason.WRONG_ITEM,
            count=140,
            refund_amount=42.0,
            goods_cost=16.0,
            handling_cost=2.50,
            postage_cost=4.50,
            second_sale_share=0.70,
            recoverable=0.0,
            fix_cost=4_000.0,
            fix_effectiveness=0.80,
        ),
    ),
)

print(render_report(plan((CLOTHING,), POLICY)))
```

The exported names are the whole interface: `Case`, `Category`,
`CategoryVerdict`, `Plan`, `Policy`, `Reason`, `ReasonCost`, `Reason_`,
`Responsibility`, `Verdict`, `analyse`, `plan`, `render_category`,
`render_cost`, `render_plan`, `render_report`, `responsibility_for`.

## The layout

```
src/rrc/
├── model.py     # the inputs and the policy: what the business has to tell the tool
├── engine.py    # the judgement: what each reason really costs
└── report.py    # what the reader sees

tests/
├── test_rrc_engine.py    # the arithmetic, and the rules about what may be compared
└── test_rrc_report.py    # the sentences

check_rrc_regressions.py  # break the code on purpose, check the tests notice
check_rrc_readme.py       # check the README quotes the demo's own output
```

## The checks

**`make check`** runs both of these.

`check_rrc_regressions.py` puts every defect that was found while
building the tool back into the source, one at a time, and checks that
the test suite fails each time. There are 33 of them. A defect the
suite still passes is not guarded by anything, and the guard has to be
written before the project is finished -- so the checker is part of the
build, not an afterthought.

`check_rrc_readme.py` runs the demo and checks that every block of
output quoted in this README is something the demo actually prints,
character for character. A README that shows made-up output is worse
than one that shows nothing: it tells the reader the tool produces
numbers it does not produce.
