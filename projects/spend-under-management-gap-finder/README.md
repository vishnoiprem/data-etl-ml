# Spend under-management gap finder

**Work out how much of the business's spending is happening without being
managed, and what bringing it under management would be worth.**

Most businesses know what they spend. Far fewer know what they are paying
*too much*, because the difference between the price they pay and the price
they could pay is only visible when somebody looks for it — and when
somebody does look, the answer is usually not a number. It is a list of
things that went wrong: no contract, no quote, no benchmark, too many
suppliers.

This tool takes a category of spending, works out the gap, and then does
the part that usually gets skipped: it says whether the gap can actually be
closed, what closing it would cost, and what it would be worth over the
next twelve periods.

The rules are in the code and the tests pin them. A gap the business cannot
close is reported as a gap it cannot close, not as a saving.

## What it tells you

For each category of spend, four questions:

1. **How much of it is not managed** — the off-contract share.
2. **What it is paying above the benchmark** — the gap.
3. **Whether that gap can be closed** — and if it cannot, why not.
4. **What it would cost to bring it under management**, against what it
   would save over the horizon.

## The book

```
  THE CATEGORIES
==========================================================================

  8 categories
  3,254,000.00 a period of spending on all of them
  2,517,000.00 of it off contract (77%)
  233,559.98 a period could be saved by managing it
  2,691,719.82 over 12 periods after what managing it costs
  2,691,719.82 would be saved by:
    marketing -> not categorised
    temporary labour -> no quote
    print -> no contract
    cleaning -> too many suppliers
    it hardware -> above benchmark
```

And every category in it:

```
  EVERY CATEGORY
==========================================================================

    marketing
      FIX - bringing it under management would save 1,620,000.00 over 12 periods
      spends 1,400,000.00 a period, 1,400,000.00 of it off contract
    temporary labour
      FIX - bringing it under management would save 710,428.57 over 12 periods
      spends 520,000.00 a period, 468,000.00 of it off contract
    print
      FIX - bringing it under management would save 236,800.00 over 12 periods
      spends 240,000.00 a period, 204,000.00 of it off contract
    cleaning
      FIX - bringing it under management would save 76,615.38 over 12 periods
      spends 96,000.00 a period, 96,000.00 of it off contract
    it hardware
      FIX - bringing it under management would save 47,875.86 over 12 periods
      spends 310,000.00 a period, 93,000.00 of it off contract
    electricity
      IGNORE - nothing is worth doing: there is no other supplier, so there is nowhere for the price to go
      spends 88,000.00 a period, 88,000.00 of it off contract
    software licences
      IGNORE - nothing is worth doing: the spend is already under an agreement, so the price has been negotiated
      spends 180,000.00 a period, 0.00 of it off contract
    freight
      IGNORE - nothing is worth doing: the different service is not the same thing, so the difference is not a saving
      spends 420,000.00 a period, 168,000.00 of it off contract

==========================================================================
```

## One category in full

```
print
  VERDICT      FIX
  WHY          bringing it under management would save 236,800.00 over 12 periods

  THE SPEND
    240,000.00 a period
    204,000.00 of it off contract (85%)
    36,000.00 under an agreement

  THE GAP
    the gap                     no contract
    paying                      120.00 a unit, against a benchmark of 96.00
    the difference               40,800.00 a period
    it would save                20,400.00 a period at a 50% capture rate
    over 12 periods          244,800.00

  WHAT IT WOULD COST
    bringing it under management 8,000.00
    and it would save            236,800.00 over 12 periods

  WHAT TO DO
    bringing it under management would save 236,800.00 over 12 periods
    so bring print under management, and it is worth 236,800.00 over 12 periods
```

## A category whose gap cannot be closed

This one is on the list as "above benchmark", but the benchmark is for a
different service, so the difference between the two prices is not money
the business can bank. The tool says so rather than showing a number and
then taking it away:

```
freight
  VERDICT      IGNORE
  WHY          nothing is worth doing: the different service is not the same thing, so the difference is not a saving

  THE SPEND
    420,000.00 a period
    168,000.00 of it off contract (40%)
    252,000.00 under an agreement

  THE GAP
    it was put on the list as     above benchmark
    but there is no gap to close   the different service is not the same thing, so the difference is not a saving

  WHAT IT WOULD COST
    nothing, because there is nothing to do about it

  WHAT TO DO
    nothing is worth doing: the different service is not the same thing, so the difference is not a saving
    so there is nothing to do about freight: the different service is not the same thing, so the difference is not a saving
```

## A category that is a lump sum

Marketing is the biggest line in the book and it has no unit price, so
there is no price to compare against a benchmark. The business says what
share of it it believes is addressable, and the tool works from that share
rather than inventing a price per unit:

