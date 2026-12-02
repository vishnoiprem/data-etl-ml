# Classification Exposure

Whether the tariff codes a business has been filing under still hold,
and what a wrong code costs before the authority finds it.

## What it does

A business classifies each product once, and files under that code
afterwards. The product changes. A ruling goes out. The schedule is
revised. Nobody goes back to the classification, because nobody is
told it has stopped being right.

When the authority does find it, the bill is for duty that was
underpaid, plus interest, plus the cost of the review. And a business
that has overpaid may not know it is owed money at all.

This tool takes a book of imported products and says:

- which classifications no longer hold, and **why**,
- what to do about each one,
- how much duty was **paid below what was owed**,
- how much of that is **at risk** if the authority challenges it,
- how much duty was **paid above what was owed**, which is money to
  claim back rather than money to defend,
- and whether a **binding ruling** is worth getting for each product.

It does not file anything and it does not talk to the authority. It
reads the classifications the business already has and tells it what
is wrong with them.

## The checks

The checks run in the order the authority would look at them.

| the check | what it catches |
|---|---|
| a ruling that contradicts the code | the authority has already decided the matter |
| the product has changed since it was classified | the code was chosen against goods that no longer exist |
| the description has drifted from the classification | the filing no longer supports the code |
| the product has several uses | the code covers one use and not the others |
| the classification is older than the business settles for | a ruling issued since may have moved it |
| the two codes are far apart and there is no ruling | the classification is a guess, and the guess is expensive |
| duty was paid above what was owed | the money is recoverable, but only if it is claimed |

**A ruling only counts if it is about the product.** A ruling on
tapered roller bearings says nothing about cotton t-shirts, and
applying it anyway is how a business ends up told every one of its
codes is wrong.

## What the tool decides

1. **Which classifications are exposed.** Each of the checks above
   produces a risk, and each risk says what is wrong and what to do
   about it.
2. **What the duty is.** The duty paid is the value at the rate on the
   code the business files under. The duty that should have been paid
   is the value at the rate on the code the product probably belongs
   in. Both are told to the tool, because a tariff rate is a fact
   about the schedule and not something derivable from a product.
3. **Which direction the mistake goes.** A classification that was
   **under-declared** leaves money owed. A classification that is
   **over-declared** leaves money the business can claim back. The two
   call for opposite work -- one is a correction, the other is a claim
   -- so they are never added together. Money paid above what was
   owed is a risk in its own right, because the authority does not
   hand it back: it comes back only if the business claims it.
4. **How much is actually at risk.** The shortfall, multiplied by the
   chance that a challenge finds it. The authority only charges the
   shortfall if it looks, so the figure is what it would cost if it
   did.
5. **Whether a ruling is worth getting.** When the money a ruling
   settles -- in either direction -- beats what a ruling costs, and
   the business does not already hold one on that product. A ruling
   it already holds settles the question by being *used*: the money
   goes on filing under the code it gives, not on buying a second
   answer to a question already answered.
6. **Which products to open first.** Ranked by severity, and severity
   follows the money, except that a classification that is merely *old*
   does not reach the top on its own: a prompt to look is not a wrong
   answer, and the biggest product in the book should not always be
   the first one to open.

## The output

<!--BOOK-->

