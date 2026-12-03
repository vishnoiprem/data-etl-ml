# Payroll Ghost Employee Detector

A tool that reads a payroll run and the staff record behind it, works
out who is being paid who should not be, and says what the business
should do about each one.

Payroll is where a fraud running for years hides. Every other system
in the business pushes back against something that does not belong:
a claim that is too high, a delivery that never arrived, a purchase
order for a supplier who does not exist. Payroll does not. Payroll is
trusted. Every payment on a run looks authorised because the thing
that authorises it is the thing that made it. A leaver whose
termination was never processed is on the run, and the run says so,
and the money goes out, and nobody asks.

This tool reads the run and the staff record and says exactly who is
being paid who should not be, what each of them is worth, and what to
do about them.

## What it does

It takes a payroll run, the staff record, the bank accounts, the
timesheets and the business's own bandings, and for each employee on
the run it works out:

- whether they should be on the run at all
- whether each thing that is wrong with their payments can be put
  right, and whether the money comes back
- what the wrongness is worth
- what to do about it
- how bad it is, banded on the money at stake

It then writes a report a payroll reader can act on, and a block per
employee for whoever has to deal with that employee.

## The checks

**A leaver who is still on the run.** The termination was never
processed, so the run still has them and the money still goes out.

**A final payment.** The exception to the rule above, and the one that
matters most. When somebody leaves, the business owes them accrued
holiday, a final timesheet, and anything else outstanding. The payroll
marks that one payment as final. A payment marked final for a leaver is
legitimate, and charging for it would be claiming back money the
business owes the employee. This is the classic over-claim, and a tool
that does it is worse than no tool at all.

**Two employee records paid into one account.** The key is the
**account plus the period**, and only the payment types the business
counts as earnings. Both halves matter. Two employees on a joint
account are paid in different periods, so their payments sit in
different periods and are not a duplicate; and an expense reimbursement
is money the business owes back, not earnings, so two of them into one
account is two employees being reimbursed. An account the business
already knows is shared is not a finding either — the business has said
"we know this one".

**An account that is not the employee's.** The staff record says one
account, the payment went to another.

**Hours with nothing behind them.** An hourly or overtime payment with
no timesheet on file for that period. This is a different finding from
a salary ghost, and the two are kept apart: a salary ghost is somebody
who should not be on the payroll at all, while this is somebody who is
on the payroll, is being paid for hours, and has no timesheet to show
what the hours were. A salaried employee has no timesheet and is not
expected to have one.

**Hours that jumped.** More hours paid than the business queries, with
nobody having asked why.

**Pay above the band.** The role has a band, and the pay is above the
top of it.

## What the tool decides

**Whether a leaver's payment is a ghost.** Two things have to be true.
The run's **pay date** must be after the day they left — the pay date
is when the money goes out, and a run that was paid while somebody was
still here paid them while they were still here, whatever period it
was for. And the **period** the payment is for must start after they
left — a payment for the month somebody left in covers the days they
worked as well as the days they did not, so it is not a ghost payment.
The pay date of the run the payment belongs to is looked up, not the pay
date of the run under review: a book carries the earlier runs as well,
and a payment from one of those is judged against the day that run was
paid.

**How much a ghost is worth.** Only the money paid **after** the
termination. The payment that covers the days they worked is theirs
and is not counted.

**Whether a payment is recoverable or a query.** These are different
things and the report keeps them apart, because adding them together
would produce a number nobody could act on.

- **Recoverable** is money the business can get back: a payment to
  somebody who has left, a payment into an account that is not the
  employee's, hours paid for with no timesheet behind them.
- **A query only** is money that was earned but looks wrong: pay above
  the band for the role, hours that jumped. The work was done. The
  money does not come back, and saying it does would put the reader in
  front of a recovery they cannot make.

**That one piece of evidence is one finding.** A payment that is
already counted as recoverable is not also counted as a query. Both
groups price the same payment, so putting it in both would count the
same money twice — once as a recovery and once as a query — and the
reader would have two figures describing one payment.

**Whether a leave is a ghost.** An employee on a long-running leave is
on the payroll and is being paid, and the pay is right. A leave is not
a termination.

**How much a finding is worth.** The duplicate rule puts forward the
**smaller** of the two payments, not the whole of both. The money
that is actually at risk in a duplicate is the payment that should not
have been made; the other one is the employee's own pay and is not in
question.

**How bad it is.** The band is cut on the **money at stake** — the same
figure the row prints — not on a count of employees and not on a rate.
A run with one employee on it and one employee with a hundred thousand
dollars going to the wrong account is a critical run; a run with forty
employees on it and forty small queries is a low run. The band is
about the size of the problem.

## The output

The report from `python3 scripts/run_demo.py`:

