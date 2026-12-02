# early-payment-discount-analyser

**Is the early payment discount worth taking?**

A supplier offers "2/10 net 30": two percent off if the invoice is paid
within ten days, otherwise the full amount is due in thirty days. The
discount looks free. It is not.

Taking the discount means having the cash twenty days earlier than you
would otherwise. What that cash would have done in the meantime is what
decides the question — and where the cash comes from decides it just as
much. A business sitting on cash earning 8% should take a 2/10 discount
almost regardless of the invoice. A business paying 12% to borrow, with
cash that earns nothing, should wait.

This tool works that out, says how much the decision is worth, and says
what the discount really costs per year when it is not taken.

---

## The number that surprises people

The discount is not a two percent return. It is a two percent return
*over twenty days*, which annualises to **36.50% a year**.

That is the number a finance director wants: the percentage the business
is paying, per year, for the privilege of paying late. A business that
does not know it is paying 36% a year for the privilege of paying late
cannot fix it.

```
  SUPPLIER              TERMS                   DISCOUNT   COST OF WAITING
  ----------------------------------------------------------------------------
  Ardley Kitchen Supply 2/10 net 30               296.00            36.50%
  Brackwell Hardware    1.5/20 net 45              93.75            21.90%
  Cardew Software       0.5/7 net 30              112.00             7.93%
  Fenner Freight        net 60                      0.00             0.00%
  Gower Toolworks       2/10 net 30               199.50            36.50%
```

---

## The decision on one invoice

```
==============================================================================
  TAKE THE DISCOUNT -- INV-1042
==============================================================================

  Ardley Kitchen Supply
  14,800.00 on 2/10 net 30, dated 2026-02-20

  THE NUMBERS
  ----------------------------------------------------------------------------
  Amount owed                              14,800.00
  The discount                                296.00
  Paying early costs                           67.44
  Worth                                       228.56
  Days bought                                     20
  Cash available                           18,000.00
  Discount deadline                       2026-03-02
  Full amount due                         2026-03-22

  THE RATES
  ----------------------------------------------------------------------------
  Taking it returns                           36.50%
  Waiting costs                               36.50%

    The rate is per year. A discount for a short window is a much
    bigger annual rate than the discount itself, which is why the
    supplier offers it and why cheap cash should take it.

  THE VERDICT
  ----------------------------------------------------------------------------
    Take the discount. It is worth 296.00, and paying early costs 67.44, so it is worth 228.56. The cash is already in the business, and it earns 4.00% a year. Paying 20 day(s) early gives up 32.44 of that return.
```

The discount is worth 296.00. Paying early costs 67.44, which is what
the business gives up by spending its cash twenty days sooner. So it is
worth 228.56, and the answer is take it.

---

## The whole book

```
==============================================================================
  THE BATCH OF INVOICES
==============================================================================

  THE NUMBERS
  ----------------------------------------------------------------------------
  Invoices                                         5
  Invoiced                                 56,525.00
  Discounts on offer                          701.25
  Worth taking                                359.94
  Cost of taking them                         229.31
  Take the discount                                3
  Wait                                             1
  Nothing to decide                                1

  THE VERDICT
  ----------------------------------------------------------------------------
    Take the discount on 3 of the 5 invoice(s). That is worth 359.94.
    Wait on 1 of them. Giving up 112.00 of discount, and paying early on those would cost 190.27.
    1 invoice(s) have no decision to make: the discount has expired or there was never one.
    The discount is not free money. It is the supplier's price for getting the cash early,
    and what it is worth depends on what that cash would have done.
```

Note that the book is **not** the same as the sum of the invoices decided
one at a time. The cash is spent as the book is worked through, in the
order the deadlines fall, and an invoice decided third sees a smaller
balance than the same invoice decided first. Deciding each invoice on
its own against the same balance is a trap: a business with 18,000 of
cash would decide that three invoices totalling 49,025 can all be paid
early from cash.

---

## The part that is easy to get wrong: borrowed money is not free money

Borrowed money has to come from somewhere. It comes from the bank, at
the borrowing rate — or from the business's own balance, at the yield.
So the price of a borrowed pound is the interest *less* the return that
money earns while it sits in the balance, because borrowed money goes
to work like everything else in the account.

