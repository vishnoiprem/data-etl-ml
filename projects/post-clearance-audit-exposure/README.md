# Post-Clearance Audit Exposure

Which import entries are exposed to a post-clearance audit, what an
audit would find on them, and which ones are worth looking at yourself
before the authority does.

## What it does

An import entry is released by the authority at the moment it is filed.
Nothing happens then. The authority comes back months or years later
and re-assesses the entry from the records -- not from what was
declared -- and charges a penalty on what it finds.

The business can do the same re-assessment itself, before the
authority asks. That is the whole point of this tool: the penalty the
authority charges is many times the cost of finding the problem
yourself, so a business that looks first pays far less.

This tool takes a book of import entries and says:

- which entries the authority **can still look at**,
- what an audit would **find** on each one,
- what it would **cost** if the authority looked and found it,
- what it would cost to **look first** instead,
- whether **looking first is cheaper than waiting**,
- and which entries should be **opened first**.

It does not talk to the authority and it does not file anything. It
reads the entries the business already has and tells it what is wrong
with them.

## The checks

| the check | what it catches |
|---|---|
| the value declared was too low | duty is owed on the entry |
| the value declared was too high | duty was paid that was not owed |
| a preference was claimed without the right to it | the rate is wrong on the entry |
| the entry was filed as part of a split | the declaration was split to get under a threshold |
| the entry is out of time | the authority cannot look at it any more |
| the entry has already been audited | the matter is settled |

**An entry out of time is not a problem.** The authority cannot
re-assess an entry that is out of the audit window, so nothing on it
is exposed and no duty is owed on it. Reporting it as money at risk
would send the business to work on an entry nobody can touch.

**An overstatement is money owed back, not money owed on top.** The
authority does not charge a penalty on money it gives back. The tool
says the money is recoverable, and that it only comes back if it is
claimed.

**A first-sale valuation is not the price paid.** The value on such an
entry is not what the goods sold for, so the gap between the two
values is not a gap in the duty.

## What the tool decides

1. **Which entries are exposed.** Each of the checks above produces a
   risk, and each risk says what is wrong and what to do about it.
2. **What the exposure is.** The penalty the authority would charge,
   multiplied by the chance that it looks. The penalty on a shortfall
   is a share of the money owed; the penalty on a preference claimed
   without the right to it, or on a split shipment, is a flat share of
   the duty, because the way the entry was made is itself the wrong.
3. **What looking first saves.** The penalty, less the chance that the
   authority would have looked anyway.
4. **Whether looking first is cheaper than waiting.** The penalty
   avoided against the cost of looking. Both are certain figures, so
   they can be compared. The exposure is *not* the yardstick: it is
   the penalty weighted by the chance of an audit, and comparing it
   against a certain cost would answer "wait" almost every time.
5. **How much is actually at stake.** An entry that is out of time, or
   that has already been audited, carries no exposure at all, however
   large it is.
6. **How urgent each entry is.** Severity follows the money at stake
   rather than the size of the entry. A big entry with a small error
   is not a critical entry.
7. **Which entries to open first.** Ranked by severity, and the
   figure on each row is the money at stake, so the row reconciles
   with the headline.

## The output