```
PAYROLL GHOST EMPLOYEE EXPOSURE

  14 employees on the payroll run
  1 of them is paid after they left
  1 of them are worth a query
  9 of them are clean
  the worst of them is medium
  16,533.33 is what it costs to sort out the 4 employees whose pay should not have gone out
  13,333.33 is what the other payments on the 1 employee come to, and none of that money comes back
  the findings on the book are: 1 terminated_still_paid, 1 duplicate_account, 1 no_timesheet, 1 above_band, 1 wrong_account

WHAT NEEDS ATTENTION
  EMP-1240  13,333.33  medium  adjust the band  query only  above_band
  EMP-1317  6,000.00  low  confirm the account  recoverable  wrong_account
  EMP-1105  5,000.00  low  recover the money  recoverable  duplicate_account
  EMP-1042  4,333.33  low  recover the money  recoverable  terminated_still_paid
  EMP-1211  1,200.00  low  recover the money  recoverable  no_timesheet

WHAT TO DO
  EMP-1240
    Adjust the band.
      Julian Ashworth is paid 159,999.96 a year as a Principal Engineer, and the band for that role runs to 140,000.00. The pay is 19,999.96 a year above the top of the band.
      WHAT TO DO        Check whether Julian Ashworth's band should be raised, or whether the pay was set by mistake.
  EMP-1317
    Confirm the account.
      The staff record has Robert Kaminski's pay going to account 2210, and this payment went to account 7781. The money has gone to an account that is not this employee's.
      WHAT TO DO        Confirm the account with Robert Kaminski and recover 6,000.00 if it is not theirs.
  EMP-1105
    Recover the money.
      Samuel Adeyemi and Nadia Farouk are both paid into account 6634 in 2025-11. Two employee records are being paid out of one account, so one of them is being paid money that is not its own, or the same person is on the payroll twice.
      WHAT TO DO        Check which of the records on account 6634 is right, and recover 5,000.00 if it is a duplicate payment.
  EMP-1042
    Recover the money.
      Daniel Okafor left on 2025-02-14 and this payment for 2025-11 was made 2025-11-28, after that. The payroll is still paying an employee who does not work here any more.
      WHAT TO DO        Stop the payment, and take 4,333.33 back if it has already gone out.
  EMP-1211
    Recover the money.
      Grace Mwangi was paid 80.00 hours in 2025-11 and there is no timesheet on file for that period. The payment has nothing behind it.
      WHAT TO DO        Ask for the timesheet for 2025-11, and recover 1,200.00 if it does not exist.

WHAT THE FINDINGS MEAN
  terminated_still_paid        someone who has left the business is still on the payroll run
  duplicate_account            two employee records are paid into the same account in one period
  wrong_account                the money went to an account that is not the employee's
  no_timesheet                 hours were paid for and there is no timesheet behind them
  above_band                   the pay is above the band the business pays for the role
  hours_jump                   the hours jumped sharply and nobody asked why

WHAT THE SEVERITIES MEAN
  critical     a lot of money is going to the wrong people
  high         a meaningful amount is going to the wrong people
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

Each row in `WHAT NEEDS ATTENTION` says which kind of money it is,
`recoverable` or `query only`, so a reader who adds up the rows gets
the recovery total and the query total and not some third figure that
is neither.

And a block for each employee under the heading `THE EMPLOYEES`, so
whoever has to deal with one does not have to find it in the list. The
nine employees that come out clean are `EMP-1001`, `EMP-1078`,
`EMP-1106`, `EMP-1150`, `EMP-1151`, `EMP-1188`, `EMP-1290`, `EMP-1345`
and `EMP-1346`: on all of them nothing is wrong. `EMP-1078` left on
2025-10-31 and was paid a final payment for accrued holiday, which is
what a final payment is for. `EMP-1188` is on a long-running leave.
`EMP-1150` and `EMP-1151` are a couple on a joint account, paid in
different periods. `EMP-1345` and `EMP-1346` are on an account the
business already knows is shared.

```
  EMP-1042
    name            Daniel Okafor
    role            Warehouse Supervisor (B3)
    department      Warehouse
    status          terminated
    left on         2025-02-14
    findings        1
    recoverable      4,333.33
    worth querying   nothing to query
    verdict          recover the money
    finding            terminated_still_paid
      money        4,333.33
      treatment    recoverable, this money can come back
      Daniel Okafor left on 2025-02-14 and this payment for 2025-11 was made 2025-11-28, after that. The payroll is still paying an employee who does not work here any more.
      WHAT TO DO        Stop the payment, and take 4,333.33 back if it has already gone out.
```

## What the findings mean

The report's key, under the heading `WHAT THE FINDINGS MEAN`:

```
  terminated_still_paid        someone who has left the business is still on the payroll run
  duplicate_account            two employee records are paid into the same account in one period
  wrong_account                the money went to an account that is not the employee's
  no_timesheet                 hours were paid for and there is no timesheet behind them
  above_band                   the pay is above the band the business pays for the role
  hours_jump                   the hours jumped sharply and nobody asked why
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money is going to the wrong people
  high         a meaningful amount is going to the wrong people
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_pay_regressions.py   # prove the tests guard the defects
python3 check_pay_readme.py        # prove the README quotes the demo
```

`check_pay_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The settings

The business's own assumptions live in `Policy` — the values the
severity bands are cut at, the hours above which a jump is queried, the
payment types that count as earnings, and the date the review is being
made as at. They are facts about the business, not about the law, and
they are the numbers the report is written against.

## Using it

```python
from pay import Book, assess, render_report

book = Book(run=run, payments=payments, employees=employees, policy=policy)
assessments = assess(book)
print(render_report(assessments, book.policy))
```

## Layout

```
src/pay/model.py     the run, the staff record, the accounts, and the policy
src/pay/engine.py    the judgement: the findings, the money, the severity
src/pay/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
