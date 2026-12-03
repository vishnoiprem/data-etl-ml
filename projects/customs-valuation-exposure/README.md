# customs-valuation-exposure

A customs valuation is a number, and the number decides what a company
owes. It starts as the **declared price**, becomes the **customs value**
once the authority adds what the rules say has to be added, and becomes
something else entirely when the authority will not accept the price at
all.

Most of the risk lives in the gap between those numbers. A business that
declares a price without checking whether the buyer and the seller are
related, whether the price has been supported, or whether there was a
sale to value at all, is not managing its customs valuation. It is
hoping.

This tool works out what a customs valuation will cost, what is still
exposed, and what has to be done about it.

```
pip install -e ".[dev]"
python3 -m pytest
python3 scripts/run_demo.py
```

## What it does

It takes a set of shipments and works out, for each one:

- the **customs value** — the declared price plus the adjustments the
  authority adds, such as royalties, packing and assists;
- the **authority's value** — what the goods are worth when the
  declared price cannot be used;
- the **duty** on each of those, kept apart, because they are different
  numbers and only one of them is the bill;
- what is **still owed** on top of the duty already paid;
- whether the **price can be used at all** — a related-party price that
  has not been supported is not a price, and a shipment with no sale to
  value has to be valued from scratch.

## The rules it works by

1. **Five different numbers, never merged.** The declared price, the
   adjustments, the customs value, the authority's value and the duty
   already paid are five things. A report that shows one of them
   without saying which is not a report a customs bill can be checked
   against.

2. **The duty is charged on the authority's value, not the customs
   value.** Where the authority has valued the goods, that is the base.
   The customs value is what the business declared, and the difference
   between the two is money.

3. **The adjustments are additions, and they are per unit.** A royalty
   of 50.00 a unit on 1,000 units is 50,000.00 added to the price, and
   the duty goes up with it.

4. **Only a related-party price can be revalued.** Where the buyer and
   the seller are unrelated, the price is what an unrelated buyer paid,
   and a fair value that happens to be on file changes nothing. The
   authority has no basis to revalue it.

5. **A price that has not been supported cannot be used.** Where the
   seller and the buyer are related and there is no evidence the price
   is the price an unrelated buyer would have paid, the declaration
   cannot be used at all — and there may be nothing to value the
   shipment from either.

6. **A shipment with no sale to value still carries duty.** The customs
   value has to be rebuilt backwards from the resale price and the
   margin, and whatever the authority rebuilds it to is the base the
   duty is charged on. A shipment with no declared price is not a
   shipment with no duty.

7. **The margin is on the whole of what the business sells.** The
   rebuilt value is the whole shipment's value, not a unit value, and
   the report says so.

8. **Money owed cannot be filed as nothing to do.** A valuation that is
   accepted but not paid for is still a bill. The cover threshold
   decides how serious a shortfall is; it does not decide whether there
   is one.

9. **A ratio against nothing is not a ratio.** Where there is no customs
   value to compare against, the report says so rather than showing
   1.00x, which would be a claim that two numbers are the same when one
   of them is nothing.

10. **The reader works down the list from the worst problem.** The book
    is ordered by severity, not by money. A declaration that cannot be
    used comes before a revaluation that costs a little more, because
    the first is a decision and the second is a number.

## What it looks like

<!--BOOK-->
```
THE SHIPMENTS
  6 shipments

  6 shipments, 4 of them worth acting on
  40,750.00 is still owed on top of the duties paid
  the worst of them is critical

WHAT NEEDS ATTENTION
  V-1006 - the 300,000.00 declared price is the customs value and the 24,000.00 duty on it has not been paid, so 24,000.00 is still owed
  V-1004 - there was no sale to value, so the customs value has to be rebuilt from the resale price and the margin, and it comes to 175,000.00, which carries 8,750.00 of duty and leaves 8,750.00 still owed
  V-1002 - the authority will value the goods at 600,000.00 against a customs value of 500,000.00, which is 1.20 times it, so the duty rises to 48,000.00 and 8,000.00 is still owed
  V-1003 - the seller and the buyer are related and the 24,000.00 declared price has not been supported, so the authority will not accept it and there is nothing to value the shipment from

WHAT TO DO
  V-1006 - set aside 24,000.00 for the duty on the customs value that has not been paid
  V-1004 - put the resale price and the margin on file for this shipment, because the authority has to rebuild the value from them
  V-1002 - set aside 8,000.00 for the difference between the duty paid and the duty the authority will assess, and check the declared price against the authority's before the next shipment
  V-1003 - put together the transfer-pricing file for this shipment -- the contract, the transfer-pricing study and the evidence that the price is the price an unrelated buyer would have paid -- because the authority will not accept the price without it

WHAT THE STATUSES MEAN
  revalued             the authority will value the goods above the declared price, and the duty goes up
  unsupported          the seller and the buyer are related and the price has not been supported, so it cannot be used
  reconstructed        there was no sale to value, so the value has to be rebuilt
  under_paid           the valuation is accepted, but the duty on it has not been paid
  clear                the declared price is accepted and the duty on it has been paid
  unknown              not enough is known to say

WHAT THE SEVERITIES MEAN
  critical             the business is about to be presented with a bill it has not budgeted for
  high                 the exposure has to be set aside
  medium               worth watching
  low                  worth knowing, not worth acting on
  none                 nothing here is wrong

WHAT THE METHODS MEAN
  transaction_value    the price actually paid or payable
  identical            the price of identical goods sold to unrelated buyers
  similar              the price of similar goods sold to unrelated buyers
  deductive            the price the business charges, worked backwards through the margin
  computed             the price built up from the cost of the goods and a profit
  fallback             the way out when nothing else works
```
<!--/BOOK-->

