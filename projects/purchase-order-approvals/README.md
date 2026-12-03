# Purchase Order Approvals

Every business buys things through purchase orders, and every business has
rules about who signs them off. A small order goes to the budget holder. A
big one goes to the budget holder and then to finance. A purchase from a
supplier that has been a problem goes to somebody higher up, whatever it
costs.

The trouble is that the rules are spread across a policy document, a
delegation of authority, and what people happen to know about which supplier
is trouble. So an order gets raised, and it sits. Nobody is sure who has to
approve it, so nobody does. Meanwhile the supplier is waiting and the goods
are late.

So the job is to work out, for each order:

- **the approval chain** — who has to approve it, in what order
- **where it is** — what stage it has reached, and what it is waiting for
- **how long it has been waiting** — and which orders are stuck
- **what it is worth** — the value at risk in the ones that are stuck

This project does that.

## The chain

Every order goes to the **budget holder** for its department. On top of that:

| | |
|---|---|
| over the department limit | also needs **finance** |
| over the finance limit | also needs the **director** |
| over the director limit | also needs the **board** |
| supplier has been difficult | also needs somebody **senior**, however small the order |
| supplier is not on the approved list | also needs **supplier vetting** |

The last two are not about the money. A supplier that has been a problem
needs somebody senior to look at the order, because the alternative to
approving it is not switching supplier. An order for a supplier nobody has
vetted needs somebody who can vet them, which is not the budget holder's
job. Both are added *after* the money approvers, because they are reasons to
be careful rather than reasons the money is big.

A risky supplier does not get the director twice. If the order is big enough
to need the director anyway, one director is enough.

## The three numbers that have to be kept apart

This is the part that is easy to get wrong, and this project gets it right:

- **Value waiting to be approved** — everything pending. This is what the
  queue is worth.
- **Value waiting too long** — the orders that have been waiting past the
  chase limit, whatever they are worth.
- **Value worth chasing** — the orders that have been waiting too long *and*
  are worth somebody's attention.

The last one is smaller than the second one, and it has to be. A four-thousand-pound
order waiting a fortnight is late, and is not worth a chase. Adding the
small late orders to the big ones would tell somebody to go and chase six
orders when two of them are not worth the walk.

Waiting too long is a fact about the clock. Whether it is worth anyone's
attention is a separate question. The two are kept apart throughout.

## The actions an order can be in

| | |
|---|---|
| **pending** | raised, and waiting for somebody |
| **approved** | signed off all the way through |
| **rejected** | turned down; not pending, and not stuck |

A rejected order is not stuck. It has been decided.

## Running it

```
make test         # the tests
make demo         # a queue of fourteen purchase orders
make regressions  # break the code on purpose and check the tests notice
make readme       # check this README quotes the demo's own output
```

## What it looks like

The summary and the verdict:

```
==============================================================================
  THE APPROVAL QUEUE
==============================================================================

  As at 30 Nov 2026

  THE NUMBERS
----------------------------------------------------------------------------
  Orders raised                                     14
  Waiting to be approved                            11
  Waiting too long                                   8
  Worth chasing                                      6

  Value waiting to be approved              463,700.00
  Value waiting too long                    427,600.00
  Value worth chasing                       418,600.00

  THE VERDICT
----------------------------------------------------------------------------
    PO-1042, PO-1043, PO-1044, PO-1046, PO-1049, PO-1051 need chasing. The
    orders waiting are worth 463,700.00, and the ones worth chasing are worth
    418,600.00.
```

The queue — what is waiting, on whom, and for how long:

```
==============================================================================
  THE QUEUE
==============================================================================

  As at 30 Nov 2026

  WHAT IS WAITING
----------------------------------------------------------------------------
  ORDER     DEPARTMENT          WAITING ON          DAYS       AMOUNT
  ----------------------------------------------------------------------------
  PO-1042   building supplies   finance           4 late    21,500.00
  PO-1043   building supplies   director          12 late    96,000.00
  PO-1044   building supplies   board             14 late   240,000.00
  PO-1045   plant               budget holder          1     1,200.00
  PO-1046   warehouse           finance           10 late    38,000.00
  PO-1047   plant               finance                3    27,500.00
  PO-1049   warehouse           finance           9 late    14,200.00
  PO-1050   building supplies   budget holder     5 late     4,900.00
  PO-1051   contracts           finance           13 late     8,900.00
  PO-1052   plant               budget holder          0     7,400.00
  PO-1054   property            budget holder     16 late     4,100.00

  ----------------------------------------------------------------------------
  WAITING TO BE APPROVED                                  463,700.00
```

The list somebody actually works down — and what it leaves out:

```
==============================================================================
  THE ONES TO CHASE
==============================================================================

  Waiting more than 3 days, and worth more than 5,000.00.

    PO-1042 - site consumables, quarterly
      building supplies   Whitlock Fixings          21,500.00
      - it is 21,500.00, over the 5,000.00 the budget holder can approve

    PO-1043 - timber and sheet goods, six month order
      building supplies   Redfern Hardware          96,000.00
      - it is 96,000.00, over the 5,000.00 the budget holder can approve
      - it is over the 50,000.00 that finance can approve

    PO-1044 - steel stockholding, annual
      building supplies   Harbour Metals           240,000.00
      - it is 240,000.00, over the 5,000.00 the budget holder can approve
      - it is over the 50,000.00 that finance can approve
      - it is over the 200,000.00 that the director can approve
      - Harbour Metals has been difficult to deal with, so it needs somebody
      senior

    PO-1046 - packaging film, annual
      warehouse           Brightwater Packaging     38,000.00
      - it is 38,000.00, over the 5,000.00 the budget holder can approve
      - Brightwater Packaging is not on the approved list, so it needs vetting

    PO-1049 - pallet delivery, out of hours
      warehouse           Kestrel Freight           14,200.00
      - it is 14,200.00, over the 5,000.00 the budget holder can approve
      - it is over the 10,000.00 and has been priced from one quote only

    PO-1051 - glass, curtain wall units
      contracts           Marchmont Contracts        8,900.00
      - it is 8,900.00, over the 5,000.00 the budget holder can approve

  PO-1050, PO-1054 are also waiting too long, but not worth a chase.

  ----------------------------------------------------------------------------
  WORTH CHASING                                           418,600.00
```

And who is holding what — the answer to "who do I need to chase?":

```
  BOARD
----------------------------------------------------------------------------
    PO-1044         Harbour Metals           240,000.00

    Held here                                  240,000.00

  FINANCE
----------------------------------------------------------------------------
    PO-1042         Whitlock Fixings          21,500.00
    PO-1046         Brightwater Packaging     38,000.00
    PO-1047         Corrigan Engineering      27,500.00
    PO-1049         Kestrel Freight           14,200.00
    PO-1051         Marchmont Contracts        8,900.00

    Held here                                  110,100.00
```

## Using it

```python
from datetime import date
from decimal import Decimal

from approvals import ApprovalPolicy, PurchaseOrder, Supplier, queue

policy = ApprovalPolicy(
    department_limit=Decimal("5000.00"),   # the budget holder's limit
    finance_limit=Decimal("50000.00"),     # finance's limit
    director_limit=Decimal("200000.00"),   # the director's limit
    chase_after_days=3,                    # how long before it is chased
    chase_value=Decimal("5000.00"),        # the smallest order worth a chase
    quote_threshold=Decimal("10000.00"),   # above this, quotes are needed
)

the_queue = queue(
    [
        PurchaseOrder(
            reference="PO-1043",
            description="timber and sheet goods, six month order",
            department="building supplies",
            amount=Decimal("96000.00"),
            raised_by="R. Okonjo",
            raised_on=date(2026, 11, 18),
            supplier="Redfern Hardware",
        ),
    ],
    policy=policy,
    as_of=date(2026, 11, 30),
    suppliers=[Supplier(name="Redfern Hardware", criticality=3)],
    approvals_given={"PO-1043": 2},
)

for assessment in the_queue.urgent:
    print(assessment.reference, assessment.waiting_on, assessment.days_waiting)
```