```
CLASSIFICATION EXPOSURE

  10 products in the book
  9 of them with a classification worth questioning
  the worst of them is critical
  19,996.00 of duty was paid below what was owed
  11,997.60 of that is at risk if the authority finds the classifications wrong
  59,280.00 of duty was paid above what was owed
  8,997.60 is what the rulings worth getting would save

WHAT NEEDS ATTENTION
  cotton jersey knit  780,000.00  critical  contradicted_by_ruling, product_changed, stale_classification, overpaid_duty
  office chair frames  412,000.00  high  description_drift, stale_classification, no_binding_ruling
  cordless power tools  198,000.00  medium  multiple_use, no_binding_ruling
  stainless steel fasteners  1,240,000.00  medium  stale_classification
  aluminium extrusions  265,000.00  low  stale_classification
  cotton shirting  27,000.00  low  stale_classification
  industrial bearings  61,000.00  low  stale_classification
  polyester filling fibre  94,000.00  low  stale_classification
  residential air conditioners  9,500.00  low  stale_classification

WHAT TO DO
  cotton jersey knit
    Stop filing under 6109.10.00. Ruling N326220 decides the matter: file under 6109.90.40, or get a binding ruling of your own if you cannot accept it.
    Reclassify the product. The old classification was made against a different product.
    Review the classification. It is old enough that a ruling issued since may have moved it.
    Claim back the 59,280.00 of duty paid above what was owed, by claiming the difference on the 6109.10.00 entries against 6109.90.40.
  office chair frames
    Bring the declaration description back into line with the classification, or reclassify against the description actually being filed.
    Review the classification. It is old enough that a ruling issued since may have moved it.
    Get a binding ruling on this product before the next entry.
  cordless power tools
    Get a ruling for each use, or agree a use with the buyer and file under the code that matches it.
    Get a binding ruling on this product before the next entry.
  stainless steel fasteners
    Review the classification. It is old enough that a ruling issued since may have moved it.
  aluminium extrusions
    Review the classification. It is old enough that a ruling issued since may have moved it.
  cotton shirting
    Review the classification. It is old enough that a ruling issued since may have moved it.
  industrial bearings
    Review the classification. It is old enough that a ruling issued since may have moved it.
  polyester filling fibre
    Review the classification. It is old enough that a ruling issued since may have moved it.
  residential air conditioners
    Review the classification. It is old enough that a ruling issued since may have moved it.

WHAT THE RISKS MEAN
  product_changed              the goods have changed since the code was chosen
  contradicted_by_ruling       a ruling says it belongs somewhere else
  stale_classification         the code is older than the business settles for
  multiple_use                 the code covers one use and not the others
  no_binding_ruling            no ruling of the business's own on the product
  overpaid_duty                duty was paid above what was owed and must be claimed
  description_drift            the filing no longer matches the code

WHAT THE SEVERITIES MEAN
  critical     a lot of duty is behind this classification
  high         a meaningful amount is behind this classification
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

<!--SHIP-->

```
THE PRODUCTS

  cotton jersey knit
    classification      6109.10.00
    described as        cotton t-shirts, knitted
    classified on       2019-03-02
    annual value        780,000.00
    duty paid           127,920.00
    duty at the right rate 68,640.00
    overpaid by         59,280.00
    risk                contradicted_by_ruling
      Ruling N326220 says this product belongs under 6109.90.40, not 6109.10.00. The business is filing against a decision the authority has already made.
      WHAT TO DO        Stop filing under 6109.10.00. Ruling N326220 decides the matter: file under 6109.90.40, or get a binding ruling of your own if you cannot accept it.
    risk                product_changed
      The product has changed since it was classified, so the code was chosen against goods that are no longer the goods being imported.
      WHAT TO DO        Reclassify the product. The old classification was made against a different product.
    risk                stale_classification
      The classification was made 2466 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.
    risk                overpaid_duty
      59,280.00 of duty was paid above what was owed on this product. The money is recoverable, but only if it is claimed.
      WHAT TO DO        Claim back the 59,280.00 of duty paid above what was owed, by claiming the difference on the 6109.10.00 entries against 6109.90.40.

  office chair frames
    classification      9403.60.80
    described as        wooden furniture parts
    classified on       2021-09-30
    annual value        412,000.00
    duty paid           0.00
    duty at the right rate 15,244.00
    underpaid by        15,244.00
    at risk             9,146.40
    a ruling is worth it 7,646.40 net of its cost
    risk                description_drift
      The description on the declaration ('wooden furniture parts') is not the description the classification was made against ('office chair frames'), so the filing no longer supports the code.
      WHAT TO DO        Bring the declaration description back into line with the classification, or reclassify against the description actually being filed.
    risk                stale_classification
      The classification was made 1523 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.
    risk                no_binding_ruling
      The business has no ruling of its own on this product, and the code it files under and the code it probably belongs in are 3.7% apart. The classification is a guess and the guess is expensive.
      WHAT TO DO        Get a binding ruling on this product before the next entry.

  cordless power tools
    classification      8467.29.50
    described as        cordless electric drills
    classified on       2023-01-19
    annual value        198,000.00
    duty paid           0.00
    duty at the right rate 4,752.00
    underpaid by        4,752.00
    at risk             2,851.20
    a ruling is worth it 1,351.20 net of its cost
    risk                multiple_use
      The product is used for more than one purpose (household, automotive repair), and the classification only covers the primary use. Which code applies depends on what the buyer is using it for.
      WHAT TO DO        Get a ruling for each use, or agree a use with the buyer and file under the code that matches it.
    risk                no_binding_ruling
      The business has no ruling of its own on this product, and the code it files under and the code it probably belongs in are 2.4% apart. The classification is a guess and the guess is expensive.
      WHAT TO DO        Get a binding ruling on this product before the next entry.

  stainless steel fasteners
    classification      7318.15.80
    described as        stainless steel screws and bolts
    classified on       2022-06-14
    annual value        1,240,000.00
    duty paid           0.00
    risk                stale_classification
      The classification was made 1266 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.

  aluminium extrusions
    classification      7604.21.00
    described as        aluminium alloy profiles
    classified on       2018-04-11
    annual value        265,000.00
    duty paid           13,515.00
    risk                stale_classification
      The classification was made 2791 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.

  cotton shirting
    classification      5208.32.00
    described as        cotton woven fabric, bleached
    classified on       2017-05-30
    annual value        27,000.00
    duty paid           2,187.00
    risk                stale_classification
      The classification was made 3107 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.

  industrial bearings
    classification      8483.30.00
    described as        tapered roller bearing assemblies
    classified on       2020-07-22
    annual value        61,000.00
    duty paid           0.00
    risk                stale_classification
      The classification was made 1958 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.

  polyester filling fibre
    classification      5402.43.00
    described as        polyester staple fibre
    classified on       2022-11-08
    annual value        94,000.00
    duty paid           4,136.00
    risk                stale_classification
      The classification was made 1119 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.

  residential air conditioners
    classification      8415.81.60
    described as        air conditioning machines
    classified on       2021-12-01
    annual value        9,500.00
    duty paid           0.00
    risk                stale_classification
      The classification was made 1461 days ago, which is past the 1095 days the business treats a classification as settled for.
      WHAT TO DO        Review the classification. It is old enough that a ruling issued since may have moved it.

  solar panel glass
    classification      7007.11.00
    described as        sheets of toughened glass
    classified on       2024-02-05
    annual value        38,000.00
    duty paid           1,178.00
    risk                none
