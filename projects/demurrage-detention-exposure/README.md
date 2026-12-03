# Demurrage and detention exposure

A container that sits in a terminal too long is charged **demurrage** by
the terminal. A container that sits with the customer too long is
charged **detention** by the carrier. Both escalate by the day, both
arrive as a surprise, and together they are one of the largest
unplanned costs in the import business.

This tool reads a book of those charges and says what each one is really
worth, what to do about it, and what is still going to be charged if
nothing is done.

## What it does

You give it the charges on the bill, the tariffs the business is
charged under, and the policy the business runs on. It gives back:

- **what each charge should be** at the tariff, and **how much the
  carrier has billed over**
- **which days were not chargeable at all** -- days inside the free
  time, or days when the container was not there to be charged for
- **what to do** about each line: pay it, contest it, or get the
  container out
- **what is still running**, and what another week of it would cost
- **whether the bill can still be charged back** to the other party

## The rules it applies

**Demurrage is about the terminal. Detention is about the customer.** A
container that was in the terminal on Monday was demurraged on Monday;
it cannot also be detained on Monday, because it was not out with the
customer yet. A bill that does both is charging twice for the same
day, and that is the commonest error in this whole area.

**The free time comes off the start.** Every container type gets some
days before anything is charged. A container held for three days
against seven free days has not started accruing anything. The free
days are consumed first, and what is left is what can be charged.

**The days the container was not there come off the end.** A container
that came out of the terminal on the fifth cannot be demurraged for the
twentieth. A container that was still inside on the tenth cannot be
detained for the tenth.

**The tariff escalates.** The first days are cheap, then the rate steps
up, and the last days are punishing. The bands are counted from the
first chargeable day, so a band that starts at day six applies to the
sixth chargeable day and not to the sixth day of the window.

**Some charges are capped.** A cap is what stops a container that has
been abandoned from running up an unbounded bill.

**A bill running too long cannot be charged back.** Once the bill is
past the window the business allows for charging it to the other party,
that option is gone, and the business carries it.

## What the tool decides

| the question | the answer |
|---|---|
| How much should this charge be? | the tariff, band by band, over the chargeable days only |
| How much has the carrier billed over? | the difference between the two |
| Were the days chargeable? | only if they were inside the free time *and* the container was there |
| Is this worth contesting? | when the overcharge is bigger than the cost of contesting it |
| What is the most urgent thing here? | a container that has not gone back |
| What will it cost if nothing is done? | another week at the escalated tariff |

Two things the tool refuses to do:

- It will not say a charge is right when the days are wrong. The money
  and the days are two separate questions, and a bill can get one
  right and the other wrong. It says so when it happens.
- It will not hide an overcharge behind "get the container out".
  Getting the container out stops the charge growing; it does not
  recover a penny of what has already been billed. Where a charge is
  both running and overbilled, the tool tells the reader to do both.

## The output

