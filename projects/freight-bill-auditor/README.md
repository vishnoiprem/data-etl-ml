# freight-bill-auditor

Whether a freight bill adds up, and what the difference is worth.

A freight bill is not one number. It is a base freight charge plus a
set of **accessorials** -- charges the carrier adds for things that
happened to the container rather than to the goods: the box sat at
the terminal too long, the paperwork arrived late, the pallet was the
wrong size. Each one is a real cost, and each one is charged at a
rate the shipper agreed to somewhere in a tariff nobody reads.

Most of the money in a freight bill is in the charges nobody checked.
This tool goes through them, works out what each one should have
cost, and says which of them are worth having money back over.

## What it does

For every charge on every bill:

- works out what the charge **should** have cost, at the agreed
  rate, on the units that can actually be charged for;
- says whether the charge is **over** the agreed rate, **under** it,
  or **not checkable at all** because there is no agreed rate;
- says whether the difference is **worth arguing over**, which
  depends on the business's own material amount and recovery rate;
- compares the charge's rate against the rate the **rest of the
  book** pays for the same kind of charge, so a rate nobody else is
  paying does not go unnoticed; and
- says where every figure is counted, so that a reader who adds
  two numbers together does not add the same money twice.

## The rules it works by

1. **Free time comes off before the charge is calculated.** A carrier
   that charges for the days it gave away is charging for something
   that was free. A tool that checks the total against the rate
   without subtracting the allowance calls a correct bill wrong.

2. **The tolerance comes off after the free time**, because it is the
   slack on top of the free allowance, not instead of it.

3. **A charge with no agreed rate is not a charge that is fine.** It
   is a charge nobody checked, and it is reported as unexplained and
   counted apart from the excess.

4. **A difference that is not worth the argument is still
   reported.** The business said a dispute has to be worth its
   material amount to make, and a difference below it is noted
   rather than escalated.

5. **A charge below the agreed rate is not a favour.** There is no
   money to get back, but the rate used is not the rate agreed, and
   a carrier that under-charges one line gets it back on another.

6. **The recovery rate is a share, not a certainty.** The money the
   business expects back is a share of what it disputes, and it is
   never added to the excess it came from.

7. **The gross excess splits into two shares** -- the bills worth
   disputing and the bills whose difference is too small to argue
   over -- and the two add up to the gross.

8. **The expected-back figure is a share of the worthwhile excess**,
   not an addition to it, and the list of bills under it adds up to
   the figure above it.

9. **The unexplained money is outside the excess**, and is counted
   and said separately. It is money that cannot be checked, which is
   a different thing from money that was charged too much.

10. **The under-charged money is measured across the charges**, not
    across the bills. A bill can be under-charged on one line and
    over-charged on another, and it is the charge that carries the
    finding.

11. **A rate is compared against the lower median of the charges of
    its own kind.** Not the mean, and not the mean of the others
    once this one is taken out: with two rates of 210.00 and 310.00
    the mean of the others is 260.00, and the charge at 210.00 would
    then be said to be out of step with a book that pays 210.00.

12. **A rate is compared only against its own kind.** A fuel
    surcharge is not out of step because the terminal handling
    charge is different.

13. **Every finding is shown.** A rate compared against the book and
    then never printed is not a finding.

14. **A bill with more than one finding says all of them.** Picking
    the first and stopping sends the reader after the wrong thing.

15. **The reason under a verdict agrees with the verdict.** A reason
    that contradicts the verdict printed under it is worse than no
    reason at all.

16. **The verdict in the legend is a verdict a bill can get.** Every
    verdict listed is reachable, and a bill with nothing on it is
    `none` rather than `accept`.

17. **The counts read properly.** "1 charge that does not add up",
    not "1 charge(s) that do not add up", and "1 chargeable unit",
    not "1 chargeable units".

18. **The allowance shows the whole sum** -- units charged, less the
    free time, less the tolerance -- so that a reader can check it
    against the bill without doing any arithmetic of their own.

19. **The summary reconciles.** Every figure says where it is
    counted, and the shares add up to the figure above them.

## Running it

```
python3 scripts/run_demo.py
```

## The output

The whole book, first:

```
THE BILLS
  8 bills
  21,810.00 billed in all
  4,990.00 of that is accessorials (22.9% of the bill)

  1,550.00 more was billed than the agreed rates allow
  1,270.00 of that is on bills worth disputing
  280.00 of that is on bills whose difference is too small to argue over
  762.00 of the 1,270.00 is expected back, at a 60.0% recovery rate
  and the two add up to 1,550.00, which is all of it
  separately, 320.00 was billed on charges with no agreed rate, so that part of it cannot be checked -- it is not in the 1,550.00 above
  and 30.00 was charged below the agreed rates, which is not in the 1,550.00 above either -- the rate used is not the rate agreed
```

And then, one bill at a time. This is a bill where the carrier
charged for the free days:

```
THE BILL  FB-9001
  40ft container, electronics
  maersk, Shanghai to Felixstowe

THE CHARGES
  base freight                 2,400.00
  C-1  demurrage at destination
    kind                   demurrage
    units charged          5
    allowance              3 free and 1 of tolerance
    chargeable units       1
    charged                        450.00
    at the agreed rate              90.00
    over the agreed rate           360.00
    VERDICT      dispute
    WHY  the charge is 360.00 more than the agreed rate for 5 units charged, 3 free, 1 of tolerance, 1 chargeable unit allows, and it is worth disputing
    the rate here is 90.00 and the rest of the book is at 90.00
    that is within tolerance, so it is in step
  C-2  terminal handling
    kind                   port charges
    charged                        185.00
    at the agreed rate             185.00
    VERDICT      accept
    WHY  the charge is exactly what the agreed rate allows
    the rate here is 185.00 and the rest of the book is at 185.00
    that is within tolerance, so it is in step
  C-3  export documentation
    kind                   documentation
    charged                         75.00
    at the agreed rate              75.00
    VERDICT      accept
    WHY  the charge is exactly what the agreed rate allows
    the rate here is 75.00 and the rest of the book is at 75.00
    that is within tolerance, so it is in step

THE TOTAL
  billed                       3,110.00
  at the agreed rates          2,750.00
  over the agreed rates          360.00

VERDICT      dispute
WHY  the bill carries 1 charge that does not add up (demurrage at destination), and 216.00 is worth getting back

WHAT IT CAN GET BACK
  216.00 at a 60.0% recovery rate, and it is in the book's expected-back figure

WHAT TO DO
  query demurrage at destination, and ask for 216.00 back
```

And this is a bill with **two** findings -- a charge with no agreed
rate, and a fuel surcharge billed at a rate nobody else in the book
is paying:

```
THE BILL  FB-9005
  LCL shipment, machine parts
  oocl, Busan to Seattle

THE CHARGES
  base freight                   980.00
  C-1  equipment surcharge
    kind                   other
    charged                        320.00
    agreed rate               none agreed
    VERDICT      unexplained
    WHY  there is no agreed rate for this charge, so nothing can be checked against it
  C-2  export documentation
    kind                   documentation
    charged                         75.00
    at the agreed rate              75.00
    VERDICT      accept
    WHY  the charge is exactly what the agreed rate allows
    the rate here is 75.00 and the rest of the book is at 75.00
    that is within tolerance, so it is in step
  C-3  fuel surcharge, emergency rate
    kind                   fuel surcharge
    charged                        310.00
    at the agreed rate             310.00
    VERDICT      accept
    WHY  the charge is exactly what the agreed rate allows
    the rate here is 310.00 and the rest of the book is at 210.00
    that is more than the 20% tolerance, so it is out of step

THE TOTAL
  billed                       1,685.00
  at the agreed rates          1,685.00

VERDICT      review
WHY  320.00 of the bill is on charges with no agreed rate at all, so that part of it cannot be checked, and 1 charge is billed at a rate nobody else in the book is paying (fuel surcharge, emergency rate)

WHAT IT CAN GET BACK
  nothing to claim, but 320.00 of the bill cannot be checked at all

WHAT TO DO
  ask the carrier to explain the 320.00 of charges with no agreed rate
  ask why fuel surcharge, emergency rate is billed at a rate nobody else in the book is paying
```

## Using it

```python
from fba import Charge, ChargeKind, Policy, Shipment, book
from fba.report import render_report

policy = Policy(
    material_amount=200.0,   # a dispute has to be worth this to make
    recovery_rate=0.60,      # the share of a dispute the business expects to win
    rate_tolerance=0.20,     # how far a rate may drift before it is worth a look
)

shipments = (
    Shipment(
        reference="FB-9001",
        description="40ft container, electronics",
        carrier="maersk",
        route="Shanghai to Felixstowe",
        base_freight=2_400.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.DEMURRAGE,
                description="demurrage at destination",
                amount=450.0,
                units=5.0,
                agreed_rate=90.0,
                free_units=3.0,
                tolerance_units=1.0,
            ),
        ),
    ),
)

print(render_report(book(shipments, policy)))
```

## The verdicts

| verdict | what it means |
| --- | --- |
| `accept` | every charge on the bill is one the business agreed to pay |
| `dispute` | a charge does not add up, and the money is worth having back |
| `dispute_small` | a charge does not add up, but the difference is too small to argue over |
| `undercharged` | a charge is below the agreed rate, so the rate used is not the rate agreed |
| `unexplained` | the charge has no agreed rate, so nothing can be checked against it |
| `review` | the bill is worth a second look: a charge is out of step with the rest of the book, or the carrier has not explained it |
| `none` | there is nothing to judge |

## The tests

```
python3 -m pytest
```

Every rule above has a test that fails when the rule is broken.
`check_fba_regressions.py` proves it: it puts each defect back one
at a time and checks the suite goes red.

```
python3 check_fba_regressions.py
```

`check_fba_readme.py` checks that every block of output in this
README is what the demo actually prints.

```
python3 check_fba_readme.py
```
