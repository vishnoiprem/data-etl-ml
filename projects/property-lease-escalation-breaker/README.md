# Property Lease Escalation Breaker

Where the rent a landlord has invoiced and the rent a lease allows disagree, and what the difference is worth.

A business leases office and warehouse space. Every lease says how the rent
goes up: a fixed percentage a year, a fixed step amount, in line with an
inflation index, or on a "greater of X or the index" review. The landlord
raises the rent. Somebody in finance pays what is invoiced.

Over a multi-year lease the two drift apart, and they drift apart in more
than one direction. Sometimes the landlord applies an escalation the lease
does not permit, and the business has been overpaying for years. Sometimes
the landlord misses an escalation it was entitled to, and the business will
be caught out at the next review. Sometimes the schedule itself is wrong --
an index read for the wrong period, a rent-free period dated wrongly -- and
no amount of money fixes that, because the whole schedule is built on it.

This tool reads the leases and the invoices and says exactly where they
disagree, which way the disagreement runs, what it is worth, and what to do
about it.

## What it does

- Reads the leases: base rent, service charge, rent-free period, how the
  rent escalates, how often it is reviewed, and which index reading the
  lease names.
- Reads the invoices: what was actually billed, on which lease, for which
  month of the term, and whether it is base rent or service charge.
- Works out what the rent **should** be for every month of every lease,
  and compares it with what was invoiced.
- Keeps the two directions apart, because they are not the same thing and a
  reader who mixes them up does the wrong thing with the money.
- Says what each difference is worth, how many months of the term it covers,
  and what to do about it.
- Bands every lease by the money at stake, so the reader knows which lease
  to open first.

Standard library only at runtime. `pytest` is the one thing needed to run
the tests.

## The checks

Each of these is a rule the tool keeps, and each one was a defect that got
through while the tool was being built. Every one has a test that fails if
the defect comes back, and `check_lse_regressions.py` proves it.

**The rent-free period is not part of the escalation base.** A lease with
three free months from the first of January runs its first review on the
first of April the following year -- month sixteen, not month thirteen. A
schedule that counts the escalations from the start of the term puts a step
in three months early and overstates the rent every year after.

**The rent-free period is given once.** It is a concession on the rent, and
a schedule that discounts the rent for the free period *and* starts the
escalations from the discounted base has counted the concession twice. A
free month that has been invoiced at full rent is reported as a fault in
the schedule.

**The index reading is the one the lease names.** A lease that says "the
reading published on the review date" and a lease that says "the average of
the twelve months before the review" are asking for different numbers, and
so is a lease that says "the latest reading published on or before the
review". Using the wrong one moves every year of the schedule.

**The base the index is read against is the one at the start of the term.**
The starting rent was fixed on the index as it stood when the lease began.
A rent-free period is a concession on the rent; it does not reset the index
the lease was written against.

**A "greater of" lease pays the greater figure, and the tenant was still
entitled to argue for the lower one.** There is nothing to claim back --
the lease says the greater is payable and the landlord has charged the
greater -- but a tool that computed the greater and never showed the
alternative has thrown away the one thing the reader needed.

**The fixed figure on a greater-of lease is an annual figure.** Comparing a
yearly floor with a monthly rent makes the floor look twelve times too big
and turns a lease into a nonsense shortfall of hundreds of thousands.

**The service charge is a different thing from the rent.** The escalation
clauses nearly always apply to base rent only, and a service charge that
moves with the rent is not the lease. The two are never added together.

**The base rent is compared against the base rent that was invoiced.** A
month can carry an invoice of some other kind -- a service charge, a rate,
a one-off -- and no base rent invoice at all, because the landlord has not
got round to billing the rent for that month yet. Reading the rent for such
a month as zero would tell the tenant it owes rent it was never invoiced
for: the money is real, so the figure would be right, but the words would
not be. The landlord has not *charged less* than the lease allows; it has
not charged at all. So the two are kept apart -- a month where the rent was
invoiced and came out short is an `under_charged` finding, and a month
where the rent was never invoiced is a `not_billed` one -- and the money is
counted in the shortfall either way, because the tenant will owe it.

**A lease that has ended carries no money in either direction.** An
over-charge on a lease that has run out is not money the business can get
back, because there is nothing left to pay it against. A shortfall is not
money the business owes, because the landlord has no review left to ask for
it at. Either would be a figure on the book that no reader could act on.

**A month beyond the end date is not compared.** No rent is due for a month
that has not happened.

**A review that has not arrived is not late.** Whether a review is due is
decided against the date the review is done as at, which comes from the
policy rather than from the clock, so the same book gives the same answer
tomorrow as it does today.