```
POST-CLEARANCE AUDIT EXPOSURE

  14 entries in the book
  6 of them are exposed to an audit
  5 of them are worth auditing before the authority does
  the worst of them is high
  6,178.00 is at risk if the authority audits the exposed entries and finds the errors
  26,080.00 is what it would cost to audit those entries first

WHAT NEEDS ATTENTION
  CE-2023-0114  3,000.00  high  audit it yourself  value_understated
  CE-2024-0412  2,050.00  high  audit it yourself  value_understated, preference_not_entitled
  CE-2024-0207  600.00  medium  audit it yourself  preference_not_entitled
  CE-2024-0388  450.00  low  audit it yourself  split_shipment
  CE-2025-0201  60.00  low  audit it yourself  split_shipment
  CE-2025-0033  18.00  low  wait  value_understated
  CE-2018-0391  0.00  low  wait  out_of_window
  CE-2019-0288  0.00  low  wait  out_of_window
  CE-2022-0166  0.00  low  wait  already_audited
  CE-2023-0452  0.00  low  wait  value_overstated

WHAT TO DO
  CE-2023-0114
    Re-assess this entry and pay the 60,000.00 of duty that is owed, before the authority asks for it.
  CE-2024-0412
    Re-assess this entry and pay the 22,000.00 of duty that is owed, before the authority asks for it.
    Withdraw the preferential claim on this entry and pay the duty that is owed at the standard rate, before the authority re-assesses it.
  CE-2024-0207
    Withdraw the preferential claim on this entry and pay the duty that is owed at the standard rate, before the authority re-assesses it.
  CE-2024-0388
    Combine this entry with the others in the split and re-file it as one declaration, before the authority looks.
  CE-2025-0201
    Combine this entry with the others in the split and re-file it as one declaration, before the authority looks.
  CE-2025-0033
    Re-assess this entry and pay the 360.00 of duty that is owed, before the authority asks for it.
  CE-2018-0391
    Leave this entry alone. It is out of time, so the authority cannot re-assess it and there is nothing to do on it.
  CE-2019-0288
    Leave this entry alone. It is out of time, so the authority cannot re-assess it and there is nothing to do on it.
  CE-2022-0166
    Close this entry. It has already been audited, so there is nothing left to do on it.
  CE-2023-0452
    Claim back the 16,000.00 of duty paid above what was owed on this entry, by claiming the difference on the CE-2023-0452 declaration.

WHAT THE RISKS MEAN
  value_understated            the value declared was too low, so duty is owed
  value_overstated             the value declared was too high, so duty is owed back
  preference_not_entitled      the entry claimed a preference it did not have
  split_shipment               the entry was split to get under a threshold
  already_audited              the authority has already audited this entry
  out_of_window                the entry is out of time and cannot be re-assessed

WHAT THE SEVERITIES MEAN
  critical     a lot of duty is behind this entry
  high         a meaningful amount is behind this entry
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

```
THE ENTRIES

  CE-2023-0114
    released on       2023-04-18
    duty paid         120,000.00
    days remaining    137
    at risk           3,000.00
    duty owed         60,000.00
    to look yourself  9,600.00
    penalty avoided   27,000.00
    verdict           audit it yourself
    risk                value_understated
      The value on this entry was understated. The authority works out the duty from 1,800,000.00, not the 1,200,000.00 that was declared, so 60,000.00 of duty is owed on top of the 120,000.00 that was paid. The authority can look at this entry for another 137 days.
      WHAT TO DO        Re-assess this entry and pay the 60,000.00 of duty that is owed, before the authority asks for it.

  CE-2024-0412
    released on       2024-07-11
    duty paid         95,000.00
    days remaining    587
    at risk           2,050.00
    duty owed         22,000.00
    to look yourself  7,600.00
    penalty avoided   18,450.00
    verdict           audit it yourself
    risk                value_understated
      The value on this entry was understated. The authority works out the duty from 1,350,000.00, not the 1,100,000.00 that was declared, so 22,000.00 of duty is owed on top of the 95,000.00 that was paid. The authority can look at this entry for another 587 days.
      WHAT TO DO        Re-assess this entry and pay the 22,000.00 of duty that is owed, before the authority asks for it.
    risk                preference_not_entitled
      This entry claimed a preferential rate it was not entitled to. The authority can look at this entry for another 587 days. If it finds the claim wrong it charges a penalty of 9,500.00 on top of the duty.
      WHAT TO DO        Withdraw the preferential claim on this entry and pay the duty that is owed at the standard rate, before the authority re-assesses it.

  CE-2024-0207
    released on       2024-02-09
    duty paid         60,000.00
    days remaining    434
    at risk           600.00
    to look yourself  4,800.00
    penalty avoided   5,400.00
    verdict           audit it yourself
    risk                preference_not_entitled
      This entry claimed a preferential rate it was not entitled to. The authority can look at this entry for another 434 days. If it finds the claim wrong it charges a penalty of 6,000.00 on top of the duty.
      WHAT TO DO        Withdraw the preferential claim on this entry and pay the duty that is owed at the standard rate, before the authority re-assesses it.

  CE-2024-0388
    released on       2024-09-30
    duty paid         45,000.00
    days remaining    668
    at risk           450.00
    to look yourself  3,600.00
    penalty avoided   4,050.00
    verdict           audit it yourself
    risk                split_shipment
      This entry was filed as part of a split shipment, which is how a declaration is split to get under a threshold. If the authority treats it as one shipment it charges a penalty of 4,500.00 on top of the duty.
      WHAT TO DO        Combine this entry with the others in the split and re-file it as one declaration, before the authority looks.

  CE-2025-0201
    released on       2025-05-19
    duty paid         6,000.00
    days remaining    899
    at risk           60.00
    to look yourself  480.00
    penalty avoided   540.00
    verdict           audit it yourself
    risk                split_shipment
      This entry was filed as part of a split shipment, which is how a declaration is split to get under a threshold. If the authority treats it as one shipment it charges a penalty of 600.00 on top of the duty.
      WHAT TO DO        Combine this entry with the others in the split and re-file it as one declaration, before the authority looks.

  CE-2025-0033
    released on       2025-01-22
    duty paid         9,000.00
    days remaining    782
    at risk           18.00
    duty owed         360.00
    to look yourself  720.00
    penalty avoided   162.00
    verdict           wait
    risk                value_understated
      The value on this entry was understated. The authority works out the duty from 104,000.00, not the 100,000.00 that was declared, so 360.00 of duty is owed on top of the 9,000.00 that was paid. The authority can look at this entry for another 782 days.
      WHAT TO DO        Re-assess this entry and pay the 360.00 of duty that is owed, before the authority asks for it.

  CE-2018-0391
    released on       2018-05-06
    duty paid         145,000.00
    days remaining    -1671
    at risk           0.00
    risk                out_of_window
      The entry fell out of the audit window 1671 days ago. The authority can no longer re-assess it, so nothing on it is exposed.
      WHAT TO DO        Leave this entry alone. It is out of time, so the authority cannot re-assess it and there is nothing to do on it.

  CE-2019-0288
    released on       2019-03-14
    duty paid         210,000.00
    days remaining    -1359
    at risk           0.00
    risk                out_of_window
      The entry fell out of the audit window 1359 days ago. The authority can no longer re-assess it, so nothing on it is exposed.
      WHAT TO DO        Leave this entry alone. It is out of time, so the authority cannot re-assess it and there is nothing to do on it.

  CE-2022-0166
    released on       2022-06-08
    duty paid         74,000.00
    days remaining    -177
    at risk           0.00
    risk                already_audited
      The authority has already audited this entry. Whatever it found has been settled, so there is nothing left to be exposed on it.
      WHAT TO DO        Close this entry. It has already been audited, so there is nothing left to do on it.

  CE-2023-0452
    released on       2023-07-21
    duty paid         88,000.00
    days remaining    231
    at risk           0.00
    duty recoverable  16,000.00
    risk                value_overstated
      The value on this entry was overstated. 16,000.00 of duty was paid above what was owed. The money is recoverable, but only if it is claimed.
      WHAT TO DO        Claim back the 16,000.00 of duty paid above what was owed on this entry, by claiming the difference on the CE-2023-0452 declaration.

  CE-2023-0661
    released on       2023-11-03
    duty paid         310,000.00
    days remaining    336
    at risk           0.00
    risk                none

  CE-2024-0102
    released on       2024-01-25
    duty paid         38,000.00
    days remaining    419
    at risk           0.00
    risk                none

  CE-2024-0533
    released on       2024-10-02
    duty paid         52,000.00
    days remaining    670
    at risk           0.00
    risk                none

  CE-2025-0417
    released on       2025-08-27
    duty paid         21,000.00
    days remaining    999
    at risk           0.00
    risk                none
