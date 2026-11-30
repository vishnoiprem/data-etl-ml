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
WHAT THE ACCOUNT COST
```

### Where the money went

```text
WHERE THE MONEY WENT
```

### The same activity on different terms

```text
THE SAME ACTIVITY ON DIFFERENT TERMS
```

### The balance the account needs

```text
THE BALANCE THE ACCOUNT NEEDS
```

## Reading the result

The number to act on is the **net cost per year**. On the demo, the
Business Current account costs 1,891.19 a year net of interest, and
Business Premium on the same activity costs 392.58 a year more.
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
  72 tests across the model, the engine and the reports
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

Every defect found while building this was reverted one at a time and
the suite was run against it, to check the tests could actually fail on
the broken code. A test that cannot fail is not guarding anything.