This makes the two routes the same decision seen from two sides, and
that agreement is the test that the model is right:

- A business with 100,000 earning 8% that pays a 10,000 invoice early
  from that cash **gives up** 43.84 of return.
- A business that borrows the 10,000 at 3% instead still has 110,000 in
  the balance earning 8%, rather than 100,000, so it **gains** 43.84 —
  exactly the same 43.84 the other route gave up, less whatever the
  borrowing costs.

So borrowing is only the cheaper source when the borrowing rate is
*below* the yield. When it is, the tool reports the interest as the
cost and the return on the borrowed money as a separate gain, and never
nets them into a negative "cost" — a cost of −27.40 reads as a mistake
in a report, and it hides which part is which.

A business with **no cash of its own** cannot borrow cheaply, because
there is no balance for the borrowed money to sit in and work. The
whole amount is priced at the borrowing rate.

The facility is enforced too. A business that has borrowed 40,000 of a
50,000 facility has 10,000 left, and a discount is not worth borrowing
past a limit to get.

---

## How to use it

```python
from datetime import date

from earlypay import Funding, Invoice, PaymentTerms, decide, plan_batch

terms = PaymentTerms(discount_rate=0.02, discount_days=10, net_days=30)

invoice = Invoice(
    invoice_id="INV-1042",
    supplier_name="Ardley Kitchen Supply",
    amount=14_800.00,
    invoice_date=date(2026, 2, 20),
    terms=terms,
)

funding = Funding(
    available_cash=18_000.00,
    cash_yield=0.04,
    borrowing_rate=0.11,
    borrowing_fee=35.00,
)

decision = decide(invoice, funding, today=date(2026, 3, 2))
print(decision.decision)   # take_discount
print(decision.reason)     # why, in words
```

For a book of invoices, use `plan_batch` rather than a loop over
`decide`:

```python
decisions = plan_batch([invoice, another_invoice], funding, today=date(2026, 3, 2))
```

`plan_batch` works through the invoices in the order the money is
needed, spending the cash as it goes and enforcing the borrowing
facility.

---

## What is in the box

```
src/earlypay/
  model.py     the inputs: PaymentTerms, Funding, Invoice, Choice, Decision
  engine.py    the judgement: decide, plan_batch, summarise
  report.py    what the reader sees: render_decision, render_batch, ...
scripts/
  run_demo.py  a worked example on a book of five invoices
tests/
  test_ep_engine.py   the rates, the funding model, the book
  test_ep_report.py   what the report says
check_ep_regressions.py  breaks each defect on purpose and checks the tests notice
check_ep_readme.py       checks this README quotes the demo's real output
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
python3 check_ep_regressions.py
python3 check_ep_readme.py
```

There are no third-party dependencies beyond `pytest`. The tool is
standard library only.

---

## The tests, and what they are for

A passing suite does not prove the tool works. A test that cannot fail
on the broken code is not guarding anything. So every defect found
while building this is listed in `check_ep_regressions.py`, put back
into the source one at a time, and the suite is run: if the suite still
passes, the defect is not guarded and the guard has to be written
before the project is finished.

```
18 of 18 defects are guarded by a test
every defect found while building this is guarded by a test
```

The defects include borrowed money being treated as free money, the
business's own cash being priced at the wrong rate, the gain on
borrowed money being netted into the cost, the borrowing limit not
being enforced, each invoice in a book being decided against the same
cash, the cash being spent even when the invoice is waited on, the
borrowed money being taken out of the business's own balance, and the
report showing a discount deadline for terms that have no discount.

---

## What this tool does not do

- It does not choose which invoices to pay early. It prices the ones
  you give it.
- It does not model the supplier's relationship, or whether a discount
  is a one-off. It prices the discount in front of it.
- It does not compound. The daily rate is a simple rate, applied the
  same way on both sides of the comparison so the comparison is fair.
- It does not do currency. That is
  `remittance-fx-optimizer`.
- It does not chase overdue invoices. That is
  `dunning-ladder-analyser`.
