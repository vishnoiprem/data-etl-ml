# supplier-payment-terms-negotiator

**Which supplier is worth a phone call, and what would the call be worth?**

A supplier offers "2/10 net 30": two percent off if the invoice is paid
within ten days, otherwise the full amount is due in thirty days. Another
supplier offers "net 90" and says nothing at all. Both are selling the
same thing — credit — and the business is paying a different price for it
from each.

The price one supplier quotes is easy to see. The price the other one
charges is not: it is folded into the invoice price, and the only way to
find it is to compare.

This tool prices every supplier's terms the same way, against the
business's own payment cycle, and says which conversations would be worth
real money a year — and, just as usefully, which would not.

---

## The baseline is the business's own cycle

"Net 60" is not expensive or cheap in itself. It is expensive relative
to what the business would have done anyway. A business that pays at
thirty days is **better off** with a supplier who gives it sixty, and
worse off with one who makes it pay at fifteen.

So every supplier's terms are priced against the cycle the business would
have used with no terms at all. That gives two numbers per supplier, and
they are not the same number:

- **What the supplier charges for credit.** The rate per year. A supplier
  offering "2/10 net 30" charges **36.50% a year** for the twenty days of
  cash it takes early. A supplier offering nothing states nothing, and
  puts the price into the invoice instead of onto it.
- **What the terms are worth the business.** Money per year, measured
  against the business's own cycle. Zero means the supplier's terms are
  exactly as good as paying on time. Negative means the supplier is
  making the business worse off than it would be on its own.

---

## The whole book

```
==============================================================================
  THE BOOK OF SUPPLIERS
==============================================================================

  THE NUMBERS
  ----------------------------------------------------------------------------
  Suppliers                                         6
  Spend a year                            326,700.00
  The business's own money costs               8.00%
  The 30-day cycle it pays on                        30 days

  Worth negotiating                                 1
  Worth a year, all of them                  1,213.64

  THE VERDICT
  ----------------------------------------------------------------------------
    Start with Gower Toolworks: it is worth 1,213.64 a year. 1 supplier(s)
    are worth a conversation, worth 1,213.64 a year between them.

  WHO TO CALL FIRST
  ----------------------------------------------------------------------------
  SUPPLIER                               TERMS    WORTH A YEAR
  ------------------------------------------------------------
  Gower Toolworks                       net 15        1,213.64

    Ordered by what the call is worth a year, not by how badly
    the terms feel.

  EVERY SUPPLIER
  ----------------------------------------------------------------------------
  SUPPLIER                               TERMS    WORTH A YEAR     CALL IT
  ------------------------------------------------------------------------
  Ardley Kitchen Supply            2/10 net 30        2,311.23      ACCEPT
    the terms are better than the ask
  Brackwell Hardware             1.5/20 net 45          794.11      ACCEPT
    the call would be worth 174.11 a year, too small to be worth a call
  Cardew Software                 0.5/7 net 30            0.00      ACCEPT
    the call would be worth 153.04 a year, too small to be worth a call
  Fenner Freight                        net 90          545.75      ACCEPT
    the call would be worth 102.33 a year, too small to be worth a call
  Gower Toolworks                       net 15         -211.07   NEGOTIATE
    the call would be worth 1,213.64 a year
  Halloway Print                        net 30            0.00      ACCEPT
    the call would be worth 18.74 a year, too small to be worth a call

    'Worth a year' is what the terms are worth the business,
    measured against the cycle it would pay on anyway. Zero means
    no better and no worse than paying on time.
```

Read the middle of that table carefully. **Fenner Freight gives the
business ninety days and asks for nothing.** Their terms are worth 545.75
a year to the business — a real benefit. And the tool still says do not
call them, because asking for 2/10 net 30 would trade sixty days of cash
for two percent, and at 8% the cash is worth more than the rebate.

That is the finding a supplier negotiator most needs and least expects:
**the supplier who is already generous is not the one to push.** The
supplier making the business pay *early*, on net 15, is the one that
costs money.

---

## One supplier, on the page

```
==============================================================================
  NEGOTIATE -- Gower Toolworks
==============================================================================

  net 15 on 64,200.00 of spend a year

  THE NUMBERS
  ----------------------------------------------------------------------------
  Spend a year                             64,200.00
  Credit against the 30-day cycle                   -15 days
  What the terms are worth a year             -211.07
  Worth if negotiated                        1,213.64

  THE RATES
  ----------------------------------------------------------------------------
  The supplier states nothing                     0.00%
  The business's own money costs                 8.00%

    The supplier puts the price of its credit into the invoice
    price rather than onto the invoice, so it says nothing.

  THE VERDICT
  ----------------------------------------------------------------------------
    These terms are worth -211.07 a year to the business, which is worse
    than the 30-day cycle it would otherwise pay on. Getting 2/10 net 30
    would turn that into 1,002.58 a year, so it is worth asking.
```

Gower Toolworks makes the business pay fifteen days *before* it would
otherwise have paid, and charges nothing for the privilege. That is worth
**-211.07 a year** — money the business is losing by being a customer.
Getting them onto 2/10 net 30 would turn that into 1,002.58 a year, so
the call is worth 1,213.64.