**A review that nothing has been paid on is not a fault.** A review five
years out with no invoice against it is not a problem the business has
today, and raising it would bury the reviews that are.

**The last month of the term is still a month of rent.** A lease from the
first of July 2025 to the thirtieth of June 2026 runs for twelve months.
Counting the months that had *elapsed* rather than the months *in the
term* drops the last month of every lease, and lets the last invoice on
every lease go unchecked.

**A difference inside the tolerance is not a dispute.** Landlords and agents
round, and a difference of a few pounds is not worth a morning.

**The severity is cut on the money, not on the rate.** The escalation
percentage is the same three per cent on a lease worth two million and on
one worth twenty thousand, so a band cut on the rate says the same thing
about every lease on the book.

**The two money totals are never added into one.** An over-charge is money
the business can get back and an under-charge is money it owes. A reader
who saw a single net figure would not know which way the money was
running -- and the net figure can even come out negative, which would say
the landlord owes the business when the truth is the other way round. Each
total says how many leases it covers, because a total without a population
is a number the reader has to guess at.

**A sub-lease's over-charge goes to the head tenant.** The tenant is not
the head tenant and cannot usually claim against the head lease, so the
over-charge is found and reported but not claimed back.

## What the tool decides

For every lease it works out four things and prints them:

- **what the rent should be** for each month of the term, from the lease's
  own terms;
- **what was actually invoiced**, month by month;
- **where the two disagree**, and in which direction;
- **what to do about it** -- claim it back, plan for the shortfall, correct
  the schedule, take it up with the head tenant, agree the index reading,
  wait for the review, or accept it.

The directions it keeps apart are:

| Difference | What it means | What to do |
|---|---|---|
| `over_charged` | The landlord has charged more than the lease allows. | Claim it back. |
| `under_charged` | The landlord has charged less than the lease allows. | Plan for the shortfall before the lease ends. |
| `not_billed` | The landlord has not billed the base rent for that month at all. | Check the invoice has not been sent, and put the money into the plan. |
| `schedule_fault` | The schedule itself is built wrongly. | Get the schedule corrected in writing. |
| `greater_of_chosen` | The lease offered a choice and the landlord took the greater figure. Nothing to claim back. | Agree the index reading in writing. |

The severity is cut on the **money at stake**, which is the same figure the
lease prints, so the reader compares like with like:

| Severity | What it means |
|---|---|
| `critical` | A lot of money is behind this lease |
| `high` | A meaningful amount is behind this lease |
| `medium` | Worth working towards |
| `low` | Worth knowing, not worth the work |
| `none` | Nothing here is wrong |

## The output

Run it:

```
python3 scripts/run_demo.py
```

The demo book is ten leases: one that follows its lease exactly, one where
the landlord has applied a percentage the lease does not allow, one where
the landlord has missed two escalations it was entitled to, one "greater of"
lease, one that has already ended, one whose review date has not arrived,
one with a three-month rent-free period where the escalation has been run
from the start of the term, one where only the service charge differs, one
sub-lease, and one with a small difference inside the tolerance.

This is the output, word for word:

```
PROPERTY LEASE ESCALATION BREAKER

  11 leases reviewed
  4 of them are being over-charged
  2 of them have a shortfall the business owes
  0 of them have a schedule that is wrong
  1 of them have not reached their review date
  1 of them have ended
  2 of them are clean
  the worst of them is critical
  14,859.00 is what the landlords have over-charged across the 4 leases where it happened
  31,000.00 is what the business owes across the 2 leases where the landlord charged less than the lease allows or has not billed the rent at all
  the differences on the book are: 4 over_charged, 1 under_charged, 2 greater_of_chosen, 1 not_billed

WHAT NEEDS ATTENTION
  LS-2025-0093  16,000.00  critical  plan for the shortfall  not_billed
  LS-2021-0007  15,000.00  critical  plan for the shortfall  under_charged
  LS-2020-0034  11,184.00  high  claim it back  over_charged
  LS-2022-0043  1,875.00  medium  claim it back  over_charged
  LS-2023-0018  1,200.00  medium  claim it back  over_charged
  LS-2024-0079  600.00  low  take it up with the head tenant  over_charged
  LS-2018-0056  0.00  none  agree the index reading  greater_of_chosen

WHAT TO DO
  LS-2025-0093
    Plan for the shortfall.
      The landlord has not billed the base rent for 2 months of the term, from month 11 to month 12. The lease allows 8,000.00 a month for the rent and the landlord has not invoiced it. This is not an under-charge -- the landlord has not charged less than the lease allows, it has not charged at all yet -- but the money will be asked for, and the business will owe 16,000.00.
      WHAT TO DO        Check with the landlord that the base rent for those 2 months has not been sent, and put 16,000.00 into the plan for the lease.
  LS-2021-0007
    Plan for the shortfall.
      The base rent has been invoiced below what the lease allows in 24 months of the term, from month 13 to month 36. In month 13 the landlord invoiced 8,000.00 and the lease allows 8,416.67. The landlord has charged 15,000.00 less than the lease allows.
      WHAT TO DO        Plan for the 15,000.00 shortfall before the lease ends. If the landlord asks for it at the next review, the lease allows it.
  LS-2020-0034
    Claim it back.
      The base rent has been invoiced above what the lease allows in 24 months of the term, from month 13 to month 36. In month 13 the landlord invoiced 20,800.00 and the lease allows 20,500.00. The landlord has charged 11,184.00 more than the lease allows.
      WHAT TO DO        Put the 11,184.00 to the landlord and ask for it back in writing, showing the clause that sets the rent.
  LS-2022-0043
    Claim it back.
      The base rent has been invoiced above what the lease allows in 3 months of the term, from month 13 to month 15. In month 13 the landlord invoiced 13,125.00 and the lease allows 12,500.00. The landlord has charged 1,875.00 more than the lease allows.
      WHAT TO DO        Put the 1,875.00 to the landlord and ask for it back in writing, showing the clause that sets the rent.
  LS-2023-0018
    Claim it back.
      The service charge has been invoiced at 2,100.00 a month where the lease fixes it at 2,000.00, in 12 months of the term. The service charge is a fixed sum under this lease and does not move with the escalation, so the landlord has no clause to point at. The landlord has charged 1,200.00 more than the lease allows.
      WHAT TO DO        Ask the landlord for the 1,200.00 back. The service charge is a fixed sum and the escalation clause does not touch it.
  LS-2024-0079
    Take it up with the head tenant.
      The base rent has been invoiced above what the lease allows in 12 months of the term, from month 13 to month 24. In month 13 the landlord invoiced 5,200.00 and the lease allows 5,150.00. The landlord has charged 600.00 more than the lease allows.
      WHAT TO DO        Put the 600.00 to the landlord and ask for it back in writing, showing the clause that sets the rent.
  LS-2018-0056
    Agree the index reading.
      At the review on 2019-07-01 the lease makes the greater of the fixed figure and the index payable. The index gives 26,250.00 a month and the fixed figure gives 23,333.33 a month, and the landlord has charged the index figure, which is what the lease requires. There is nothing to claim back, but the tenant was entitled to argue for the lower figure if the review is disputed.
      The tenant was entitled to argue for 23,333.33.
      WHAT TO DO        Agree the index reading for 2019-07-01 with the landlord in writing, so that the review is not reopened on the next one.
      At the review on 2020-07-01 the lease makes the greater of the fixed figure and the index payable. The index gives 27,000.00 a month and the fixed figure gives 23,333.33 a month, and the landlord has charged the index figure, which is what the lease requires. There is nothing to claim back, but the tenant was entitled to argue for the lower figure if the review is disputed.
      The tenant was entitled to argue for 23,333.33.
      WHAT TO DO        Agree the index reading for 2020-07-01 with the landlord in writing, so that the review is not reopened on the next one.

WHAT THE DIFFERENCES MEAN
  over_charged                 the landlord has charged more than the lease allows
  under_charged                the landlord has charged less than the lease allows
  not_billed                   the landlord has not billed the base rent for that month
  schedule_fault               the schedule itself is built wrongly
  greater_of_chosen            the lease offered a choice and the landlord took the greater figure

WHAT THE SEVERITIES MEAN
  critical     a lot of money is behind this lease
  high         a meaningful amount is behind this lease
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong

THE LEASES

  LS-2025-0093
    landlord        Wexford Property Group
    property        Unit 7, Wexford Trade Park
    term            2025-01-01 to 2029-12-31
    base rent       96,000.00 a year
    service charge  12,000.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     1
    over-charged    0.00
    shortfall       16,000.00
    at stake        16,000.00
    verdict         plan for the shortfall
    difference         not_billed
    amount             16,000.00
    months             2
      The landlord has not billed the base rent for 2 months of the term, from month 11 to month 12. The lease allows 8,000.00 a month for the rent and the landlord has not invoiced it. This is not an under-charge -- the landlord has not charged less than the lease allows, it has not charged at all yet -- but the money will be asked for, and the business will owe 16,000.00.
      WHAT TO DO        Check with the landlord that the base rent for those 2 months has not been sent, and put 16,000.00 into the plan for the lease.

  LS-2021-0007
    landlord        Northgate Commercial
    property        Unit 11, Northgate Retail Park
    term            2021-04-01 to 2028-03-31
    base rent       96,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      fixed_amount
    differences     1
    over-charged    0.00
    shortfall       15,000.00
    at stake        15,000.00
    verdict         plan for the shortfall
    difference         under_charged
    amount             15,000.00
    months             24
      The base rent has been invoiced below what the lease allows in 24 months of the term, from month 13 to month 36. In month 13 the landlord invoiced 8,000.00 and the lease allows 8,416.67. The landlord has charged 15,000.00 less than the lease allows.
      WHAT TO DO        Plan for the 15,000.00 shortfall before the lease ends. If the landlord asks for it at the next review, the lease allows it.

  LS-2020-0034
    landlord        Marchmont Property Company
    property        Second Floor, Aldgate House
    term            2020-01-01 to 2029-12-31
    base rent       240,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      fixed_amount
    differences     1
    over-charged    11,184.00
    shortfall       0.00
    at stake        11,184.00
    verdict         claim it back
    difference         over_charged
    amount             11,184.00
    months             24
      The base rent has been invoiced above what the lease allows in 24 months of the term, from month 13 to month 36. In month 13 the landlord invoiced 20,800.00 and the lease allows 20,500.00. The landlord has charged 11,184.00 more than the lease allows.
      WHAT TO DO        Put the 11,184.00 to the landlord and ask for it back in writing, showing the clause that sets the rent.

  LS-2022-0043
    landlord        Silvermere Estates
    property        Unit 6, Silvermere Trading Park
    term            2022-01-01 to 2031-12-31
    base rent       150,000.00 a year
    service charge  0.00 a year
    rent free       3 months
    escalation      fixed_percent
    differences     1
    over-charged    1,875.00
    shortfall       0.00
    at stake        1,875.00
    verdict         claim it back
    difference         over_charged
    amount             1,875.00
    months             3
      The base rent has been invoiced above what the lease allows in 3 months of the term, from month 13 to month 15. In month 13 the landlord invoiced 13,125.00 and the lease allows 12,500.00. The landlord has charged 1,875.00 more than the lease allows.
      WHAT TO DO        Put the 1,875.00 to the landlord and ask for it back in writing, showing the clause that sets the rent.

  LS-2023-0018
    landlord        Ashford Land Company
    property        Unit 2, Ashford Works
    term            2023-07-01 to 2030-06-30
    base rent       210,000.00 a year
    service charge  24,000.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     1
    over-charged    1,200.00
    shortfall       0.00
    at stake        1,200.00
    verdict         claim it back
    difference         over_charged
    amount             1,200.00
    months             12
      The service charge has been invoiced at 2,100.00 a month where the lease fixes it at 2,000.00, in 12 months of the term. The service charge is a fixed sum under this lease and does not move with the escalation, so the landlord has no clause to point at. The landlord has charged 1,200.00 more than the lease allows.
      WHAT TO DO        Ask the landlord for the 1,200.00 back. The service charge is a fixed sum and the escalation clause does not touch it.

  LS-2024-0079
    landlord        Kestrel Holdings
    property        Unit 9, Kestrel House (sub-let)
    term            2024-01-01 to 2029-12-31
    base rent       60,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     1
    over-charged    600.00
    shortfall       0.00
    at stake        600.00
    verdict         take it up with the head tenant
    difference         over_charged
    amount             600.00
    months             12
      The base rent has been invoiced above what the lease allows in 12 months of the term, from month 13 to month 24. In month 13 the landlord invoiced 5,200.00 and the lease allows 5,150.00. The landlord has charged 600.00 more than the lease allows.
      WHAT TO DO        Put the 600.00 to the landlord and ask for it back in writing, showing the clause that sets the rent.

  LS-2016-0021
    landlord        Cranmoor Investments
    property        Warehouse 8, Cranmoor Estate
    term            2016-01-01 to 2025-12-31
    base rent       180,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     0
    over-charged    0.00
    shortfall       0.00
    at stake        0.00
    verdict         the lease has ended
    difference         none

  LS-2018-0056
    landlord        Halcyon Estates
    property        Floor 3, Halcyon Court
    term            2018-07-01 to 2027-06-30
    base rent       300,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      greater_of
    differences     2
    over-charged    0.00
    shortfall       0.00
    at stake        0.00
    verdict         agree the index reading
    difference         greater_of_chosen
      At the review on 2019-07-01 the lease makes the greater of the fixed figure and the index payable. The index gives 26,250.00 a month and the fixed figure gives 23,333.33 a month, and the landlord has charged the index figure, which is what the lease requires. There is nothing to claim back, but the tenant was entitled to argue for the lower figure if the review is disputed.
      The tenant was entitled to argue for 23,333.33 a month.
      WHAT TO DO        Agree the index reading for 2019-07-01 with the landlord in writing, so that the review is not reopened on the next one.
    difference         greater_of_chosen
      At the review on 2020-07-01 the lease makes the greater of the fixed figure and the index payable. The index gives 27,000.00 a month and the fixed figure gives 23,333.33 a month, and the landlord has charged the index figure, which is what the lease requires. There is nothing to claim back, but the tenant was entitled to argue for the lower figure if the review is disputed.
      The tenant was entitled to argue for 23,333.33 a month.
      WHAT TO DO        Agree the index reading for 2020-07-01 with the landlord in writing, so that the review is not reopened on the next one.

  LS-2019-0012
    landlord        Ridgeway Estates
    property        Unit 4, Fairhaven Business Park
    term            2019-01-01 to 2028-12-31
    base rent       120,000.00 a year
    service charge  18,000.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     0
    over-charged    0.00
    shortfall       0.00
    at stake        0.00
    verdict         accept it
    difference         none

  LS-2023-0061
    landlord        Bellamy Property Group
    property        Unit 5, Bellamy Wharf
    term            2023-01-01 to 2028-12-31
    base rent       48,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     0
    over-charged    0.00
    shortfall       0.00
    at stake        0.00
    verdict         accept it
    difference         none

  LS-2026-0090
    landlord        Westbrook Estates
    property        Suite 12, Westbrook Park
    term            2026-03-01 to 2033-02-28
    base rent       72,000.00 a year
    service charge  0.00 a year
    rent free       0 months
    escalation      fixed_percent
    differences     0
    over-charged    0.00
    shortfall       0.00
    at stake        0.00
    verdict         wait for the review
    difference         none
```