Every shipment in full:

<!--SHIP-->
```
THE SHIPMENT  V-1006
  V-1006  woven polyester filtration cloth
    the 300,000.00 declared price is the customs value and the 24,000.00 duty on it has not been paid, so 24,000.00 is still owed
    status                     under_paid
    severity                   critical
    method used                transaction_value
    declared price                   300,000.00
    customs value                    300,000.00
    the authority values it at       300,000.00
    the authority over the customs value            1.00x
    duty at 8.0% on the customs value        24,000.00
    duty at 8.0% on the authority value        24,000.00
    duty already paid                      0.00
    still owed                        24,000.00
    the duty is covered by                 0.0%
    units                             25,000.00
    the duty has not been settled yet
    WHAT TO DO  set aside 24,000.00 for the duty on the customs value that has not been paid
```
<!--/SHIP-->

## The statuses

| status | what it means |
|---|---|
| `revalued` | the authority will value the goods above the declared price, and the duty goes up |
| `unsupported` | the seller and the buyer are related and the price has not been supported, so it cannot be used |
| `reconstructed` | there was no sale to value, so the value has to be rebuilt |
| `under_paid` | the valuation is accepted, but the duty on it has not been paid |
| `clear` | the declared price is accepted and the duty on it has been paid |
| `unknown` | not enough is known to say |

The severities run from `none` through `low`, `medium` and `high` to
`critical` — a business about to be presented with a bill it has not
budgeted for.

The methods are the ones the authority works down in order: the
transaction value first, then identical goods, similar goods, the
deductive value, the computed value, and the fallback when nothing
else works.

## How it is checked

The tests are not a description of the code; they are the reason the
code is believed.

```
python3 -m pytest           # 101 tests
python3 check_cvl_regressions.py   # 21 defects, each one put back on purpose
python3 check_cvl_readme.py        # the README quotes the demo's own output
```

`check_cvl_regressions.py` is the one that matters. It puts each of the
21 defects back into the source, one at a time, and insists that the
test suite **fails**. A defect that the suite does not notice is a
defect that is still there.

Several of those defects were found by reading the demo's output rather
than the code. The report called the duty already paid a *deposit*, and
there is no deposit in a customs valuation. The report said the money
"covers the duty" on a shipment with 4,000.00 still owed. A part-paid
duty was filed as `clear` with severity `none` and the action "nothing
to do", because the cover threshold was being used to decide whether
money was owed at all. Each of those is now a test.

Two of the rules are applied in more than one place, and the checker
knows it: a revert that removes one of them leaves the rule working
through the others, so those defects are put back in every place they
live.

## Using it

```python
from cvl import Adjustments, Policy, Valuation, assess

valuation = Valuation(
    valuation_id="V-1",
    description="aluminium sheet coils",
    origin_country="India",
    tariff_code="7606.11",
    related_party=True,
    declared_unit_price=1_000.0,
    quantity=500.0,
    duty_rate=0.08,
    fair_unit_value=1_200.0,
    adjustments=Adjustments(royalties=50.0, packing=8.0),
    duty_paid=40_000.0,
    note="our roofing line, bought from our own plant",
)

policy = Policy(
    revaluation_threshold=1.05,
    credibility_threshold=1.25,
    cover_threshold=0.50,
    related_party_scrutiny=True,
)

book = assess((valuation,), policy)

for exposure in book.exposures:
    print(exposure.valuation.valuation_id, exposure.status.value, exposure.shortfall)
```

## The policy

| setting | what it decides |
|---|---|
| `revaluation_threshold` | how far the authority's value may sit above the customs value before the shipment is called revalued (1.05 by default) |
| `credibility_threshold` | how far above the customs value the authority's value has to be before the declared price cannot be used at all (1.25) |
| `cover_threshold` | how much of the liability the duty already paid has to reach before a revaluation is worth acting on (0.50) |
| `related_party_scrutiny` | whether related-party prices are tested at all (`True`) |