---

## The part that is easy to get wrong: waiting and taking are not additive

For a supplier with a discount, the business has exactly two options, and
it does one or the other. It cannot do both.

- **Wait.** Pay at the net date, forgo the rebate, and hold the cash that
  much longer than it would have held it anyway.
- **Take.** Pay early, get the rebate, and deploy the cash that much
  sooner.

Taking a 2% discount for twenty days means giving up 2% and getting back
the value of twenty days of cash. Against a business whose money earns
8%, twenty days is worth 0.44% — so taking it is worth **1.56% of the
spend**, and that is what the tool reports.

Against a business whose money costs 12%, the same twenty days is worth
0.66%, so taking is worth 1.34%. Against a business paying 30% for
money, it is worth 0.36% — still positive. But a **0.5% discount for
seven days** is a 7.93% annual return, and against a business earning 8%
the business should *not* take it: the discount costs more to capture
than it pays.

So the tool picks, and it reports which way it picked:

```python
from terms import annual_value_of_terms, Policy, Terms

policy = Policy(standard_net_days=30)
terms = Terms(discount_rate=0.02, discount_days=10, net_days=30)

annual_value_of_terms(terms, spend=100_000.0, cost_of_money=0.08, policy=policy)
# 1561.64  -- take the discount: 2,000 of rebate less 438.36 of cash
```

---

## The four answers

| answer | what it means |
|---|---|
| **accept** | The terms are fine, or bad but not worth a call. |
| **negotiate** | Asking for the target would be worth real money a year. |
| **look at the relationship** | The terms leave the business worse off than its own cycle, and no realistic ask fixes it. The conversation is about leaving, not about terms. |
| **nothing to ask for** | There is nothing to ask for — no discount is being sought. |

The second and third are worth separating. **Negotiate** means "ask for
2/10 net 30 and it will be worth money". **Look at the relationship**
means "even the best terms we could ask for would still be worse than
paying on time", which is a different conversation and a different
decision.

---

## How to use it

```python
from terms import Funding, Policy, SupplierTerms, Target, Terms, plan

funding = Funding(
    available_cash=180_000.00,
    cash_yield=0.08,
    borrowing_rate=0.12,
)
policy = Policy(
    standard_net_days=30,
    min_saving_to_negotiate=500.0,
)
target = Target(
    discount_rate=0.02,
    discount_days=10,
    net_days=30,
)

suppliers = [
    SupplierTerms(
        supplier_name="Gower Toolworks",
        terms=Terms(discount_rate=0.0, discount_days=0, net_days=15),
        spend=64_200.00,
        invoice_count=31,
    ),
]

result = plan(suppliers, target, funding, policy)
print(result.reason)             # why, in words
print(result.total_annual_saving)  # 1213.64
```

The spend is the **annual** spend. The whole tool prices things per
year, so a spend figure that meant "last quarter" would quietly price the
negotiation at a quarter of its real worth. The caller scales it.

---

## What is in the box

```
src/terms/
  model.py     the inputs: Terms, SupplierTerms, Funding, Policy, Target
  engine.py    the judgement: negotiate, plan, the pricing
  report.py    what the reader sees: render_plan, render_supplier, ...
scripts/
  run_demo.py  a worked example on a book of six suppliers
tests/
  test_tn_engine.py   the rates, the pricing, the calls
  test_tn_report.py   what the report says
check_tn_regressions.py  breaks each defect on purpose and checks the tests notice
check_tn_readme.py       checks this README quotes the demo's real output
```

`model.py` holds what the business knows; `engine.py` decides;
`report.py` says it in words. Nothing in `engine.py` formats anything.

---

## Running it

```bash
make test         # the test suite
make demo         # the worked example
make regressions  # break each defect on purpose, check the tests notice
make readme       # check this README quotes the demo's real output
```

or, without `make`:

```bash
python3 -m pytest
python3 scripts/run_demo.py
python3 check_tn_regressions.py
python3 check_tn_readme.py
```

There are no third-party dependencies beyond `pytest`. The tool is
standard library only.

---

## The tests, and what they are for

A passing suite does not prove the tool works. A test that cannot fail
on the broken code is not guarding anything. So every defect found
while building this is listed in `check_tn_regressions.py`, put back
into the source one at a time, and the suite is run: if the suite still
passes, the defect is not guarded and the guard has to be written
before the project is finished.

```
22 of 22 defects are guarded by a test
every defect found while building this is guarded by a test
```

The defects include the credit rate not being annualised, the value of
the terms ignoring the business's own cycle, waiting and taking being
added together instead of chosen between, the business always taking so
a bad discount is captured, the saving not being the difference between
the two values, the threshold not applying to terms that are worse than
the business's cycle, and the report printing a credit rate for a
supplier who states nothing.

---

## What this tool does not do

- It does not decide which invoices to pay early. That is
  `early-payment-discount-analyser`, which prices the invoices in
  front of it with the cash and the deadlines.
- It does not model the supplier's relationship, or whether a discount
  is a one-off. It prices the terms in front of it.
- It does not compound. The daily rate is a simple rate, applied the
  same way on both sides of the comparison so the comparison is fair.
- It does not price the goods. It prices the credit.
