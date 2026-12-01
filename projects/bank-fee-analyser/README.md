# Bank Fee and Interest Analyser

Most merchants have never worked out what their bank account really
costs them. The monthly fee is visible on the statement, but the
per-transaction charge, the percentage on card turnover, the fee for
falling below the minimum balance, and the interest being paid on the
balance are all there too, and they only tell their story when they are
added up and put against the balance the merchant is actually keeping.

This tool reads a statement and the bank's terms, and works out the one
number that matters: **what the account costs a year, net of the
interest it earns**. It also works out the balance at which the account
breaks even, and what the same activity would cost on different terms.

It is the sort of thing a bookkeeper or a merchant banker would do by
hand with a spreadsheet, done once and then done every quarter.

## What it does

- **Reads the statement.** Every line is a transaction with a date, an
  amount, a kind and, where the statement gives one, a running balance.
- **Charges the fees the bank's own rules produce.** Monthly fees,
  per-transaction fees, percentage fees with their floors and caps,
  and the fee for going below the minimum balance.
- **Counts the interest the balance earns**, with a free allowance and
  a higher rate above a tier threshold.
- **Scales the result to a year**, because a quarter's cost is not the
  number a merchant compares against an alternative.
- **Finds the breakeven balance** — the balance at which the interest
  exactly covers the fees.
- **Costs the same activity on other terms**, so switching accounts or
  restructuring can be priced before it is decided.
- **Renders four reports** a merchant can read.

## The rules it follows

These are the rules the banks use, and they are the rules the whole
analysis hangs on.

**Turnover.** Money moving between the merchant's own accounts is not
the business trading, so a transfer is not turnover. Neither is a fee,
interest, or a chargeback — a chargeback is a reversal of a sale the
merchant already made, not new trade. Counting any of them would put
the account in a tier it does not belong in and charge a per-transaction
fee on money that came back.

**Monthly fees** are charged once per calendar month the period
touches. A statement from 1 September to 30 November covers three
monthly fees, even though it is ninety days and not three of thirty.

**Percentage fees** apply to the turnover only, and are held between
their floor and their cap.

**The minimum balance** is charged per breach, not per transaction. A
bank charges for the breach, not for every transaction that happens
while the balance is under the minimum. Twenty transactions below the
minimum is one breach that lasted a while, and the merchant pays for
it once.

**The interest is paid on slices of the balance**, not on the balance
as a whole. The free allowance earns nothing, the balance between the
allowance and the tier threshold earns the standard rate, and the
balance above the threshold earns the tier rate. A merchant with
20,000 above a 5,000 allowance and a 50,000 threshold earns the
standard rate on 15,000 and nothing on the rest.

**The interest on the statement belongs to the account that paid it.**
The credit for interest on a statement is the bank's own figure, and
it is the figure the analysis uses for the account the statement came
from. But it is *that account's* interest. When the same activity is
costed on different terms — a bigger free allowance, a better tier
rate — the interest has to be worked out again under the new terms.
Carrying the statement's credit across unchanged makes two accounts
with different interest terms report exactly the same interest, and
the comparison between them collapses into a comparison of the fees
alone.

That is not a hypothetical. It was a defect in this project: the two
accounts on the demo both reported 46.88 of interest, one after the
other, and the reader was invited to compare them. The premium account
has a free allowance twice the size, and on the balance this merchant
actually keeps, it earns **42.81** against the current account's
46.88 — it earns *less*, because a bigger allowance means less of the
balance is earning anything at all.

**The average balance** is weighted by the days each balance was held.
Where the statement gives a running balance, that is the bank's own
figure and it is used as it stands. Where it does not, the balance is
reconstructed from the opening balance and the transactions, and each
reconstructed balance counts for the number of days between its
transaction and the next one — the last one counting to the end of
the period. Weighting by the days since the *first* transaction would
count the early days again for every transaction and leave the whole
tail of the period out of the average: a merchant whose money landed
in the first week of a quarter would be told their average balance was
the balance they held that week and nothing else.

**The breakeven balance** cannot simply be divided out, because both
the rate that applies and the amount that earns it depend on the
balance. The balance is searched for instead, and the answer is the
one where the interest exactly covers the fees.

## Install and run

```bash
pip install -r requirements.txt
make test
make demo
```

The demo builds a quarter of a trading merchant's statement — thirteen
weeks of receipts, standing payments, a VAT bill and an insurance bill
— and analyses it under two different account terms.

