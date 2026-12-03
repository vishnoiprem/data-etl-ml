# Restaurant Food Cost Variance

A tool that reads a restaurant's ingredient list, its goods-in sheet, its
waste sheet, its recipes and its sales, works out where the food cost
went, and says what to do about each thing it finds.

A restaurant knows what a dish should cost to make. The recipe says how
much of each ingredient goes into one portion, and the ingredient list
says what the business pays for one unit of each. Multiply the two and
you have the **theoretical** food cost: what it would cost if the
kitchen made it exactly as written and paid what the business thinks it
pays.

A restaurant also knows what it actually spent. The purchases say what
came in the door and what was paid for it. The waste sheet says what
was thrown away. Add the two up and you have the **actual** food cost.

The gap between the two is money that leaked, and it leaks in places you
can name. An ingredient's price went up and the menu was never
re-costed. The kitchen over-ports the recipe. Waste runs above the
allowance. A delivery was received but never counted in, so the cost
looks lower than it is. The same thing is bought from two suppliers at
two prices. A dish is sold for less than it costs to make.

## What it does

It takes a book of ingredients, purchases, waste, recipes and sales,
and for each ingredient and each dish it works out:

- what the business expected to pay and what it actually paid
- what a portion of the dish should cost and what it really cost
- which of the named causes the gap belongs to
- what the business should do about it
- how much money is at stake

It then writes a report a kitchen manager can act on, and a block per
dish and per ingredient for whoever has to deal with that one.

## The checks

**The price.** Every ingredient carries a standard cost: what the
business expects to pay for one unit. Where the invoice says more than
that, the gap is money that has leaked out of the dish and nobody has
re-costed it.

**The waste.** The business sets an allowance for what it expects to
throw away. The allowance is a percentage of the **theoretical** cost,
never of the actual cost. This matters: if it were a percentage of the
actual cost then a bad month would set its own allowance, the more the
kitchen threw away the more it was allowed to throw away, and the waste
would never show up as a variance at all.

**The portion.** The tool works out what the kitchen consumed — what
came in, less what was thrown away — and compares it with what the
recipes called for. Where the kitchen used more, the extra is costed at
the standard prices, so that what is reported is the kitchen's
over-portioning and nothing else.

**The uncounted delivery.** A delivery that was received but never
counted in is money the business has spent and the kitchen has not
booked. It is its own exception, and it is deliberately kept apart from
the price variance: an uncounted delivery that was also overpriced
would otherwise put the same money on the book twice.

**The two suppliers.** Where the same ingredient is bought from two
suppliers, the comparison is against the **standard cost**, not against
the other supplier's price. If it were measured against the cheaper
supplier then the cheaper supplier would set the standard and the more
expensive one would look acceptable — which is exactly the one that
needs fixing.

**The losing dish.** A dish is losing money when it is sold for less
than it costs to make **once the waste allowance is added on**. A
threshold that left the allowance out would compare one dish with
another on different terms, and the ranking would be wrong.

**The dormant dish.** A dish nobody bought is flagged, because a dish
that has been on the menu for a period and sold nothing is either
mispriced or not wanted. It carries no money figure, because there is
none: nothing was sold and nothing was made.

**The short sheet.** The business knows roughly how many deliveries it
takes to run a period. When the purchases sheet shows fewer, some
deliveries never made it onto the sheet at all, and until they are
found the food cost on the period cannot be right.

## What the tool decides

**What the theoretical cost is driven by.** This is the rule that
matters most, and it is worth being explicit about. The theoretical
cost of a dish is the recipe cost multiplied by the portions **sold**. It
is not multiplied by what was bought. A kitchen that buys twice what it
sells has not had a good month — it has had a month where it threw half
of it away — and a tool that multiplies the recipe by the purchases will
report that perfect month as perfect, because the purchases and the
usage cancel out.

**Which cause a gap belongs to.** The four causes are kept apart
because they belong to four different people with four different things
to do about them, and because adding them up carelessly would put the
same money on the book twice:

- the price is the ingredient's business, and it is reported on the
  ingredient
- the portion is the kitchen's business, and it is reported on the dish
- the waste is the kitchen's business, and it is reported on the
  ingredient
- an uncounted delivery is the goods-in office's business, and it is
  reported on the ingredient

**Which dishes are losing money, and which are merely over the target.**
A dish sold for less than it costs is losing money, and the whole of
the shortfall is on it. A dish that costs more to make than the business
is aiming for, but is still sold for more than it costs, is a different
problem — it is not making the margin it planned to make, but it is not
losing money either. The two are reported separately, and a dish that
is already losing money is not also counted over the target, because
that would put the same money on the book twice.

**Which dishes nobody bought.** A dish nobody bought has no money in
it either way. It is still worth flagging, and it is flagged without a
money figure, so that it can never be mistaken for the biggest
money-loser on the book.

