# SSO Access Revocation Auditor

A tool that reads the HR leaver list and the identity provider's access
records, and says exactly who still has access they should not have.

When somebody leaves a company their access to email, payroll, cloud
consoles, code repositories, customer databases and finance systems has
to be turned off. Most companies have a process for it. The process
fails in a small number of recognisable ways, and every one of them
leaves a live account belonging to somebody who no longer works here.

A live account belonging to a leaver is a breach waiting to happen. What
it is worth depends on two things: what the account could reach, and
whether anybody actually used it. An account that was used the day
after the leaver left is not an exposure any more. It is an incident
that has already happened, and it is priced differently.

## What it does

It takes the leaver list, the employee records, the accounts and the
access records, together with the business's own assumptions, and for
each row it works out:

- which accounts should have been closed and were not
- which were closed too late, and by how many days
- whether the access was actually used after the last working day
- what the still-open access is expected to cost
- what an incident on a used account costs to deal with
- what to do about each one

It then writes a report an IT or security reader can act on, and a
block per row for whoever has to deal with that row.

## The checks

**The revocation clock.** It starts on the **last working day**, and
the account should be closed by the last working day plus the
business's own service level allowance. An account still live after
that is an exception. The days late are measured from the deadline,
not from the last working day, so "one day late" means one day past
the deadline and not two.

**The payroll cutoff.** A separate and later deadline, and it applies
**only to a leaver who was in a finance role**. Somebody in finance
has to stay off the systems until the payroll run has gone, because the
payroll run is what would pay them. A leaver who had nothing to do
with payroll has no payroll deadline at all, and giving them one would
let a live account sit quietly for two more days for no reason.

**The payroll cutoff applies whether the account was closed or not.**
This is the part that is easy to get wrong, because the account being
closed hides the failure. For a finance leaver the payroll cutoff is
the deadline that governs, and it governs in both directions: an
account that was **still live** past the cutoff is a payroll breach,
and an account that was **closed after** the cutoff is the same
payroll breach, because it was live when the payroll went. What went
wrong is the same thing either way, and the days are counted from the
cutoff in both cases.

Only one of the two is reported. An account closed two days after the
cutoff was late against the cutoff *and* late against the service
level, but those are one failure measured against two dates, and
saying both would count it twice and send the reader looking for two
things when there was only one.

An account closed **inside** the cutoff is not a payroll breach. The
finance leaver was entitled to keep it until then, so closing it
inside the cutoff is late against the ordinary service level and
nothing more.

**Contractors.** A contractor's account is meant to lapse by itself at
the end of the contract. One that is still live afterwards has not
lapsed, and that is a different exception from a permanent employee's
account that nobody closed. The rule fires on contractors and not on
anybody else, even where the two have identical account timelines.

**The access events.** An event on the last working day is the person
doing their job on their last day, and it is not a breach. Only an
event **after** the last working day counts. An event on an account
that was closed afterwards still counts: closing the account later does
not undo the use.

**The shared accounts.** A shared or generic account with nobody's
name on it is an ownership problem, not a leaver problem. It has no
owner, so there is no leaver whose leaving could have closed it, and
it is given a row of its own rather than being filed under whoever
happens to be on the leaver list.

**The personal route.** An account that was closed but still has a
personal email on it is not fully closed. The account cannot be used,
but a password reset still lands on an address the company cannot take
away. That is a different exception from a still-open account, and it
is not worth the same money.

## What the tool decides

**Whether the row is an exception at all.** A leaver whose accounts are
all closed and in time is not an exception, and carries no money.

**Whether it is an exposure or an incident.** An exposure is an account
that is still live and has not been used: a breach waiting to happen. An
incident is an account that was actually used after the last working
day: something that has already happened, and which costs a response
rather than a risk.

**What it costs.** The still-open accounts are priced at what they
could reach: a privileged or admin account is worth the privileged
band, a standard one the standard band. An incident is priced at the
cost of the response. A leftover personal reset route is priced at the
cost of clearing it, which is much smaller, because clearing it is a
much smaller job than closing an account that is still live.