```
THE BOOK OF DEMURRAGE AND DETENTION CHARGES
Read as at 2026-03-31

The carrier has billed 12,945.00. The tariff allows 8,725.00, so 4,220.00 has been billed over. 4,220.00 of that is worth contesting. 450.00 more is about to be charged, because a container that has not gone back keeps costing money.

WHAT THE BOOK LOOKS LIKE
    charges on the bill  6
    billed               12,945.00
    should be            8,725.00
    billed over          4,220.00
    billed under         0.00
    worth contesting     4,220.00
    still running        450.00
    wrong days billed    6
    worst severity       medium

WHAT IS STILL RUNNING
    DMTU-6610904  450.00 more if it runs a week  detention  (50.00 a day from tomorrow)

WHAT TO CONTEST
    DMTU-4471820  825.00 over  demurrage
    DMTU-4471820  750.00 over  detention
    DMTU-6610904  700.00 over  detention
    DMTU-3388217  720.00 over  demurrage
    DMTU-7781053  1,225.00 over  detention

WHAT IS BILLED FOR THE WRONG DAYS
    DMTU-4471820  demurrage  6 days billed, 1 chargeable
    DMTU-4471820  detention  16 days billed, 9 chargeable
    DMTU-6610904  detention  7 days billed, 0 chargeable
    DMTU-3388217  demurrage  3 days billed, 0 chargeable
    DMTU-2205419  demurrage  15 days billed, 10 chargeable
    DMTU-7781053  detention  52 days billed, 45 chargeable

THE CHARGES
DMTU-4471820  demurrage for 900.00, from 2026-03-14 to 2026-03-19
    the customer could not unload until the rail siding was free
    It is a 40 foot dry box, and the charge is for the account of the consignee.
    The tariff allows 5 free days, then 75.00 a day, then 150.00 a day from day 6, then 225.00 a day from day 11.
    The carrier has billed 6 days. 1 day is actually chargeable, so the charge should be 75.00.
    That is 825.00 too much.
    Contest it. The carrier has billed 825.00 more than the tariff allows.

    reference         DMTU-4471820
    charge            demurrage
    container         a 40 foot dry box
    liable party      the consignee
    free days         5
    billed days       6
    chargeable days   1
    billed amount     900.00
    correct amount    75.00
    overcharge        825.00
    charge back ended no
    still running     no
    running amount    0.00
    next day cost     0.00
    weekly exposure   0.00
    severity          medium
    resolution        Contest it

DMTU-4471820  detention for 1,400.00, from 2026-03-12 to 2026-03-27
    the customer could not unload until the rail siding was free
    It is a 40 foot dry box, and the charge is for the account of the consignee.
    The tariff allows 7 free days, then 50.00 a day, then 100.00 a day from day 6, then 175.00 a day from day 11.
    The carrier has billed 16 days. 9 days are actually chargeable, so the charge should be 650.00.
    That is 750.00 too much.
    Contest it. The carrier has billed 750.00 more than the tariff allows.

    reference         DMTU-4471820
    charge            detention
    container         a 40 foot dry box
    liable party      the consignee
    free days         7
    billed days       16
    chargeable days   9
    billed amount     1,400.00
    correct amount    650.00
    overcharge        750.00
    charge back ended no
    still running     no
    running amount    0.00
    next day cost     0.00
    weekly exposure   0.00
    severity          medium
    resolution        Contest it

DMTU-6610904  detention for 700.00, from 2026-03-25 to 2026-03-31
    still sitting with the customer, nobody has turned up for it
    It is a 40 foot dry box, and the charge is for the account of the shipper.
    The tariff allows 7 free days, then 50.00 a day, then 100.00 a day from day 6, then 175.00 a day from day 11.
    The carrier has billed 7 days. 0 days are actually chargeable, so the charge should be 0.00.
    That is 700.00 too much.
    The container has not gone back, so the charge is still running. The carrier has billed 700.00 so far, of which the tariff allows 0.00. The next day will cost 50.00, and another week would cost 450.00 more, because the tariff escalates the longer it runs.
    Get the container out, and contest the 700.00 already billed. The charge is still running, and getting the container out stops it growing but does not recover what has been billed.

    reference         DMTU-6610904
    charge            detention
    container         a 40 foot dry box
    liable party      the shipper
    free days         7
    billed days       7
    chargeable days   0
    billed amount     700.00
    correct amount    0.00
    overcharge        700.00
    charge back ended no
    still running     yes
    running amount    450.00
    next day cost     50.00
    weekly exposure   450.00
    severity          medium
    resolution        Get the container out

DMTU-3388217  demurrage for 720.00, from 2026-02-24 to 2026-02-26
    a reefer that sat in the terminal until the plug was available
    It is a 40 foot reefer, and the charge is for the account of the consignee.
    The tariff allows 4 free days, then 120.00 a day, then 240.00 a day from day 5.
    The carrier has billed 3 days. 0 days are actually chargeable, so the charge should be 0.00.
    That is 720.00 too much.
    The bill runs past the 30 days the business allows for charging this back, so it cannot be charged to the consignee.
    Contest it. The carrier has billed 720.00 more than the tariff allows.

    reference         DMTU-3388217
    charge            demurrage
    container         a 40 foot reefer
    liable party      the consignee
    free days         4
    billed days       3
    chargeable days   0
    billed amount     720.00
    correct amount    0.00
    overcharge        720.00
    charge back ended yes
    still running     no
    running amount    0.00
    next day cost     0.00
    weekly exposure   0.00
    severity          medium
    resolution        Contest it

DMTU-2205419  demurrage for 1,125.00, from 2026-03-10 to 2026-03-24
    picked up and dropped straight back, the paperwork was wrong
    It is a 40 foot dry box, and the charge is for the account of the shipper.
    The tariff allows 5 free days, then 75.00 a day, then 150.00 a day from day 6, then 225.00 a day from day 11.
    The carrier has billed 15 days. 10 days are actually chargeable, so the charge should be 1,125.00.
    The money is right, but the days are not. The carrier has billed 15 days when the tariff allows only 10 days, and the two happen to come to the same figure.
    Pay it, but query the days. The money is right, and the carrier has billed more days than the tariff allows, so the next bill will not be.

    reference         DMTU-2205419
    charge            demurrage
    container         a 40 foot dry box
    liable party      the shipper
    free days         5
    billed days       15
    chargeable days   10
    billed amount     1,125.00
    correct amount    1,125.00
    overcharge        0.00
    charge back ended no
    still running     no
    running amount    0.00
    next day cost     0.00
    weekly exposure   0.00
    severity          none
    resolution        Pay it

DMTU-7781053  detention for 8,100.00, from 2026-01-05 to 2026-02-25
    an old one, and the bill is a long way past the notice
    It is a 40 foot dry box, and the charge is for the account of the consignee.
    The tariff allows 7 free days, then 50.00 a day, then 100.00 a day from day 6, then 175.00 a day from day 11.
    The carrier has billed 52 days. 45 days are actually chargeable, so the charge should be 6,875.00.
    That is 1,225.00 too much.
    The bill runs past the 30 days the business allows for charging this back, so it cannot be charged to the consignee.
    Contest it. The carrier has billed 1,225.00 more than the tariff allows.

    reference         DMTU-7781053
    charge            detention
    container         a 40 foot dry box
    liable party      the consignee
    free days         7
    billed days       52
    chargeable days   45
    billed amount     8,100.00
    correct amount    6,875.00
    overcharge        1,225.00
    charge back ended yes
    still running     no
    running amount    0.00
    next day cost     0.00
    weekly exposure   0.00
    severity          medium
    resolution        Contest it

WHAT THE RESOLUTIONS MEAN

  Get the container out
      The charge is still running. The container has not gone back, so
      every day it stays costs more than the day before. This outranks
      everything else on the bill. Where the charge is also overbilled,
      both things have to be done: getting the container out stops the
      charge growing, and contesting recovers what has already been
      billed. Neither action does the other's job.

  Contest it
      The carrier has billed more than the tariff allows, and the money
      is big enough to be worth arguing about.

  Pay it
      The charge is right, or the difference is too small to be worth
      the cost of arguing about it.

  Do not pay
      The charge cannot arise under the tariff.

  Nothing to do
      The charge is settled, or it does not apply to this business.

WHAT THE SEVERITIES MEAN

The severity is cut on the money that can still be saved. A charge that
is still running is worth its next day's rate as well, because that is
what is at stake in getting the container moved.

  critical
      More than the critical value is at stake. These have to be worked
      first.

  high
      More than the high value is at stake.

  medium
      More than the medium value is at stake.

  low
      Some money is at stake. It is worth having, and it is not worth
      urgent work.

  none
      Nothing is at stake.
```