**How much a finding is worth worrying about.** The band is cut on the
**money at stake**, which is the same figure the row prints. It is not
cut on a rate. A food cost percentage is a percentage of the menu price
by construction, so it lives between zero and one and can never tell a
reader which dish to open: a dish with a ninety per cent food cost on a
twelve pound plate leaks eleven pounds, and a dish with a thirty-one per
cent food cost on a ninety pound plate leaks two pounds and eighty.
Band on the rate and the two come out the same.

## The output

The report from `python3 scripts/run_demo.py`:

```
RESTAURANT FOOD COST VARIANCE

  the review is done as at 2026-03-01
  5 dishes on the menu
  10 ingredients bought in the period
  1 of the dishes are losing money
  1 of the dishes nobody bought
  2 of the dishes are clean
  the worst of them is critical
  262.62 is what the food cost of the 5 dishes came to over the theoretical
  139.28 is what the findings on the 5 dishes add up to
  389.97 is what the findings on the 10 ingredients add up to
  the findings on the dishes are: 1 food_cost_over_target, 1 losing_menu_item, 1 portion, 1 dormant_menu_item
  the findings on the ingredients are: 2 waste, 3 price, 1 supplier_split, 1 unreconciled

WHAT NEEDS ATTENTION
  MENU-CHICK  94.52  high  change the price  losing_menu_item, portion
  MENU-BEEF  44.76  medium  work the food cost down  food_cost_over_target
  MENU-SOUP  no money in it  none  take it off the menu  dormant_menu_item
  ING-TOMATO  160.27  critical  re-cost the dishes  price
  ING-RICE  93.60  high  count the delivery in  unreconciled
  ING-CHICK  85.00  medium  review the waste  waste
  ING-OIL  49.20  medium  consolidate the supplier  price, supplier_split
  ING-CREAM  1.25  low  re-cost the dishes  price
  ING-FLOUR  0.65  low  review the waste  waste

WHAT TO DO
  MENU-CHICK
    Change the price.
      Buttered chicken is sold for 3.10 and one portion should cost 3.08 to make at the recipe and the standard costs, which is 3.17 once the waste allowance of 3.0 per cent is added on. The business loses 0.07 on every portion, or 18.02 over the 260 portions sold.
      WHAT TO DO        Put the price of Buttered chicken up to at least 3.17, or take it off the menu.
      The kitchen used more of the ingredients for Buttered chicken than the recipe says. Over 260 portions that is 76.50 of food that should not have been used, costed at the standard prices.
      WHAT TO DO        Weigh the ingredients for Buttered chicken for a week and correct the recipe.
  MENU-BEEF
    Work the food cost down.
      The food in Sirloin steak costs 33.2 per cent of what it is sold for, and the business is aiming for 30.0 per cent. Over 120 portions that is 44.76 of margin the business is not making that it planned to make.
      WHAT TO DO        Work out what Sirloin steak should cost to make and get it down towards 30.0 per cent.
  MENU-SOUP
    Take it off the menu.
      Cream of chicken soup was on the menu for the period and nobody ordered it. There is no money in it either way, because nothing was sold and nothing was made.
      WHAT TO DO        Take Cream of chicken soup off the menu, or work out why nobody orders it.
  ING-TOMATO
    Re-cost the dishes.
      The business paid 552.42 for 34.10 case of Tinned tomatoes and expected to pay 392.15. The most expensive delivery came from Crown Imports at 16.20 per case against a standard cost of 11.50. The dishes that use it have not been re-costed since the price moved.
      WHAT TO DO        Re-cost the dishes that use Tinned tomatoes, and put Crown Imports on the price list next time the standard cost is set.
  ING-RICE
    Count the delivery in.
      1 delivery of Basmati rice from Mill Lane Foods arrived in the period and was never counted in. The business has paid 93.60 for it and the kitchen has not booked it, so the food cost on this period is lower than it really is by that much.
      WHAT TO DO        Count the outstanding Basmati rice deliveries in and close the gap with Mill Lane Foods.
  ING-CHICK
    Review the waste.
      13.00 kg of Chicken breast was thrown away, which is 110.50 at the standard cost. The allowance for Chicken breast in this period is 25.50, so 85.00 of food was thrown away that should not have been. Most of it was spoilage at 76.50.
      WHAT TO DO        Look at the spoilage on the waste sheet for Chicken breast and stop it happening.
  ING-OIL
    Consolidate the supplier.
      The business paid 125.22 for 12.90 litre of Olive oil and expected to pay 100.62. The most expensive delivery came from Sunrise Oils at 11.90 per litre against a standard cost of 7.80. The dishes that use it have not been re-costed since the price moved.
      WHAT TO DO        Re-cost the dishes that use Olive oil, and put Sunrise Oils on the price list next time the standard cost is set.
      Olive oil is bought from 2 suppliers: Crown Imports, Sunrise Oils. The deliveries from Sunrise Oils cost 71.40 and the deliveries from Crown Imports cost 53.82. Sunrise Oils is 24.60 over the standard cost of 7.80 per litre.
      WHAT TO DO        Buy all the Olive oil from Crown Imports and renegotiate or drop Sunrise Oils.
  ING-CREAM
    Re-cost the dishes.
      The business paid 54.29 for 15.60 litre of Double cream and expected to pay 53.04. The most expensive delivery came from Brookside Poultry at 3.48 per litre against a standard cost of 3.40. The dishes that use it have not been re-costed since the price moved.
      WHAT TO DO        Re-cost the dishes that use Double cream, and put Brookside Poultry on the price list next time the standard cost is set.
  ING-FLOUR
    Review the waste.
      2.00 kg of Plain flour was thrown away, which is 2.40 at the standard cost. The allowance for Plain flour in this period is 1.75, so 0.65 of food was thrown away that should not have been. Most of it was over-prep at 2.40.
      WHAT TO DO        Look at the over-prep on the waste sheet for Plain flour and stop it happening.

WHAT THE FINDINGS MEAN
  price                        the business paid more than it expects to pay
  waste                        more food was thrown away than the allowance allows
  portion                      the kitchen used more than the recipe says
  unreconciled                 a delivery arrived and was never counted in
  supplier_split               the same ingredient is bought from two suppliers
  losing_menu_item             the dish is sold for less than it costs to make
  dormant_menu_item            the dish is on the menu and nobody buys it
  food_cost_over_target        the dish costs more to make than the business is aiming for

WHAT THE SEVERITIES MEAN
  critical     a lot of money is going on this
  high         a meaningful amount is going on this
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

And a block for each dish and each ingredient underneath, under the
headings `THE DISHES` and `THE INGREDIENTS`, so whoever has to deal
with one does not have to find it in the list.

```
  MENU-CHICK
    dish             Buttered chicken
    menu price       3.10
    portions sold    260
    theoretical      800.02
    actual           877.77
    variance         77.75
    with allowance   3.17
    food cost        99.3 per cent
    margin a portion -0.07
    verdict          change the price
    finding          losing_menu_item
      Buttered chicken is sold for 3.10 and one portion should cost 3.08 to make at the recipe and the standard costs, which is 3.17 once the waste allowance of 3.0 per cent is added on. The business loses 0.07 on every portion, or 18.02 over the 260 portions sold.
      WHAT TO DO        Put the price of Buttered chicken up to at least 3.17, or take it off the menu.
    finding          portion
      The kitchen used more of the ingredients for Buttered chicken than the recipe says. Over 260 portions that is 76.50 of food that should not have been used, costed at the standard prices.
      WHAT TO DO        Weigh the ingredients for Buttered chicken for a week and correct the recipe.
