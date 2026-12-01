# Purchase-order price-variance and overpay detector

**What the business agreed to pay, what it paid, and what the difference is worth.**

Between the price a business agrees and the price it is charged sits a
pile of small decisions: a quantity break that was not applied, a
rush order, a substitution nobody recorded, a short delivery billed
in full. Most of them are legitimate. A few are not, and the ones that
are not are money.

This tool takes what the business actually paid, what each supplier
actually agreed, and says four things about every order:

- **what was agreed** -- the unit price at the quantity ordered,
  taking the quantity breaks into account;
- **what was charged** -- and the difference between the two;
- **what the business can get back** -- after the share it expects to
  recover, and including the goods that never arrived;
- **and what to do** -- including the orders where there is nothing to
  compare against, which is the finding in itself.

The tool will not report a price variance as money when the goods never
arrived, and it will not report an order with no agreed price as
correct. Both of those were defects in an earlier version of this
tool, and both are now pinned by tests.

## The worked example

Eight purchase orders, and what each one cost against what the
business had agreed:

```bash
python3 scripts/run_demo.py
```

```
  THE ORDERS
==========================================================================

  8 orders
  4,930.00 was overcharged in all
  2,400.00 was paid for goods that were never delivered
  6,230.50 is expected back in all
  100.00 was undercharged, which is an invoice that is wrong rather than money
  2,480.00 of spend had no agreed price at all (1.9% of the book)
  6,205.00 would be claimed by:
    PO-4395 - metalsco -> 3,570.00
    PO-4360 - castworks -> 2,040.00
    PO-4417 - fastenworks -> 595.00

==========================================================================
```

Every order, in full:

```
PO-4395 - metalsco
  VERDICT      CLAIM
  WHY          the business was overcharged 4,200.00, and it expects to get 3,570.00 of it back

  THE ORDER
    copper pipe, 6,000 ordered
    charged                    6.50 a unit
    agreed                     5.80 a unit

  THE VARIANCE
    a unit                      0.70 over
    on the order                4,200.00

  WHAT IT CAN GET BACK
    it would collect             3,570.00 at 85% recovery rate

  WHAT TO DO
    the business was overcharged 4,200.00, and it expects to get 3,570.00 of it back
    so ask metalsco to credit 3,570.00 on PO-4395

==========================================================================
```

## What it says

| verdict | what it means |
|---|---|
| `claim` | the business was overcharged, and it is worth chasing |
| `dispute` | the business was overcharged, but it is a small amount |
| `monitor` | there is no agreed price behind the order |
| `ok` | the price charged is the price agreed |
| `undercharged` | the business was charged less than it agreed |

## The rules it applies

1. **A price is agreed for a quantity.** The contract line is the
   price at the contracted quantity, and the quantity breaks above it
   apply when the order reaches them. An order *below* the contracted
   quantity is still priced at the contracted price: the business
   negotiated a price and then bought less of it.

2. **A break belongs to its own part and its own supplier.** Matching
   a break on the quantity alone applies one part's discount to
   another, and the tool then reports the business as overcharged by a
   number that has nothing to do with the order.

3. **The variance is on the units that were delivered.** A short
   delivery is billed short, and the variance is on what arrived.

4. **Units that were invoiced but never delivered are money.** The
   price was right and the goods still did not arrive. An order where
   the price agreed and the delivery did not is not an order with
   nothing to do.

5. **Only an overpayment is money the business can get back.** An
   underpayment is money it was not charged, which is a different kind
   of problem: the invoice is wrong, and it is counted separately so it
   cannot be mistaken for a saving.

6. **The business will not get the whole overpayment.** The recovery
   rate is the business's own view of how much it will really be
   credited. The recoverable figure is what is expected, not what was
   overcharged.

7. **An overpayment too small to chase is not a claim.** Below the
   material amount the verdict is `dispute`: worth raising, not worth a
   credit note on its own.

8. **An order with no agreed price is `monitor`, not `ok`.** There is
   nothing to compare the charge against, so there is no variance --
   and that is exactly why it needs saying. An order with no agreed
   price is the order most likely to be wrong.

9. **The reason text and the verdict cannot disagree.** The reason is
   worked out in the same order the verdict uses.

10. **The summary's figures cannot contradict each other.** The money
    lost to an overpayment, the money paid for goods that never
    arrived, and the money expected back are three different numbers,
    and a headline that introduces one of them with "of that" claims
    the second is a part of the first.

11. **A headline that introduces a list must quote the list.** The
    worth-claiming headline and the list underneath it are the same
    money, measured the same way.

12. **Percentages are shown at a readable precision.** A share is not
    a measurement, and "1.87127% of the book" is noise.

## Using it

```python
from pov import ContractLine, Policy, PurchaseOrder, analyse, book

BOLTS = ContractLine(
    part="M12 bolt",
    quantity=1_200.0,
    unit_price=2.40,
    supplier="fastenworks",
)

BOLTS_BREAK = ContractLine(
    part="M12 bolt",
    quantity=5_000.0,
    unit_price=2.10,
    supplier="fastenworks",
)

POLICY = Policy(
    material_amount=250.0,   # below this an overpayment is not worth an email
    recovery_rate=0.85,       # what the business expects to be credited
    unpriced_tolerance=0.10,  # the share of spend that may have no price
)

verdict = analyse(
    PurchaseOrder(
        reference="PO-4417",
        part="M12 bolt",
        supplier="fastenworks",
        quantity=2_000.0,
        charged_unit_price=2.75,
        contract=BOLTS,
    ),
    POLICY,
    breaks=(BOLTS_BREAK,),
)

print(verdict.verdict.value)   # claim
print(verdict.reason_text)     # why
```

`book()` takes the whole tuple of orders and returns the totals:

```python
b = book((order,), POLICY, breaks=(BOLTS_BREAK,))
print(b.total_overpaid)         # what the invoices say was overcharged
print(b.total_undelivered)      # what was paid for goods that never came
print(b.total_recoverable)      # what the business expects back
print(b.worth_claiming)         # the ones worth chasing
```

## The checks

```bash
make check
```

- `python3 -m pytest` -- the suite, every rule of the engine and the
  report pinned.
- `python3 check_pov_regressions.py` -- breaks the code on purpose, one
  defect at a time, and checks the suite goes red. **All seven of them
  are guarded.** A revert that passes silently is a gap in the tests,
  not a victory.
- `python3 check_pov_readme.py` -- checks every block of output in this
  README is what the demo actually prints, character for character.

## The layout

```
src/pov/
├── model.py    the inputs and the policy -- the facts about the business
├── engine.py   the judgement -- what was agreed, what was charged, what it is worth
├── report.py   what the reader sees
└── __init__.py
```

The split is deliberate. `model.py` holds only facts: what the
supplier agreed, what was ordered, what was charged, what arrived,
and what the business says it is realistic about. `engine.py` holds
only judgements. `report.py` holds only presentation. A number that is
presented as a finding and then disowned somewhere else in the same
document is the defect this project was written to avoid.