```

## What the risks mean

```
product_changed              the goods have changed since the code was chosen
contradicted_by_ruling       a ruling says it belongs somewhere else
stale_classification         the code is older than the business settles for
multiple_use                 the code covers one use and not the others
no_binding_ruling            no ruling of the business's own on the product
description_drift            the filing no longer matches the code
overpaid_duty                duty was paid above what was owed and must be claimed
```

## What the severities mean

```
critical     a lot of duty is behind this classification
high         a meaningful amount is behind this classification
medium       worth working towards
low          worth knowing, not worth the work
none         nothing here is wrong
```

## What the numbers mean

- **annual value** -- what the product is worth in a year.
- **duty paid** -- the duty at the rate on the code the business files
  under.
- **duty at the right rate** -- the duty at the rate on the code the
  product probably belongs in.
- **underpaid by** -- the duty that was not paid. This is money owed.
- **at risk** -- the underpayment multiplied by the chance of a
  challenge. This is what it would cost if the authority looked.
- **overpaid by** -- the duty that was paid and not owed. This is money
  to claim back.
- **a ruling is worth it** -- the money a binding ruling would settle,
  less what the ruling costs.

## Running it

```bash
pip install -r requirements.txt
python3 -m pytest
python3 scripts/run_demo.py
```

The demo prints a book of ten imported products with eleven different
problems behind their classifications, and the report on them.

Two checkers guard the project:

```bash
python3 check_crx_regressions.py   # every defect found while building it is guarded
python3 check_crx_readme.py        # this README quotes the demo's own output
```

## Using it

```python
from datetime import date

from crx import Book, Classification, Policy, Product, Ruling, assess, render_report

policy = Policy(
    classification_horizon_days=1095,
    ruling_worth_minimum_spread=0.01,
    ruling_cost=1_500.0,
    challenge_success_rate=0.60,
    as_at=date(2025, 12, 1),
)
book = Book(
    products=(
        Product(
            name="cotton jersey knit",
            classification="6109.10.00",
            description="cotton t-shirts, knitted",
            classified_description="cotton t-shirts, knitted",
            classified_on=date(2019, 3, 2),
            changed_since_classification=True,
        ),
    ),
    classifications=(
        Classification(
            code="6109.10.00",
            rate=0.164,
            alternative_rate=0.088,
            alternative_code="6109.90.40",
        ),
    ),
    rulings=(
        Ruling(
            reference="N326220",
            classification="6109.90.40",
            description="cotton t-shirts, knitted",
            issued_on=date(2024, 6, 12),
            subject="cotton t-shirts, knitted",
        ),
    ),
    value_by_product={"cotton jersey knit": 780_000.0},
    policy=policy,
)
print(render_report(assess(book), policy))
```

A ruling's `subject` is what the ruling was given against. It is
matched against the product's `classified_description`, so a ruling
about other goods is never applied to this one.

The value imported per product is told to the tool rather than worked
out, because it is a fact about the books. Everything else -- the
risks, the severity, the money -- is worked out from the
classifications, the rulings and the policy.