```

## What the risks mean

```
value_understated            the value declared was too low, so duty is owed
value_overstated             the value declared was too high, so duty is owed back
preference_not_entitled      the entry claimed a preference it did not have
split_shipment               the entry was split to get under a threshold
already_audited              the authority has already audited this entry
out_of_window                the entry is out of time and cannot be re-assessed
```

## What the severities mean

```
critical     a lot of duty is behind this entry
high         a meaningful amount is behind this entry
medium       worth working towards
low          worth knowing, not worth the work
none         nothing here is wrong
```

## What the numbers mean

- **duty paid** -- the duty on the entry.
- **days remaining** -- how long the authority can still audit the
  entry. It goes negative once the entry is out of time.
- **at risk** -- the penalty, multiplied by the chance the authority
  looks. This is what it would cost if it looked.
- **to look yourself** -- what it costs the business to find the
  problem itself. This is the business's own money, not a penalty.
- **penalty avoided** -- what looking first saves, which is the
  penalty less the chance the authority would have looked anyway.
- **duty owed** -- the duty that should have been paid on the entry.
- **duty recoverable** -- the duty that was paid above what was owed,
  and that comes back only if it is claimed.

## Running it

```bash
pip install -r requirements.txt
python3 -m pytest
python3 scripts/run_demo.py
```

The demo prints a book of fourteen import entries with nine different
problems behind them, and the report on them.

Two checkers guard the project:

```bash
python3 check_pac_regressions.py   # every defect found while building it is guarded
python3 check_pac_readme.py        # this README quotes the demo's own output
```

## Using it

```python
from datetime import date

from pac import Book, Entry, Policy, assess, render_report

policy = Policy(
    audit_window_days=1095,
    audit_rate=0.10,
    penalty_rate=0.50,
    flat_penalty_rate=0.10,
    self_audit_cost_rate=0.08,
    as_at=date(2025, 12, 1),
)
book = Book(
    entries=(
        Entry(
            entry_number="CE-2023-0114",
            released_on=date(2023, 4, 18),
            duty_paid=120_000.0,
            declared_value=1_200_000.0,
            correct_value=1_800_000.0,
            correct_duty=180_000.0,
        ),
    ),
    policy=policy,
)
print(render_report(assess(book), policy))
```

What the business declares on each entry, what it now believes was
correct, and the duty it paid are told to the tool rather than worked
out, because they are facts about the business's own books.
Everything else -- the risks, the severity, the money, the verdict --
is worked out from the entries and the policy.