```

The five dishes on the menu are `MENU-BEEF` (Sirloin steak),
`MENU-CHICK` (Buttered chicken), `MENU-PASTA` (Tomato pasta),
`MENU-RICE` (Pilaf rice) and `MENU-SOUP` (Cream of chicken soup). The
ten ingredients are `ING-BEEF`, `ING-BUTTER`, `ING-CHICK`, `ING-CHEDDAR`,
`ING-CREAM`, `ING-FLOUR`, `ING-OIL`, `ING-RICE`, `ING-STOCK` and
`ING-TOMATO`.

## What the findings mean

The report's key, under the heading `WHAT THE FINDINGS MEAN`:

```
  price                        the business paid more than it expects to pay
  waste                        more food was thrown away than the allowance allows
  portion                      the kitchen used more than the recipe says
  unreconciled                 a delivery arrived and was never counted in
  supplier_split               the same ingredient is bought from two suppliers
  losing_menu_item             the dish is sold for less than it costs to make
  dormant_menu_item            the dish is on the menu and nobody buys it
  food_cost_over_target        the dish costs more to make than the business is aiming for
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is going on this
  high         a meaningful amount is going on this
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_fcd_regressions.py   # prove the tests guard the defects
python3 check_fcd_readme.py        # prove the README quotes the demo
```

`check_fcd_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The settings

The business's own assumptions live in `Policy` — the waste allowance,
the three values the severity bands are cut at, the target food cost,
the number of deliveries a period is expected to take, and the date the
review is done as at. They are facts about the business and not about
the law, and they are the numbers the report is written against. Every
one of them changes an answer: a setting that changed nothing would
lie to the reader.

## Using it

```python
from fcd import Book, assess, assess_ingredients, render_report

book = Book(ingredients=ingredients, purchases=purchases, policy=policy)
items = assess(book)
ingredient_assessments = assess_ingredients(book)
print(render_report(book, items, ingredient_assessments, book.policy))
```

## Layout

```
src/fcd/model.py     the ingredients, the purchases, the recipes and the policy
src/fcd/engine.py    the judgement: the variances, the findings, the verdict
src/fcd/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