Where the HR leaver list and the account records disagree, the tool
takes the safer reading. If the leaver list says the person held
privileged access, the account is priced at the privileged band even
if the account record calls it standard, because the cost of being
wrong is a breach. The same goes for a finance role: if either record
says finance, the payroll deadline applies.

**One incident, one set of money.** An account that was used is the
incident, and it is not also charged as an open exposure. Any *other*
account on the same leaver that is still live and was not used is
still an exposure, and is charged for it.

**What a payroll breach on a closed account is worth.** Nothing, in
money. The access is already off, so there is no exposure left to
price, and the same goes for an ordinary late revocation. What is left
to do is find out what the payroll run did while the account was still
open, and that is not the same job as turning off an account that is
still live.

That also decides the verdict. A payroll breach on an account that is
still live is told to close it; a payroll breach on an account that has
already been closed is told to look into it. Telling a reader to
disable an account that is already disabled would send them away from
the thing that does need doing.

**How much a row is worth worrying about.** The band is cut on the
**money at stake**, not on the number of accounts and not on the
number of findings. Counting accounts is the tempting thing to do and
it is wrong: a leaver with six read-only accounts and a leaver with one
admin account both come out as "six" and "one", and they are not
remotely the same size of problem. Only the money can tell the reader
which row to open first.

## The output

The report from `python3 scripts/run_demo.py`:

```
SSO ACCESS REVOCATION AUDIT

  12 rows on the book, 11 of them leavers
  10 of them still have access they should not have
  2 of them used that access after they left
  2 of them are clean
  the worst of them is critical
  104,000.00 is what the still-open accounts on the 10 flagged rows are expected to cost
  50,000.00 is what it costs to deal with the 2 incidents on the same rows
  1,500.00 is what it costs to clear the personal reset routes
  155,500.00 is what the whole book costs
  the exceptions on the book are: 3 still_open, 3 payroll_cutoff_breach, 4 late_revocation, 1 contract_not_lapsed, 1 personal_email_on_file, 1 orphan_shared_account

WHAT NEEDS ATTENTION
  EMP-1077  65,000.00  critical  disable the account  still_open, incident
  EMP-1455  40,000.00  high  disable the account  still_open
  EMP-1203  25,000.00  high  look into it  late_revocation, incident
  EMP-1120  6,000.00  medium  disable the account  late_revocation, payroll_cutoff_breach
  EMP-1188  6,000.00  medium  disable the account  contract_not_lapsed
  EMP-1402  6,000.00  medium  disable the account  late_revocation, payroll_cutoff_breach
  svc-finance-inbox  6,000.00  medium  give it an owner  orphan_shared_account
  EMP-1256  1,500.00  low  clear the personal route  personal_email_on_file
  EMP-1311  0.00  none  look into it  late_revocation
  EMP-1502  0.00  none  look into it  payroll_cutoff_breach

WHAT TO DO
  EMP-1077  Tomas Beck
    Disable the account.
      Tomas Beck's cloud console account acc-tomas-cloud is still live. The last working day was 2026-10-28 and the account should have been closed by 2026-10-29. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the cloud console account acc-tomas-cloud and end any live session on it.
      Tomas Beck's code repository account acc-tomas-repo is still live. The last working day was 2026-10-28 and the account should have been closed by 2026-10-29. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the code repository account acc-tomas-repo and end any live session on it.
      The account was used after the last working day, so this is an incident and not only an exposure.
      WHAT TO DO        Look at what was done on the account after it should have been closed, and report it as an incident.
  EMP-1455  Henrik Lund
    Disable the account.
      Henrik Lund's infrastructure console account acc-henrik-infra is still live. The last working day was 2026-11-18 and the account should have been closed by 2026-11-19. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the infrastructure console account acc-henrik-infra and end any live session on it.
  EMP-1203  Sara Lindqvist
    Look into it.
      The customer database account acc-sara-crm was closed on 2026-11-09, 6 days after it should have been closed. Sara Lindqvist's last working day was 2026-11-02, and the business allows 24 hours for it to be turned off. For those 6 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-sara-crm in those 6 days, and write the reason the account was not closed on time.
      The account was used after the last working day, so this is an incident and not only an exposure.
      WHAT TO DO        Look at what was done on the account after it should have been closed, and report it as an incident.
  EMP-1120  Priya Raman
    Disable the account.
      Priya Raman was in a finance role, so the account had to be closed before the payroll run on 2026-11-07. The payroll account acc-priya-payroll is still live and was live through the run, 23 days past the cutoff. A leaver who can still reach the payroll system after the run is a different case from an ordinary late revocation.
      WHAT TO DO        Check the payroll runs since 2026-11-07 for anything paid out through acc-priya-payroll, and close the account.
      The email account acc-priya-email was closed on 2026-11-06, 1 days after it should have been closed. Priya Raman's last working day was 2026-11-04, and the business allows 24 hours for it to be turned off. For those 1 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-priya-email in those 1 days, and write the reason the account was not closed on time.
  EMP-1188  Alex Ferreira
    Disable the account.
      Alex Ferreira was a contractor, so the code repository account acc-alex-repo should have lapsed when the contract ended on 2026-09-30. It was still live 61 days later. A contractor's account is meant to expire on its own; one that does not is a contract that has run on without anybody deciding it had.
      WHAT TO DO        Close the code repository account acc-alex-repo and set the contract end date on it so that it lapses by itself next time.
  EMP-1402  Rosa Delgado
    Disable the account.
      The email account acc-rosa-email was closed on 2026-11-12, 1 days after it should have been closed. Rosa Delgado's last working day was 2026-11-10, and the business allows 24 hours for it to be turned off. For those 1 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-rosa-email in those 1 days, and write the reason the account was not closed on time.
      Rosa Delgado was in a finance role, so the account had to be closed before the payroll run on 2026-11-13. The payroll account acc-rosa-payroll is still live and was live through the run, 17 days past the cutoff. A leaver who can still reach the payroll system after the run is a different case from an ordinary late revocation.
      WHAT TO DO        Check the payroll runs since 2026-11-13 for anything paid out through acc-rosa-payroll, and close the account.
  svc-finance-inbox  the shared email account
    Give it an owner.
      The email account svc-finance-inbox is a shared account and it is still live. It has no employee on it, so nobody is accountable for it and it will not be closed when anybody leaves. This is an ownership problem rather than a leaver problem, and it is listed separately for that reason.
      WHAT TO DO        Put a named owner on svc-finance-inbox, or close it and replace it with a named account for whoever does the work.
  EMP-1256  Ben Achterberg
    Clear the personal route.
      The remote access account acc-ben-vpn is closed, but it still has ben.achterberg@fastmail.com on file as the recovery address, and the second factor goes to email. Closing the account stops the account being used, but it does not stop a password reset being sent to a personal address the company cannot take away.
      WHAT TO DO        Remove ben.achterberg@fastmail.com from acc-ben-vpn, replace the recovery address with a company one, and rotate the credentials on the account.
  EMP-1311  Yuki Tanaka
    Look into it.
      The marketing platform account acc-yuki-marketing was closed on 2026-11-29, 1 days after it should have been closed. Yuki Tanaka's last working day was 2026-11-27, and the business allows 24 hours for it to be turned off. For those 1 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-yuki-marketing in those 1 days, and write the reason the account was not closed on time.
  EMP-1502  Owen Marsh
    Look into it.
      Owen Marsh was in a finance role, so the account had to be closed before the payroll run on 2026-11-17. The payroll account acc-owen-payroll was closed on 2026-11-19, 2 days after the run, so it was live when the payroll went. A leaver who can still reach the payroll system after the run is a different case from an ordinary late revocation.
      WHAT TO DO        Check the payroll runs between 2026-11-17 and 2026-11-19 for anything paid out through acc-owen-payroll, and write the reason the account was not closed before the run.

WHAT THE EXCEPTIONS MEAN
  still_open                   the account should have been closed and never was
  late_revocation              the account was closed, but after the deadline
  payroll_cutoff_breach        a finance leaver's account was live past the payroll run
  personal_email_on_file       the account is closed but a personal reset route is left on it
  orphan_shared_account        a shared account with nobody's name on it
  contract_not_lapsed          a contractor's account should have lapsed and did not

WHAT THE SEVERITIES MEAN
  critical     a lot of money is behind this row
  high         a meaningful amount is behind this row
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong

THE ROWS

  EMP-1077  Tomas Beck
    role            Platform engineer
    department      Engineering
    system role     privileged
    last working day 2026-10-28
    left as         resignation
    exceptions      2
    used after left yes
    open exposure   40,000.00
    incident cost   25,000.00
    personal route  0.00
    at stake        65,000.00
    verdict         disable the account
    exception         still_open
      Tomas Beck's cloud console account acc-tomas-cloud is still live. The last working day was 2026-10-28 and the account should have been closed by 2026-10-29. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the cloud console account acc-tomas-cloud and end any live session on it.
    exception         still_open
      Tomas Beck's code repository account acc-tomas-repo is still live. The last working day was 2026-10-28 and the account should have been closed by 2026-10-29. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the code repository account acc-tomas-repo and end any live session on it.

  EMP-1455  Henrik Lund
    role            Infrastructure lead
    department      Engineering
    system role     privileged
    last working day 2026-11-18
    left as         resignation
    exceptions      1
    used after left no
    open exposure   40,000.00
    incident cost   0.00
    personal route  0.00
    at stake        40,000.00
    verdict         disable the account
    exception         still_open
      Henrik Lund's infrastructure console account acc-henrik-infra is still live. The last working day was 2026-11-18 and the account should have been closed by 2026-11-19. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the infrastructure console account acc-henrik-infra and end any live session on it.

  EMP-1203  Sara Lindqvist
    role            Customer support lead
    department      Customer support
    system role     standard
    last working day 2026-11-02
    left as         resignation
    exceptions      1
    used after left yes
    open exposure   0.00
    incident cost   25,000.00
    personal route  0.00
    at stake        25,000.00
    verdict         look into it
    exception         late_revocation
      The customer database account acc-sara-crm was closed on 2026-11-09, 6 days after it should have been closed. Sara Lindqvist's last working day was 2026-11-02, and the business allows 24 hours for it to be turned off. For those 6 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-sara-crm in those 6 days, and write the reason the account was not closed on time.

  EMP-1120  Priya Raman
    role            Payroll analyst
    department      Finance
    system role     finance
    last working day 2026-11-04
    left as         redundancy
    exceptions      2
    used after left no
    open exposure   6,000.00
    incident cost   0.00
    personal route  0.00
    at stake        6,000.00
    verdict         disable the account
    exception         payroll_cutoff_breach
      Priya Raman was in a finance role, so the account had to be closed before the payroll run on 2026-11-07. The payroll account acc-priya-payroll is still live and was live through the run, 23 days past the cutoff. A leaver who can still reach the payroll system after the run is a different case from an ordinary late revocation.
      WHAT TO DO        Check the payroll runs since 2026-11-07 for anything paid out through acc-priya-payroll, and close the account.
    exception         late_revocation
      The email account acc-priya-email was closed on 2026-11-06, 1 days after it should have been closed. Priya Raman's last working day was 2026-11-04, and the business allows 24 hours for it to be turned off. For those 1 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-priya-email in those 1 days, and write the reason the account was not closed on time.

  EMP-1188  Alex Ferreira
    role            Data contractor
    department      Engineering
    system role     standard
    last working day 2026-09-30
    left as         end_of_contract
    exceptions      1
    used after left no
    open exposure   6,000.00
    incident cost   0.00
    personal route  0.00
    at stake        6,000.00
    verdict         disable the account
    exception         contract_not_lapsed
      Alex Ferreira was a contractor, so the code repository account acc-alex-repo should have lapsed when the contract ended on 2026-09-30. It was still live 61 days later. A contractor's account is meant to expire on its own; one that does not is a contract that has run on without anybody deciding it had.
      WHAT TO DO        Close the code repository account acc-alex-repo and set the contract end date on it so that it lapses by itself next time.

  EMP-1402  Rosa Delgado
    role            Procurement officer
    department      Operations
    system role     standard
    last working day 2026-11-10
    left as         resignation
    exceptions      2
    used after left no
    open exposure   6,000.00
    incident cost   0.00
    personal route  0.00
    at stake        6,000.00
    verdict         disable the account
    exception         late_revocation
      The email account acc-rosa-email was closed on 2026-11-12, 1 days after it should have been closed. Rosa Delgado's last working day was 2026-11-10, and the business allows 24 hours for it to be turned off. For those 1 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-rosa-email in those 1 days, and write the reason the account was not closed on time.
    exception         payroll_cutoff_breach
      Rosa Delgado was in a finance role, so the account had to be closed before the payroll run on 2026-11-13. The payroll account acc-rosa-payroll is still live and was live through the run, 17 days past the cutoff. A leaver who can still reach the payroll system after the run is a different case from an ordinary late revocation.
      WHAT TO DO        Check the payroll runs since 2026-11-13 for anything paid out through acc-rosa-payroll, and close the account.

  svc-finance-inbox  the shared email account
    system          email
    privilege       finance
    exceptions      1
    used after left no
    open exposure   6,000.00
    incident cost   0.00
    personal route  0.00
    at stake        6,000.00
    verdict         give it an owner
    exception         orphan_shared_account
      The email account svc-finance-inbox is a shared account and it is still live. It has no employee on it, so nobody is accountable for it and it will not be closed when anybody leaves. This is an ownership problem rather than a leaver problem, and it is listed separately for that reason.
      WHAT TO DO        Put a named owner on svc-finance-inbox, or close it and replace it with a named account for whoever does the work.

  EMP-1256  Ben Achterberg
    role            Sales engineer
    department      Sales
    system role     standard
    last working day 2026-11-21
    left as         resignation
    exceptions      1
    used after left no
    open exposure   0.00
    incident cost   0.00
    personal route  1,500.00
    at stake        1,500.00
    verdict         clear the personal route
    exception         personal_email_on_file
      The remote access account acc-ben-vpn is closed, but it still has ben.achterberg@fastmail.com on file as the recovery address, and the second factor goes to email. Closing the account stops the account being used, but it does not stop a password reset being sent to a personal address the company cannot take away.
      WHAT TO DO        Remove ben.achterberg@fastmail.com from acc-ben-vpn, replace the recovery address with a company one, and rotate the credentials on the account.

  EMP-1041  Nadia Oyelaran
    role            Office manager
    department      Operations
    system role     standard
    last working day 2026-11-20
    left as         resignation
    exceptions      0
    used after left no
    open exposure   0.00
    incident cost   0.00
    personal route  0.00
    at stake        0.00
    verdict         nothing to do
    exception         none

  EMP-1311  Yuki Tanaka
    role            Coordinator
    department      Marketing
    system role     standard
    last working day 2026-11-27
    left as         resignation
    exceptions      1
    used after left no
    open exposure   0.00
    incident cost   0.00
    personal route  0.00
    at stake        0.00
    verdict         look into it
    exception         late_revocation
      The marketing platform account acc-yuki-marketing was closed on 2026-11-29, 1 days after it should have been closed. Yuki Tanaka's last working day was 2026-11-27, and the business allows 24 hours for it to be turned off. For those 1 days the account was still usable by somebody who had left.
      WHAT TO DO        Check what was done on acc-yuki-marketing in those 1 days, and write the reason the account was not closed on time.

  EMP-1340  Marcus Obi
    role            Support analyst
    department      Customer support
    system role     standard
    last working day 2026-09-30
    left as         resignation
    exceptions      0
    used after left no
    open exposure   0.00
    incident cost   0.00
    personal route  0.00
    at stake        0.00
    verdict         nothing to do
    exception         none

  EMP-1502  Owen Marsh
    role            Financial controller
    department      Finance
    system role     finance
    last working day 2026-11-14
    left as         resignation
    exceptions      1
    used after left no
    open exposure   0.00
    incident cost   0.00
    personal route  0.00
    at stake        0.00
    verdict         look into it
    exception         payroll_cutoff_breach
      Owen Marsh was in a finance role, so the account had to be closed before the payroll run on 2026-11-17. The payroll account acc-owen-payroll was closed on 2026-11-19, 2 days after the run, so it was live when the payroll went. A leaver who can still reach the payroll system after the run is a different case from an ordinary late revocation.
      WHAT TO DO        Check the payroll runs between 2026-11-17 and 2026-11-19 for anything paid out through acc-owen-payroll, and write the reason the account was not closed before the run.
```