```
marketing
  VERDICT      FIX
  WHY          bringing it under management would save 1,620,000.00 over 12 periods

  THE SPEND
    1,400,000.00 a period
    1,400,000.00 of it off contract (100%)
    0.00 under an agreement

  THE GAP
    the gap                     not categorised
    a lump sum                  no unit price, so the business says
                              20% of it is addressable
    of which is addressable       280,000.00 a period
    it would save                140,000.00 a period at a 50% capture rate
    over 12 periods          1,680,000.00

  WHAT IT WOULD COST
    bringing it under management 60,000.00
    and it would save            1,620,000.00 over 12 periods

  WHAT TO DO
    bringing it under management would save 1,620,000.00 over 12 periods
    so bring marketing under management, and it is worth 1,620,000.00 over 12 periods
```

## The rules it applies

These are the rules in the code. Each one is in `engine.py`, and each one
has a test that fails when the rule is broken.

1. **Spend that is already under an agreement is not a gap.** The price has
   already been negotiated. Calling the difference between that price and a
   benchmark a gap would report a saving on money the business has already
   negotiated down.

2. **A benchmark of a different thing is not a saving.** A benchmark of the
   same product, or the same category of product, is an alternative. A
   benchmark of something else is a comparison, and the difference between
   two different things is not money the business can bank.

3. **A gap with nowhere to go is not addressable.** If there is no other
   supplier, there is nowhere for the price to go.

4. **A price below the benchmark is not a gap.** The business is already
   paying less than the benchmark, so there is nothing to close.

5. **A lump sum has no unit price.** Money that goes out in one piece —
   marketing, rent, a retainer — is not a number of somethings bought, so
   it cannot have a price gap. The business says what share of it it
   believes is addressable, and the tool works from that. A made-up price
   produces a made-up gap, and a made-up gap on the biggest line in the
   book is the most expensive kind of wrong.

6. **A lump sum with no stated share is not addressable.** There is
   nothing to work from.

7. **The gap counts only the spend that happened off contract.** Spend that
   is already under an agreement has been priced deliberately.

8. **The business will not get the whole difference.** A benchmark is a
   reference point, not a promise. The `capture_rate` in the policy says
   what share the business believes it can actually take, and the tool
   applies it rather than booking the whole of the gap.

9. **A gap that cannot be closed carries no price and no saving.** Showing
   the difference and then saying "but it would save nothing" underneath
   puts a number in the reader's head and then takes it away, and the
   number is the part that sticks.

10. **A category nobody is going to touch is not costing anything.** The
    remediation for a category the business is not going to remediate is
    not a cost the business is contemplating, so it is not netted off the
    saving. Netting it anyway reports a negative saving and makes the
    whole book look worse than it is.

11. **The remediation is a one-off and the saving is a run rate.** They are
    compared over the horizon and never against each other.

12. **The business's own label is a claim, not a finding.** When the tool
    judges a gap unclosable, the label the business gave is shown as a
    claim — "it was put on the list as ..." — and the tool's finding is
    reported separately. Printing the claim as a confirmed finding is the
    same fault as showing a number and then taking it away.

13. **The headline above a list quotes that list.** The figure that
    introduces the categories worth fixing is the sum of those categories,
    not the net over the whole book.

## Using it

Tell it the business's policy — the facts about the business that cannot
be derived from a spend report:

```python
from sug import Benchmark, Category, Gap, Policy, plan, render_report

POLICY = Policy(
    material_amount=5_000.0,   # below this, a difference is not a difference
    horizon_months=12,          # how far ahead the business plans
    capture_rate=0.50,          # the share of the gap it believes it can take
    max_suppliers=3,            # above this, a category is spread too thin
)

PRINT = Category(
    name="print",
    annual_spend=240_000.0,
    actual_price=120.0,
    benchmark=Benchmark(price=96.00, quality="same_product", alternatives=4),
    gap=Gap.NO_CONTRACT,
    supplier_count=4,
    off_contract_share=0.85,
    remediation_cost=8_000.0,
)

BOOK = plan((PRINT,), POLICY)
print(render_report(BOOK))
```

A category that is a lump sum says so, and gives the share it believes is
addressable instead of a unit price:

```python
MARKETING = Category(
    name="marketing",
    annual_spend=1_400_000.0,
    actual_price=0.0,
    benchmark=Benchmark(
        quality="same_category",
        alternatives=2,
        addressable_share=0.20,
    ),
    gap=Gap.NOT_CATEGORISED,
    supplier_count=14,
    off_contract_share=1.00,
    remediation_cost=60_000.0,
    lump_sum=True,
)
```

## The layout

```
src/sug/
├── __init__.py   # the exported names, which are the whole interface
├── model.py      # the inputs and the policy -- facts about the business
├── engine.py     # the judgement
└── report.py     # what the reader sees
```

`model.py` holds only facts about the business and about its spending.
`engine.py` holds the judgement. `report.py` holds the reading. The
split matters because it is what makes the rules testable: the engine
never formats anything, so every rule can be checked against a number.

## The checks

```
python3 -m pytest                 # the tests
python3 scripts/run_demo.py       # the worked example
python3 check_sug_regressions.py  # break the code on purpose, check the tests notice
python3 check_sug_readme.py       # check this README quotes the demo's own output
```

The regression checker puts each defect that was found while building this
back into the source and checks the suite goes red. A defect the suite
still passes is not guarded by anything, and the guard has to be written
before the project is finished. All sixteen of them are guarded.