## What the differences mean

The report explains every kind of difference it finds, in the reader's
words rather than in the code's:

- `over_charged` -- the landlord has charged more than the lease allows.
  This is money the business can get back.
- `under_charged` -- the landlord has charged less than the lease allows.
  This is money the business owes, or will owe at the next review.
- `not_billed` -- the landlord has not billed the base rent for that month
  at all. The month carries some other invoice, so it is on the book, but
  there is no rent invoice on it. This is money the business owes and has
  not been asked for yet -- the same money as an under-charge, but not the
  same thing, and the report says which it is.
- `schedule_fault` -- the schedule itself is built wrongly. The money on
  the lease is a consequence of that, and the schedule is what has to be
  put right.
- `greater_of_chosen` -- the lease offered the tenant a choice between two
  figures and the landlord took the greater one. Nothing to claim back, but
  the report still says what the lower figure was, because that is what the
  tenant was entitled to argue for.

## What the severities mean

The severity is cut on the money at stake -- the over-charge that can be
claimed back and the shortfall that is owed -- and never on a rate. The
escalation percentage is the same three per cent on a lease worth two
million and on one worth twenty thousand, so a band cut on the rate says
the same thing about every lease on the book.

- `critical` -- a lot of money is behind this lease. Open it today.
- `high` -- a meaningful amount is behind this lease. Open it this week.
- `medium` -- worth working towards.
- `low` -- worth knowing, not worth the work.
- `none` -- nothing here is wrong.

## Running it

```
python3 -m pytest -p no:cacheprovider     # the tests
python3 scripts/run_demo.py                # the demo
python3 check_lse_regressions.py           # the defects are guarded
python3 check_lse_readme.py                # the README quotes the demo
```

`check_lse_regressions.py` applies each of the 22 defects back to a copy of
the source, one at a time, and runs the single test that is supposed to
notice it. The build is not done until it prints:

```
every defect found while building this is guarded by a test (22 of 22)
```

`check_lse_readme.py` runs the demo and checks that this README quotes its
output word for word, so the figures above cannot drift away from what the
tool actually prints.

## The shape of it

```
src/lse/model.py     the inputs (Lease, Invoice, IndexReading, Policy) and the outputs
src/lse/engine.py    the judgement: what the rent should be and where it disagrees
src/lse/report.py    what the reader sees
scripts/run_demo.py  the book of ten leases the demo reports on
tests/               93 tests
check_lse_regressions.py
check_lse_readme.py
```

Nothing in the engine reads the clock. The date the review is done as at
comes from the `Policy`, so the same book gives the same answer tomorrow as
it does today.