And a block for each row under the heading `THE ROWS`, so whoever has
to deal with one does not have to find it in the list. The rows that
come out clean are `EMP-1041` and `EMP-1340`: on both every account was
closed and in time, and there is nothing at stake at all.

```
  EMP-1077  Tomas Beck
    role            Platform engineer
    department      Engineering
    system role     privileged
    last working day 2026-10-28
    left as         resignation
    exceptions      2
    used after left yes
    open exposure   40,000.00
    incident cost   25,000.00
    personal route  0.00
    at stake        65,000.00
    verdict         disable the account
    exception         still_open
      Tomas Beck's cloud console account acc-tomas-cloud is still live. The last working day was 2026-10-28 and the account should have been closed by 2026-10-29. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the cloud console account acc-tomas-cloud and end any live session on it.
    exception         still_open
      Tomas Beck's code repository account acc-tomas-repo is still live. The last working day was 2026-10-28 and the account should have been closed by 2026-10-29. It is a privileged account, so while it is live somebody can reach what it can reach.
      WHAT TO DO        Disable the code repository account acc-tomas-repo and end any live session on it.
```

## What the exceptions mean

The report's key, under the heading `WHAT THE EXCEPTIONS MEAN`:

```
WHAT THE EXCEPTIONS MEAN
  still_open                   the account should have been closed and never was
  late_revocation              the account was closed, but after the deadline
  payroll_cutoff_breach        a finance leaver's account was live past the payroll run
  personal_email_on_file       the account is closed but a personal reset route is left on it
  orphan_shared_account        a shared account with nobody's name on it
  contract_not_lapsed          a contractor's account should have lapsed and did not
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
WHAT THE SEVERITIES MEAN
  critical     a lot of money is behind this row
  high         a meaningful amount is behind this row
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_sso_regressions.py   # prove the tests guard the defects
python3 check_sso_readme.py        # prove the README quotes the demo
```

`check_sso_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

## The settings

The business's own assumptions live in `Policy` — the revocation
service level, the payroll cutoff, what a privileged and a standard
open account are worth, what an incident response costs, what clearing
a personal reset route costs, and the values the severity bands are cut
at. They are facts about the business, not about the law, and they are
the numbers the report is written against.

The review is done `as_at` a date the business sets, so the report does
not change from one day to the next just because the clock moved.

## Using it

```python
from sso import Book, assess, render_report

book = Book(leavers=leavers, employees=employees, accounts=accounts,
            events=events, policy=policy)
rows = assess(book)
print(render_report(rows, book.policy))
```

## Layout

```
src/sso/model.py     the leavers, the accounts, the events, and the policy
src/sso/engine.py    the judgement: the exceptions, the costs, the verdict
src/sso/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
