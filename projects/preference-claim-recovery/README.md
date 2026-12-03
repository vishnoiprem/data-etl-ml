# Preference Claim Recovery

A business with a trade agreement in force is entitled to a lower duty
rate on goods that qualify. It does not get that rate automatically:
the preference has to be **claimed**, and it has to be **qualified**.

Getting the claim wrong costs money in two opposite directions, and a
tool that only looks at one of them is looking in the wrong place:

- a claim that was made and does not qualify is money **at risk**, and
  that is what [`rules-of-origin-exposure`](../rules-of-origin-exposure)
  is for; and
- a claim that **could** have been made and was not is money
  **overpaid**, which is recoverable, and it is invisible until
  somebody checks.

This is the second one. It works out, for each shipment, what duty the
business paid, what duty it should have paid, and whether the
difference is something it can go and get back.

## What it does

Give it a book of shipments and it says:

- whether the goods **qualify** for a preference, and on what grounds;
- whether the preference was **claimed**, refused, or never claimed;
- what duty was **paid**, what duty should have been paid at the
  **preferential rate**, and what at the **standard rate**;
- how much was **overpaid**, and how much of that comes back after the
  cost of claiming it and the share of claims that succeed;
- whether the money is **worth chasing**, given the business's own
  threshold; and
- what to **do** about each shipment.

It also reports the money the business **owes**. A shipment that paid
more than the standard rate has an over-declaration, and one that paid
less has an under-declaration. Both are debts, and a report that hides
a liability inside a recovery figure cannot be checked against a
customs bill.

## The three duties

The three duty figures are kept apart, because they are three
different numbers and a report that merges them cannot be checked
against a customs bill:

| figure | what it is |
|---|---|
| duty paid | a fact about what happened |
| duty at the preferential rate | what should have been paid if the preference had been claimed and qualified |
| duty at the standard rate | what should have been paid if it had not been claimed and did not qualify |

The recovery is the difference between the duty paid and the duty at the
preferential rate — **bounded by what was actually paid**. A business
that under-declared and paid 2,000 against a standard rate of 8,000
has not overpaid 8,000; it has paid 2,000, and the other 6,000 was
never collected. That 6,000 is a debt, and it is reported as one.

## What the tool decides

Five questions, in this order, because the order matters:

1. **Is there an agreement?** No agreement, no preference, nothing to
   claim.
2. **Was the agreement in force on the day?** A preference that expired
   before the shipment was declared cannot be claimed on it, and
   neither can one that had not yet begun.
3. **Do the goods qualify?** A qualification established *after* the
   shipment was declared does not travel back to it.
4. **What was claimed?** Claimed and allowed means the money was
   saved. Claimed and refused means the claim can be appealed. Not
   claimed at all means the money may be recoverable.
5. **Is it worth chasing?** The business's own threshold decides this,
   and only this. It never decides whether money is owed: a shipment
   can owe money that is too small to be worth claiming, and those are
   two separate facts.

## The output

This is the tool's own output, copied from `scripts/run_demo.py`:

PREFERENCE CLAIM RECOVERY
PREFERENCE CLAIM RECOVERY

  12 shipments in the book
  5 of them worth acting on
  the worst of them is high
  27,440.00 of duty can still be recovered
  1,200.00 has been asked for and is in flight
  9,200.00 of duty was paid above the standard rate
  1,600.00 of duty was never paid

WHAT NEEDS ATTENTION
  PCR-1  7,280.00  recoverable  high
  PCR-2  3,440.00  appealable  medium
  PCR-6  7,600.00  recoverable  high
  PCR-10  4,720.00  recoverable  medium
  PCR-12  4,400.00  recoverable  medium

WHAT TO DO
  PCR-1  Claim the EVFTA preference and set aside 7,280.00 if it is allowed. The gross amount overpaid is 9,600.00.
  PCR-2  Appeal the refusal of the EVFTA claim, and gather the origin evidence the appeal will ask for.
  PCR-6  Settle the 6,000.00 of duty paid above the standard rate -- that is owed, not recoverable. Claim the ATIGA preference and set aside 7,600.00 if it is allowed. The gross amount overpaid is 10,000.00.
  PCR-10  Settle the 3,200.00 of duty paid above the standard rate -- that is owed, not recoverable. Claim the EVFTA preference and set aside 4,720.00 if it is allowed. The gross amount overpaid is 6,400.00.
  PCR-12  Claim the PHASED preference and set aside 4,400.00 if it is allowed. The gross amount overpaid is 6,000.00.

WHAT THE STATUSES MEAN
  recovered             the preference was claimed and allowed -- the money was saved
  recoverable           the preference could have been claimed and was not
  recoverable_claimed   the preference was not claimed, and a recovery has been asked for
  appealable            the preference was claimed and refused -- the claim can be appealed
  appealable_appealed   the refusal has been appealed and the claim is in flight
  qualifies_not         the goods do not qualify -- the duty paid was the duty owed
  unknown               not enough is known to say

WHAT THE SEVERITIES MEAN
  critical     a lot of money can be recovered
  high         a meaningful amount can be recovered
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong

WHAT THE CLAIMS MEAN
  claimed_allowed  the preference was claimed and allowed
  claimed_refused  the preference was claimed and refused
  not_claimed      the preference was not claimed at all

And here is every shipment it judged, in full:

THE SHIPMENTS
  PCR-1  frozen concentrated orange juice
    status              recoverable
    severity            high
    origin              Vietnam
    tariff code         2009.12
    value               120,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           9,600.00
    duty already paid   9,600.00
    overpaid            9,600.00
    recoverable         7,280.00
    The goods qualify for the preference under EVFTA but it was not claimed on the declaration. The standard rate was paid in full.
    WHAT TO DO          Claim the EVFTA preference and set aside 7,280.00 if it is allowed. The gross amount overpaid is 9,600.00.

  PCR-2  stainless steel butt weld fittings
    status              appealable
    severity            medium
    origin              Vietnam
    tariff code         7307.29
    value               60,000.00
    what was claimed    claimed_refused
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           4,800.00
    duty already paid   4,800.00
    overpaid            4,800.00
    recoverable         3,440.00
    The preference was claimed under EVFTA and refused. The duty was paid at the standard rate and the refusal can be appealed.
    WHAT TO DO          Appeal the refusal of the EVFTA claim, and gather the origin evidence the appeal will ask for.

  PCR-3  woven polyester filtration cloth
    status              recovered
    severity            none
    origin              Vietnam
    tariff code         5602.11
    value               30,000.00
    what was claimed    claimed_allowed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           2,400.00
    duty already paid   2,400.00
    The preference was claimed under EVFTA and allowed. The duty was paid at the preferential rate and there is nothing to get back.
    WHAT TO DO          Nothing to do. Keep the evidence on file in case the rate is checked.

  PCR-4  aluminium sheet coils
    status              qualifies_not
    severity            none
    origin              Vietnam
    tariff code         7606.11
    value               45,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           3,600.00
    duty already paid   3,600.00
    The goods do not qualify for the preference under EVFTA: the goods were shipped through Malaysia, so direct transport fails. The duty paid was the duty owed, so there is nothing to get back.
    WHAT TO DO          Nothing to do. The duty paid was the duty owed.

  PCR-5  frozen shrimps
    status              qualifies_not
    severity            none
    origin              Vietnam
    tariff code         0306.17
    value               18,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           1,440.00
    duty already paid   1,440.00
    The goods qualify, but the qualification was established after the shipment was declared, so it does not travel back to this shipment.
    WHAT TO DO          Nothing to do. The duty paid was the duty owed.

  PCR-6  aluminium sheet coils
    status              recoverable
    severity            high
    origin              Thailand
    tariff code         7606.11
    value               200,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 5.0% standard           10,000.00
    duty already paid   16,000.00
    overpaid            10,000.00
    recoverable         7,600.00
    duty over-declared  6,000.00
    The goods qualify for the preference under ATIGA but it was not claimed on the declaration. The duty paid was 16,000.00, which is above the 10,000.00 the standard rate calls for.
    WHAT TO DO          Settle the 6,000.00 of duty paid above the standard rate -- that is owed, not recoverable. Claim the ATIGA preference and set aside 7,600.00 if it is allowed. The gross amount overpaid is 10,000.00.

  PCR-7  a shipment with no agreement at all
    status              qualifies_not
    severity            none
    origin              China
    tariff code         3926.90
    value               12,000.00
    what was claimed    not_claimed
    duty at 5.0% standard           600.00
    duty already paid   1,200.00
    There is no trade agreement on this shipment, so there is no preference to claim.
    WHAT TO DO          Nothing to do. The duty paid was the duty owed.

  PCR-8  t-shirts knitted of cotton
    status              recoverable
    severity            low
    origin              Vietnam
    tariff code         6109.10
    value               9,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           720.00
    duty already paid   720.00
    overpaid            720.00
    recoverable         176.00
    The goods qualify for the preference under EVFTA but it was not claimed on the declaration. The standard rate was paid in full.
    WHAT TO DO          The gross amount overpaid is 720.00, but that is below the threshold for the work of claiming it, so it is not worth chasing.

  PCR-9  leather bags
    status              recoverable_claimed
    severity            low
    origin              Vietnam
    tariff code         4202.11
    value               25,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           2,000.00
    duty already paid   2,000.00
    overpaid            2,000.00
    recoverable         1,200.00
    note                a recovery has already been asked for on this one
    The goods qualify for the preference under EVFTA but it was not claimed on the declaration. A recovery has been asked for and is in flight.
    WHAT TO DO          Chase the recovery already asked for. Set aside 1,200.00 if it is allowed.

  PCR-10  rubber tyres
    status              recoverable
    severity            medium
    origin              Vietnam
    tariff code         4011.20
    value               80,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           6,400.00
    duty already paid   9,600.00
    overpaid            6,400.00
    recoverable         4,720.00
    duty over-declared  3,200.00
    note                duty was paid at twelve per cent, not the eight per cent the bill called for
    The goods qualify for the preference under EVFTA but it was not claimed on the declaration. The duty paid was 9,600.00, which is above the 6,400.00 the standard rate calls for.
    WHAT TO DO          Settle the 3,200.00 of duty paid above the standard rate -- that is owed, not recoverable. Claim the EVFTA preference and set aside 4,720.00 if it is allowed. The gross amount overpaid is 6,400.00.

  PCR-11  ceramic tableware
    status              recoverable
    severity            low
    origin              Vietnam
    tariff code         6912.00
    value               40,000.00
    what was claimed    not_claimed
    duty at 0.0% preferential      0.00
    duty at 8.0% standard           3,200.00
    duty already paid   1,600.00
    overpaid            1,600.00
    recoverable         880.00
    duty under-declared 1,600.00
    note                only part of the duty was paid on the declaration
    The goods qualify for the preference under EVFTA but it was not claimed on the declaration. The duty paid was 1,600.00, which is below the 3,200.00 the standard rate calls for.
    WHAT TO DO          Settle the 1,600.00 of duty that was never paid -- that is owed, and a recovery does not cancel it. The gross amount overpaid is 1,600.00, but that is below the threshold for the work of claiming it, so it is not worth chasing.

  PCR-12  office furniture
    status              recoverable
    severity            medium
    origin              Vietnam
    tariff code         9403.60
    value               150,000.00
    what was claimed    not_claimed
    duty at 4.0% preferential      6,000.00
    duty at 8.0% standard           12,000.00
    duty already paid   12,000.00
    overpaid            6,000.00
    recoverable         4,400.00
    note                the preference on this agreement is phased down to four per cent
    The goods qualify for the preference under PHASED but it was not claimed on the declaration. The standard rate was paid in full.
    WHAT TO DO          Claim the PHASED preference and set aside 4,400.00 if it is allowed. The gross amount overpaid is 6,000.00.