## The layout

```
src/approvals/
  model.py     PurchaseOrder, Supplier, ApprovalPolicy, ApprovalStep, OrderAssessment, ApprovalQueue
  engine.py    assess() for one order, queue() for the whole book
  report.py    render_summary, render_queue, render_stuck, render_by_role, render_detail
scripts/
  run_demo.py  the queue of fourteen orders
tests/
  test_approvals_engine.py  the routing and the decisions
  test_approvals_report.py  what the reports say, and how wide they are
```

## How it was checked

A passing test suite does not prove a project works. Two things are checked
here beyond the tests passing.

**`check_approvals_regressions.py`** breaks the code on purpose, once for
each defect that was found while building this, and checks the suite fails.
Every defect listed below is a real mistake that was made, found by running
the thing and reading the output, and fixed. A defect the suite still passes
is not guarded by anything.

```
28 of 28 defects are guarded by a test
every defect found while building this is guarded by a test
```

The defects it guards, and what each one was:

| Defect | What was wrong |
|---|---|
| an order over the department limit does not need finance | the chain was one long for every order |
| an order over the finance limit does not need the director | as above |
| an order over the director limit does not need the board | as above |
| the budget holder is not always the first approver | the chain did not start where it should |
| a risky supplier does not need somebody senior | the rule that matters most was missing |
| a risky supplier gets the director twice | the same order asked for two directors |
| an unapproved supplier does not need vetting | an unvetted supplier could be bought from without a second look |
| the approval given is not counted | every order looked like it was at the first step |
| an order is approved before the chain is finished | a one-signature order on a short chain was wrongly approved |
| a rejected order is still treated as pending | a turned-down order was chased |
| the days waiting are counted from the wrong day | the age of an order was not its age |
| the days waiting can be negative | an order raised in the future was counted as waiting a negative time |
| an order waiting exactly the limit counts as stuck | the boundary was on the wrong side |
| a small order waiting a long time is still worth chasing | the chase list was padded with orders not worth chasing |
| an order worth chasing does not have to be stuck | an order raised today was on the chase list |
| the value chasing is the value waiting | the two figures were the same number |
| the value stuck leaves out the orders that are not worth chasing | the two figures were the same number the other way |
| the reason for an order over the limit is not given | the fallback said an over-limit order was "within the limit" |
| the reason for a risky supplier is not given | the order needed a director and did not say why |
| a split purchase is not mentioned | spend split to get under a limit went unnoticed |
| a single quote under the threshold is still raised | small orders were flagged for no reason |
| the queue does not hold every order | orders went missing from the book |
| the who is holding what groups by nobody | the report was a list with no headings |
| the chase list does not say which orders are not worth chasing | the report hid what it had left out |
| the chase list includes the orders not worth chasing | the report did not match its own total |
| the verdict names the orders that are not worth chasing | the headline was the wrong list |
| the queue table is wider than the page | four characters over |
| the who is holding what report does not say who | the report had no headings |

Two of these are worth dwelling on. The *reason* fallback was the subtle
one: when an order over the limit had its reason removed, the code fell
through to a sentence saying it was *within* the limit — and that sentence
contained the same words as the correct one, so the test passed and the
report said something false. The other two figures — the value waiting and
the value worth chasing — were the same number in the code, and the tests
that checked them were checking a single figure twice.

The serious defects in this project were not wrong-looking numbers. They
were right-looking numbers that were measuring something else.

**`check_approvals_readme.py`** runs the demo and checks that every block of
output quoted above is exactly what it prints. A README with made-up numbers
in it is worse than no README.

```
checked 6 block(s) in the README
every output block in the README is what the demo prints
```

## What this does not do

- It does not decide whether an order should be bought. It works out who
  has to sign it off and how long it has been waiting.
- It does not know who the budget holder is. It works with roles, because
  the person in the role changes and the rule does not.
- It does not chase anybody. It works out what is worth chasing.
- It does not treat a policy breach as a rejection. A split purchase is
  flagged and sent up the chain; whether to buy it is still a decision for
  the approvers.
