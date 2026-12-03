# Quality-defect cost tracker

What poor quality costs a business, whose fault it is, and which
supplier is worth a conversation.

A business buys goods. Some of them arrive defective. The cost of
that is not one number, and a tool that measures it has to be careful
about two things.

## A defect is not one number

What happens to a defective unit depends on what the defect is and
what the business does about it:

- **Scrap.** The unit is thrown away. The business paid for it and
  gets nothing, and the customer waits.
- **Rework.** The unit is fixed and sold. The business paid for the
  unit *and* for the fixing, and the unit eats margin it will never
  see.
- **Return.** The unit goes back to the supplier. The money comes back
  eventually, but the freight goes both ways and nobody buys the
  space it took.
- **Claim.** The unit is shipped and fails at the customer. The
  business pays for the replacement and the call-out, and the
  customer's patience runs out.

So a defect carries a **disposition**, and the disposition decides the
bill.

## A defect found at the customer is not a defect found at the door

The same defect rate, caught on incoming inspection, is a scrap and a
rework. Caught by the customer, it is a replacement, a call-out and a
lost account. So where each defect was found is part of what it
costs, and the tool counts the escapes **in units**: three widgets
that failed at three customers is three escapes, not one record.

## Whose fault it is

Not every defect is the supplier's. Some are the goods failing the
specification (the supplier's fault), some are damage in transit,
some are the specification itself being wrong (the business's own
fault), and some are the business damaging its own stock in
handling.

**The verdict is judged on the defects that are the supplier's fault.**
A supplier is not judged on defects the business caused itself —
judging them on it is how a supplier ends up on a watch list for
somebody else's mistake, and how a supplier stops being willing to
help.

The money splits three ways, and the three add up to the whole:

| | what it is |
|---|---|
| **the supplier's** | the defects they caused, and the money tied up in the goods they made unsellable |
| **the business's own** | the defects the business caused, and the money tied up in those goods |
| **nobody's** | the cost of looking for the defects. It belongs to nobody: it is the price of not knowing |

## The two rates

A supplier can ship a lot of cheap bad goods and hardly cost anything,
or a few expensive ones and cost a great deal. So there are two
rates, and the **value rate** decides the verdict:

- `defect_rate` — the share of the units that were defective
- `defect_value_rate` — the share of the money that was defective

They are the same number when every unit in the shipment is worth the
same, and differ exactly when the defects are concentrated in the
expensive goods, which is the case that matters.

## What the business has to tell the tool

These are facts about the business that cannot be derived from a list
of shipments:

| rate | what it is |
|---|---|
| `rework_cost` | what it costs to rework one defective unit |
| `return_freight` | what it costs to send one defective unit back |
| `callout_cost` | what it costs to send someone out to a customer |
| `margin` | the margin on the goods. `None` means **not known**; zero means no margin, which is a real answer |
| `cost_of_money` | the cost of money |
| `return_days` | how many days the money is out on a returned unit |

Where the business has not said, the tool says nothing rather than
guessing. A cost that is not known is reported as not known, not as
zero, because zero is a number that says "this cost nothing". If the
margin is not known, the report says the figure is **understated**.

## The output

Here is one supplier whose defects were the business's own fault. It
cost 5,832.00, and there is nobody to negotiate with:

```
========================================================================
Cranleigh Castings
  VERDICT      WATCH
  WHY          none of the 16.7% of the money that was defective was the supplier's fault: the 5,832.00 is the business's own doing

  THE GOODS
    1 shipments, 1,200 units, 36,000.00 bought
    16.7% of the units were defective, 16.7% of the money was
    0.0% of the money was defective AND the supplier's fault, and that is what decided it
    0.0% of the units were defective and the supplier's fault

  THE COSTS
    the defects the business found    5,640.00
    the defects that reached customers 0.00
    looking for the defects           0.00
    the cost of money on unsold goods 192.00
    the whole thing                   5,832.00

  WHOSE FAULT
    the supplier should be held to    0.00
    the business's own doing          5,832.00
    nobody's: the cost of looking    0.00
    0.0% of the blame is the supplier's

  THE ESCAPES
    none: every defect was caught before the customer saw it
    defects took 19.00 days on average to be found

  THE MONEY TIED UP
    unsellable goods worth            2,400.00
```

And the whole book:

```
========================================================================
  THE QUALITY OF THE BOOK
========================================================================

  156,000.00 of goods bought from 4 suppliers
  3,800.00 of it could not be sold
  11,208.85 of quality cost across the book
  3,596.85 of it is the suppliers' fault
  5,832.00 of it is the business's own doing
  1,780.00 of it belongs to nobody
  5 units reached customers
  11,208.85 of quality cost across the book, 5 units reached customers, and 62% of the blame was the business's own doing

========================================================================
  WORTH A CONVERSATION
========================================================================

  A supplier whose defects reached a customer comes first,
  whatever the money says.

    Bracknell Widgets
      FIX - 5 units reached the customer: the cost is 1,932.00 and the customers have already paid for it
      1,932.00 of quality cost

========================================================================
  NOT WORTH A CONVERSATION YET
========================================================================

  These suppliers are not on the list above. The quality is
  good enough, the cost is too small to chase, or the defects
  were the business's own doing and there is nobody to talk to.

    Ardley Components
      WATCH - 2.4% of the money was defective and the supplier's fault: 2,055.95 of quality cost

    Cranleigh Castings
      WATCH - none of the 16.7% of the money that was defective was the supplier's fault: the 5,832.00 is the business's own doing

    Dunmore Fasteners
      WATCH - 0.0% of the money was defective and the supplier's fault: 108.90 of quality cost

========================================================================
  THE BUSINESS'S OWN DOING
========================================================================

  These defects were not the supplier's fault. They were the
  business's own specification, or its own handling, and the
  money is still gone. There is nobody to negotiate with.

    Cranleigh Castings
      5,832.00 of the 5,832.00 is the business's own fault

    the whole book              5,832.00
    61.9% of the blame was the business's own doing

========================================================================
  NOBODY'S FAULT
========================================================================

  The cost of looking for the defects. Not the supplier's
  bill, and not the business's fault either: it is the
  price of not knowing.

    the whole book              1,780.00

========================================================================
  EVERY SUPPLIER
========================================================================

  ranked by what the quality costs

    Bracknell Widgets
      FIX - 1,932.00 of quality cost, 2.2% of the money defective and the supplier's fault, 5 units escaped

    Cranleigh Castings
      WATCH - 5,832.00 of quality cost, 0.0% of the money defective and the supplier's fault, 0 units escaped

    Ardley Components
      WATCH - 2,335.95 of quality cost, 2.4% of the money defective and the supplier's fault, 0 units escaped

    Dunmore Fasteners
      WATCH - 1,108.90 of quality cost, 0.0% of the money defective and the supplier's fault, 0 units escaped

========================================================================
  WHAT THE NUMBERS ARE
========================================================================

  the defects the business found    a bill for what happened
  the defects that reached customers a bigger bill for the same thing
  looking for the defects           a standing cost, paid every time
  the cost of money on unsold goods the cost of owning stock

  the whole book's quality cost    11,208.85
  the suppliers should be held to   3,596.85
  the business's own doing          5,832.00
  nobody's: the cost of looking    1,780.00
```

## Using it

```python
from qdef import Cause, Defect, Disposition, Policy, Shipment, Supplier, plan

policy = Policy(
    rework_cost=18.0,
    return_freight=6.0,
    callout_cost=140.0,
    margin=0.30,
    cost_of_money=0.08,
    return_days=45,
)

bracknell = Supplier(
    supplier_name="Bracknell Widgets",
    shipments=(
        Shipment(
            shipment_id="S-2001",
            supplier_name="Bracknell Widgets",
            units_received=400,
            goods_value=40_000.0,
            defects=(
                Defect(
                    defect_id="D-7",
                    supplier_name="Bracknell Widgets",
                    quantity=3,
                    defective_value=300.0,
                    disposition=Disposition.CLAIM,
                    cause=Cause.SUPPLIER,
                    found_at="customer",
                ),
            ),
        ),
    ),
    inspection_rate=0.50,
    inspection_cost=2.50,
)

book = plan([bracknell], policy)
print(book.qualities[0].outcome)      # Outcome.FIX
print(book.qualities[0].total_cost)   # the whole bill
print(book.worth_fixing)              # who to talk to, and in what order
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the worked example above
python3 check_qd_regressions.py    # break each defect, check the tests notice
python3 check_qd_readme.py         # check the README quotes the demo
```

The regression checker is the one that matters. A passing test suite
does not prove the tool works: a test that cannot fail on the broken
code is not guarding anything. Every defect found while building this
is listed in `check_qd_regressions.py`, put back into the source one
at a time, and the suite is run. If the suite still passes, the
defect is not guarded and the guard has to be written before the
project is finished.

There are 22 of them, and all 22 are guarded.