## What the statuses mean

| status | what it means |
|---|---|
| `recovered` | the preference was claimed and allowed — the money was saved |
| `recoverable` | the preference could have been claimed and was not |
| `recoverable_claimed` | the preference was not claimed, and a recovery has been asked for |
| `appealable` | the preference was claimed and refused — the claim can be appealed |
| `appealable_appealed` | the refusal has been appealed and the claim is in flight |
| `qualifies_not` | the goods do not qualify — the duty paid was the duty owed |
| `unknown` | not enough is known to say |

A recovery that has already been asked for is **in flight**. It keeps
its status and its figures, but it is not money still to be won, so it
is not added to the headline and it does not appear in "what needs
attention" — otherwise the business would count it twice.

## What the severities mean

| severity | what it means |
|---|---|
| `critical` | a lot of money can be recovered |
| `high` | a meaningful amount can be recovered |
| `medium` | worth working towards |
| `low` | worth knowing, not worth the work |
| `none` | nothing here is wrong |

The bands are the business's own, set on the policy. They are not built
out of the minimum recovery value by multiplication, because that would
mean raising the threshold for the small cases also raised the bar for
the worst ones.

## What the claims mean

| claim | what it means |
|---|---|
| `claimed_allowed` | the preference was claimed and allowed |
| `claimed_refused` | the preference was claimed and refused |
| `not_claimed` | the preference was not claimed at all |

## Using it

```python
from pcr import Agreement, ClaimKind, Policy, Qualification, Shipment, assess

agreement = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
)

shipment = Shipment(
    shipment_id="PCR-1",
    description="frozen concentrated orange juice",
    tariff_code="2009.12",
    origin="Vietnam",
    value=120_000.0,
    duty_paid=9_600.0,
    claim_kind=ClaimKind.NOT_CLAIMED,
    qualification=Qualification(qualifies=True, reason="meets the value tolerance"),
    agreement=agreement,
)

policy = Policy(
    minimum_recovery_value=1_000.0,
    recovery_cost=500.0,
    recovery_rate=0.80,
    critical_recovery_value=10_000.0,
    high_recovery_value=5_000.0,
    medium_recovery_value=2_000.0,
)

recoveries = assess((shipment,), policy)
print(recoveries[0].action_text)
```

## Running it

```bash
python3 -m pytest              # the tests
python3 scripts/run_demo.py    # the demo
python3 check_pcr_regressions.py   # prove the tests guard the defects
python3 check_pcr_readme.py    # prove this README quotes the demo
```

## How this was checked

The tests are not a decoration. `check_pcr_regressions.py` reverts each
of the **twenty-six** defects found while building this tool, one at a
time, and runs the single test that is supposed to catch it. A defect
counts as guarded only if a test actually **fails** on the reverted
code.

Two rules make that mean something:

- **A suite that breaks is not a suite that noticed.** A revert that
  leaves the source unimportable produces a collection error, and a
  naive checker counts that as guarded for every defect it touched. So
  the checker requires a `FAILED ` line, not merely a non-zero exit.
- **Every revert needs a test that fails on it alone.** Running the
  whole suite proves the revert is caught *somewhere*, which is not
  the same thing: two reverts that touch one number mask each other.

`check_pcr_readme.py` runs the demo and checks that the output quoted
above is the output the tool actually produces, line for line.