## What the resolutions mean

**Get the container out.** The charge is still running. The container
has not gone back, so every day it stays costs more than the day
before. This outranks everything else on the bill. Where the charge is
also overbilled, both things have to be done: getting the container
out stops the charge growing, and contesting recovers what has already
been billed. Neither action does the other's job.

**Contest it.** The carrier has billed more than the tariff allows, and
the money is big enough to be worth arguing about.

**Pay it.** The charge is right, or the difference is too small to be
worth the cost of arguing about it.

**Do not pay.** The charge cannot arise under the tariff.

**Nothing to do.** The charge is settled, or it does not apply to this
business.

## What the severities mean

The severity is cut on the money that can still be saved. A charge that
is still running is worth its next week's cost as well, because that is
what is at stake in getting the container moved.

**critical.** More than the critical value is at stake. These have to be
worked first.

**high.** More than the high value is at stake.

**medium.** More than the medium value is at stake.

**low.** Some money is at stake. It is worth having, and it is not
worth urgent work.

**none.** Nothing is at stake.

## Running it

```
python3 scripts/run_demo.py
```

## Using it

```python
from datetime import date

from dmt import Charge, ChargeKind, Container, ContainerType, Party
from dmt import Policy, Tariff, TariffBand, TariffTable, assess, render_report

tariffs = TariffTable(
    tariffs={
        (ChargeKind.DEMURRAGE, ContainerType.DRY_40): Tariff(
            kind=ChargeKind.DEMURRAGE,
            container_type=ContainerType.DRY_40,
            free_days=5,
            bands=(
                TariffBand(from_day=1, per_day=75.0),
                TariffBand(from_day=6, per_day=150.0),
            ),
        ),
    },
)

policy = Policy(
    as_at=date(2026, 3, 31),
    charge_back_days=30,
    contest_threshold=500.0,
    critical_value=5_000.0,
    high_value=2_000.0,
    medium_value=500.0,
    contest_cost=150.0,
)

container = Container(
    reference="DMTU-4471820",
    container_type=ContainerType.DRY_40,
    released_on=date(2026, 3, 12),
    picked_up_on=date(2026, 3, 19),
    returned_on=date(2026, 3, 27),
    liable_party=Party.CONSIGNEE,
    note="the customer could not unload until the rail siding was free",
)

charge = Charge(
    container=container,
    kind=ChargeKind.DEMURRAGE,
    from_day=date(2026, 3, 14),
    to_day=date(2026, 3, 19),
    billed_days=6,
    billed_amount=900.0,
    note="demurrage for the days it waited for a slot",
)

assessments = assess((charge,), tariffs, policy)
print(render_report(assessments, policy, tariffs))
```

## Checks

```
make check
```

- `make test` runs the tests.
- `make regressions` breaks each rule on purpose and checks that a test
  notices. A test that cannot fail on the broken code is not guarding
  anything.
- `make readme` checks that this file quotes the tool's own output,
  character for character.