## The demo output

### What the account cost

```text
==============================================================================
  WHAT THE ACCOUNT COST
==============================================================================

  Business Current
  01 Sep 2026 to 30 Nov 2026   (90 days)

  THE NUMBERS
  ----------------------------------------------------------------------------
  Money in                              1,077,396.88
  Money out                             1,078,635.00
  Interest earned                              46.88
  Fees paid                                   513.20

  NET COST OVER THE PERIOD                    466.32
  NET COST PER YEAR                         1,891.19

  Average balance                          44,726.77
  Lowest balance                            1,150.00
  Closing balance                          32,046.88
  Cost per transaction                          6.34
  Effective cost rate                          4.23%

  Tier 0, on 81 transaction(s).

  THE VERDICT
  ----------------------------------------------------------------------------
    This account costs 1,891.19 a year, net of interest.
    card turnover is the largest fee at 350.00, which is 68.20% of everything paid.
```

### Where the money went

```text
==============================================================================
  WHERE THE MONEY WENT
==============================================================================

  FEE                                   AMOUNT     SHARE    COUNT
  ----------------------------------------------------------------------------
  card turnover                         350.00    68.20%
  account maintenance                   135.00    26.31%
  per transaction                        16.20     3.16%       81
  below minimum balance                  12.00     2.34%        1

  TOTAL                                 513.20

  WITHOUT THE FEES
  ----------------------------------------------------------------------------
  The interest alone would have earned 46.88 over the period.
  The fees took 513.20, so the account cost 466.32 net.
    The fees are worth more than the interest, so the account is costing money.
```

### The same activity on different terms

```text
==============================================================================
  THE SAME ACTIVITY ON DIFFERENT TERMS
==============================================================================

  ACCOUNT                           FEES      INTEREST      NET A YEAR
  ----------------------------------------------------------------------------
  Business Current                513.20         46.88        1,891.19
  Business Premium                610.00         42.81        2,300.26

  THE VERDICT
  ----------------------------------------------------------------------------
    Moving to Business Premium would cost 409.07 a year more.
```

### The balance the account needs

```text
==============================================================================
  THE BALANCE THE ACCOUNT NEEDS
==============================================================================

    At 142,815.56 the interest earned would exactly cover
    the fees. Above that, the account pays for itself.

  Average balance held                     44,726.77
  Balance needed                          142,815.56

    The average balance is 98,088.78 short of the balance the
    account needs. Holding that much more would cover the fees.
```

## Reading the result

The number to act on is the **net cost per year**. On the demo, the
Business Current account costs 1,891.19 a year net of interest, and
Business Premium on the same activity costs 409.07 a year more.
The card turnover fee is two thirds of everything paid, and the
breakeven balance of 142,815.56 is far above the balance the merchant
actually keeps — so on these terms the account is not paying for
itself, and the merchant is paying for the privilege of the balance
they hold.

The reports are built so they cannot contradict each other: if one
section says the account pays for itself, no other section can say it
is costing money. There is a test for that.

## Layout

```
src/bankfees/
  model.py     the statement, the fees and the bank's terms
  engine.py    reading the statement and charging the fees
  report.py    the four reports
scripts/
  run_demo.py  the scenario and the demo
tests/
  89 tests across the model, the engine and the reports
```

## Tests

```bash
make test
```

The suite pins down each of the bank's rules, because a fee charged
wrongly is a number the merchant acts on. It also checks the shape of
the reports: no trailing whitespace, every line ending in a newline,
money written with separators and two decimals, and no report saying
two different things at once.

### The regression checker

`check_bankfees_regressions.py` is the part that matters. It puts each
of the 26 defects found while building this project back into the
source, one at a time, and checks that the test suite notices. A defect
the suite still passes is not guarded by anything.

```
26 of 26 defects are guarded by a test
every defect found while building this is guarded by a test
```

Three of those passed silently on the first run. Each was a test that
checked a report *contained* a figure rather than checked the figure
was in the right column: the report could leave the interest column
blank and the test would still pass. The fix was always the fixture —
the tests now read the columns out of the rendered rows at their fixed
positions — never the assertion.

### The README checker

`check_bankfees_readme.py` checks that every block of output in this
file is what the demo actually prints — character for character, on
normalised whitespace, because the report pads its table cells and
markdown cannot be relied on to keep trailing spaces. A README that
shows made-up output is worse than one that shows nothing.
