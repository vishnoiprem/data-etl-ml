# Cargo Insurance Claim Recovery

Which cargo insurance claims the policy covers, which were filed in time,
what can be recovered, what has been lost, and what has to be done about it.

A shipper has a cargo insurance policy and a book of claims against it. Some
of the claims will pay. Some will not. The difference between them is four
rules, and this tool applies those rules so that nobody has to hold the
whole book in their head.

## What it does

**The cause decides whether the policy covers it.** A packing error is the
shipper's own mistake and no insurer pays for it. A storm at sea is the
carrier's fault and the insurer's cover. A tool that does not separate the
two promises money that is not there.

**The filing deadline is the hard edge.** After it, the insurer can refuse
the claim outright, and the money is not recoverable at all. This is
different from a claim that is merely weak: a weak claim can be made
stronger, a late one cannot be made timely.

**The evidence decides whether a filed claim survives.** An insurer pays on
proof. A theft with no police report is not a theft that will be paid for.

**The goods value is the ceiling.** A claim cannot recover more than the
goods were worth. A claim for twice the value of the cargo is either a
mistake or an attempt, and either way the recoverable amount stops at the
value.

## What the tool decides

Three figures, kept apart on purpose. Conflating them is how a tool ends up
telling a business that money it can still have has already gone.

| figure | what it means |
|---|---|
| **money at stake** | what the claim is worth if it is put right. The size of the job. |
| **money recoverable** | what can be recovered right now, with the papers as they stand. |
| **money lost for good** | money that will never come in: a loss the policy does not cover, a claim filed late, a claim declined, a window that closed. |

A claim that has not been filed yet recovers nothing, but it is still worth
its full value and the clock is running on it. So it is **at stake**, not
lost. A claim that was paid has lost nothing. It was made, it was honoured,
and the money came in.

## The output

Running it:

```bash
python3 scripts/run_demo.py
```

```bash
python3 scripts/run_demo.py
```

## The output in full

The whole book, as the demo prints it:

```
THE BOOK OF CARGO INSURANCE CLAIMS
Read as at 2026-03-31

423,500.00 is at stake in this book. 277,000.00 of it can be recovered now. 277,000.00 has been lost for good. Putting the claims worth money right costs 4,800.00.

WHAT THE BOOK LOOKS LIKE
    claims in the book     11
    money at stake         423,500.00
    money recoverable      277,000.00
    money lost for good    277,000.00
    cost of putting right  4,800.00
    worst severity         critical

WHAT FALLS DUE SOON
    CLM-2026-0133  64,000.00  4 days left

WHAT CAN BE RECOVERED
CLM-2026-0114  a damage claim for 185,000.00, loss on 2026-02-12
    containers damaged in a storm off Singapore
    The loss was caused by a storm. The goods were worth 185,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim was filed on 2026-02-20, within the 30 day deadline.
    The evidence is strong.
    What can be recovered is 185,000.00. Press the claim with the insurer for payment. The papers are in order and the claim was filed in time, so it is ready to be paid: it costs 800.00 to put right.

    reference         CLM-2026-0114
    kind             damage
    cause            a storm
    loss on          2026-02-12
    filed on         2026-02-20
    days to deadline -17
    days late        0
    goods value      185,000.00
    claimed          185,000.00
    at stake         185,000.00
    recoverable      185,000.00
    shortfall        0.00
    evidence         strong
    covered          yes
    filed in time    yes
    severity         critical
    resolution       Press the claim

CLM-2026-0121  a theft claim for 92,000.00, loss on 2026-02-24
    pallet stolen in the port yard
    The loss was caused by theft. The goods were worth 92,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim was filed on 2026-03-26, within the 30 day deadline.
    The evidence is strong.
    What can be recovered is 92,000.00. Press the claim with the insurer for payment. The papers are in order and the claim was filed in time, so it is ready to be paid: it costs 800.00 to put right.

    reference         CLM-2026-0121
    kind             theft
    cause            theft
    loss on          2026-02-24
    filed on         2026-03-26
    days to deadline -5
    days late        0
    goods value      92,000.00
    claimed          92,000.00
    at stake         92,000.00
    recoverable      92,000.00
    shortfall        0.00
    evidence         strong
    covered          yes
    filed in time    yes
    severity         high
    resolution       Press the claim

WHAT STILL NEEDS WORK
CLM-2026-0133  a damage claim for 64,000.00, loss on 2026-03-05
    crushed by the carrier's own handling
    The loss was caused by the carrier's own handling. The goods were worth 64,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim has not been filed. There are 4 days left before the deadline, and after that the insurer can refuse it outright.
    The evidence is weak.
    Still needed: the survey report, the photographs.
    64,000.00 is at stake and can still be recovered. Nothing has been recovered yet because the claim has not been filed. File the claim with the insurer before the deadline. After the deadline the insurer can refuse it outright: it costs 800.00 to put right.

    reference         CLM-2026-0133
    kind             damage
    cause            the carrier's own handling
    loss on          2026-03-05
    filed on         -
    days to deadline 4
    days late        0
    goods value      64,000.00
    claimed          64,000.00
    at stake         64,000.00
    recoverable      0.00
    shortfall        0.00
    evidence         weak
    covered          yes
    filed in time    no
    severity         high
    resolution       File the claim before the deadline

CLM-2026-0140  a temperature claim for 38,500.00, loss on 2026-03-18
    reefer lost power for nine hours
    The loss was caused by an accident. The goods were worth 38,500.00, so that is the most the claim can recover, and the policy covers it.
    The claim has not been filed. There are 17 days left before the deadline, and after that the insurer can refuse it outright.
    The evidence is partial.
    Still needed: the photographs.
    38,500.00 is at stake and can still be recovered. Nothing has been recovered yet because the claim has not been filed. File the claim with the insurer before the deadline. After the deadline the insurer can refuse it outright: it costs 800.00 to put right.

    reference         CLM-2026-0140
    kind             temperature
    cause            an accident
    loss on          2026-03-18
    filed on         -
    days to deadline 17
    days late        0
    goods value      38,500.00
    claimed          38,500.00
    at stake         38,500.00
    recoverable      0.00
    shortfall        0.00
    evidence         partial
    covered          yes
    filed in time    no
    severity         high
    resolution       File the claim before the deadline

CLM-2026-0144  a loss claim for 120,000.00, loss on 2026-03-20
    left on the trailer at the depot
    The loss was caused by an inadvertent loss, and the policy does not cover it. The goods were worth 120,000.00, but there is nothing to claim on this loss.
    The evidence is strong.
    120,000.00 of the money claimed cannot be recovered. Do not claim on this one. The money is not recoverable and the cost of trying would be spent for nothing.

    reference         CLM-2026-0144
    kind             loss
    cause            an inadvertent loss
    loss on          2026-03-20
    filed on         -
    days late        0
    goods value      120,000.00
    claimed          120,000.00
    at stake         0.00
    recoverable      0.00
    shortfall        120,000.00
    evidence         strong
    covered          no
    filed in time    no
    severity         none
    resolution       Do not claim

CLM-2026-0147  a damage claim for 44,000.00, loss on 2026-03-22
    cartons crushed because they were stacked wrong
    The loss was caused by the shipper's own packing error, and the policy does not cover it. The goods were worth 44,000.00, but there is nothing to claim on this loss.
    The evidence is strong.
    44,000.00 of the money claimed cannot be recovered. Do not claim on this one. The money is not recoverable and the cost of trying would be spent for nothing.

    reference         CLM-2026-0147
    kind             damage
    cause            the shipper's own packing error
    loss on          2026-03-22
    filed on         -
    days late        0
    goods value      44,000.00
    claimed          44,000.00
    at stake         0.00
    recoverable      0.00
    shortfall        44,000.00
    evidence         strong
    covered          no
    filed in time    no
    severity         none
    resolution       Do not claim

CLM-2026-0151  a delay claim for 18,000.00, loss on 2026-03-26
    delivery missed the contract date
    The loss was caused by delay in transit. The goods were worth 18,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim has not been filed. There are 25 days left before the deadline, and after that the insurer can refuse it outright.
    The evidence is none.
    18,000.00 is at stake and can still be recovered. Nothing has been recovered yet because the claim has not been filed. File the claim with the insurer before the deadline. After the deadline the insurer can refuse it outright: it costs 800.00 to put right.

    reference         CLM-2026-0151
    kind             delay
    cause            delay in transit
    loss on          2026-03-26
    filed on         -
    days to deadline 25
    days late        0
    goods value      18,000.00
    claimed          18,000.00
    at stake         18,000.00
    recoverable      0.00
    shortfall        0.00
    evidence         none
    covered          yes
    filed in time    no
    severity         medium
    resolution       File the claim before the deadline

CLM-2026-0155  a damage claim for 72,000.00, loss on 2026-01-20
    storm damage, but the claim went in late
    The loss was caused by a storm. The goods were worth 72,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim was filed 14 days after the deadline, so it was not filed in time and the insurer can refuse it outright.
    The evidence is strong.
    72,000.00 of the money claimed cannot be recovered. Resubmit the claim. It was filed after the deadline, so it has to be put in again with the insurer's agreement.

    reference         CLM-2026-0155
    kind             damage
    cause            a storm
    loss on          2026-01-20
    filed on         2026-03-05
    days to deadline -40
    days late        14
    goods value      72,000.00
    claimed          72,000.00
    at stake         0.00
    recoverable      0.00
    shortfall        72,000.00
    evidence         strong
    covered          yes
    filed in time    no
    severity         none
    resolution       Resubmit the claim

CLM-2026-0158  a theft claim for 26,000.00, loss on 2026-02-28
    theft reported, but the police report has not come through
    The loss was caused by theft. The goods were worth 26,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim was filed on 2026-03-10, within the 30 day deadline.
    The evidence is weak.
    Still needed: the police report.
    26,000.00 is at stake and can still be recovered. Nothing has been recovered yet because the papers and the evidence are not yet in order. Get the missing papers and better evidence, then press the claim. The claim was filed in time, so it can still be paid: it costs 800.00 to put right.

    reference         CLM-2026-0158
    kind             theft
    cause            theft
    loss on          2026-02-28
    filed on         2026-03-10
    days to deadline -1
    days late        0
    goods value      26,000.00
    claimed          26,000.00
    at stake         26,000.00
    recoverable      0.00
    shortfall        0.00
    evidence         weak
    covered          yes
    filed in time    yes
    severity         high
    resolution       Complete the evidence

WHAT THE INSURER DECLINED
CLM-2026-0162  a damage claim for 41,000.00, loss on 2026-03-02
    the insurer declined it
    The loss was caused by the carrier's own handling. The goods were worth 41,000.00, and the policy covers it, but the insurer has declined the claim. It was filed on 2026-03-12 and it was turned down, so there is nothing more to recover on it unless there is a reason to appeal.
    The evidence is strong.
    41,000.00 of the money claimed cannot be recovered. There is nothing to do on this one.

    reference         CLM-2026-0162
    kind             damage
    cause            the carrier's own handling
    loss on          2026-03-02
    filed on         2026-03-12
    days to deadline 1
    days late        0
    goods value      41,000.00
    claimed          41,000.00
    at stake         0.00
    recoverable      0.00
    shortfall        41,000.00
    evidence         strong
    covered          yes
    filed in time    yes
    severity         none
    resolution       Nothing to do

WHAT HAS BEEN SETTLED
    CLM-2025-0987  paid 198,500.00 on 2026-02-08
```

One claim, in full:

```
THE BOOK OF CARGO INSURANCE CLAIMS
Read as at 2026-03-31

423,500.00 is at stake in this book. 277,000.00 of it can be recovered now. 277,000.00 has been lost for good. Putting the claims worth money right costs 4,800.00.

WHAT THE BOOK LOOKS LIKE
    claims in the book     11
    money at stake         423,500.00
    money recoverable      277,000.00
    money lost for good    277,000.00
    cost of putting right  4,800.00
    worst severity         critical

WHAT FALLS DUE SOON
    CLM-2026-0133  64,000.00  4 days left
```

One claim, in full:

```
CLM-2026-0114  a damage claim for 185,000.00, loss on 2026-02-12
    containers damaged in a storm off Singapore
    The loss was caused by a storm. The goods were worth 185,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim was filed on 2026-02-20, within the 30 day deadline.
    The evidence is strong.
    What can be recovered is 185,000.00. Press the claim with the insurer for payment. The papers are in order and the claim was filed in time, so it is ready to be paid: it costs 800.00 to put right.

    reference         CLM-2026-0114
    kind             damage
    cause            a storm
    loss on          2026-02-12
    filed on         2026-02-20
    days to deadline -17
    days late        0
    goods value      185,000.00
    claimed          185,000.00
    at stake         185,000.00
    recoverable      185,000.00
    shortfall        0.00
    evidence         strong
    covered          yes
    filed in time    yes
    severity         critical
    resolution       Press the claim
```

A claim that has not been filed yet. The money is at stake, not lost, and the
tool says so:

```
CLM-2026-0133  a damage claim for 64,000.00, loss on 2026-03-05
    crushed by the carrier's own handling
    The loss was caused by the carrier's own handling. The goods were worth 64,000.00, so that is the most the claim can recover, and the policy covers it.
    The claim has not been filed. There are 4 days left before the deadline, and after that the insurer can refuse it outright.
    The evidence is weak.
    Still needed: the survey report, the photographs.
    64,000.00 is at stake and can still be recovered. Nothing has been recovered yet because the claim has not been filed. File the claim with the insurer before the deadline. After the deadline the insurer can refuse it outright: it costs 800.00 to put right.
```

## What the resolutions mean

The report closes with two glossaries, so a reader who does not already
know the vocabulary can look it up without leaving the page:

```
WHAT THE RESOLUTIONS MEAN

  Press the claim
      The claim is covered, it was filed in time and the evidence holds it
      up. It is ready to be paid, and it wants chasing.

  File the claim before the deadline
      The claim is covered and has not been filed. There is still time, and
      after the deadline the insurer can refuse it outright.

  Complete the evidence
      The claim was filed in time but the papers or the evidence are not
      enough. It can still be paid once the gap is filled.

  Resubmit the claim
      The claim was filed after the deadline. It has to be put in again with
      the insurer's agreement.

  Do not claim
      The policy does not cover the loss, or the deadline has passed on a
      claim that was never filed and the money cannot be recovered. Spending
      money on it would be money spent for nothing.

  Nothing to do
      The claim is settled, it has been declined, or it does not apply to
      this business.

WHAT THE SEVERITIES MEAN

The severity is cut on the money at stake: what the claim is worth if it
is put right. A claim that has not been filed yet recovers nothing, but it
is still worth its full value, and it is often the most urgent thing in
the book because the clock is running on it.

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
      Nothing is at stake. The claim is not covered, it has been settled,
      or it has been declined.
```

## What the severities mean

The severity band is cut on the money at stake. A claim that has not been
filed yet is still worth its full value, and it is usually the most urgent
thing in the book because the clock is running on it. So the glossary in the
report explains it in full, and the bands are listed here:

| band | what it means |
|---|---|
| `critical` | more than the critical value is at stake. These have to be worked first. |
| `high` | more than the high value is at stake. |
| `medium` | more than the medium value is at stake. |
| `low` | some money is at stake. It is worth having, and it is not worth urgent work. |
| `none` | nothing is at stake. The claim is not covered, it has been settled, or it has been declined. |

## Using it

```python
from datetime import date

from cic import Claim, Cause, Document, Evidence, LossKind, Policy, Status
from cic import assess

policy = Policy(
    as_at=date(2026, 3, 31),
    filing_days=30,
    lead_days=14,
    remedy_cost=800.0,
    required_documents=(
        (LossKind.THEFT, (Document.INVOICE, Document.BILL_OF_LADING, Document.POLICE_REPORT)),
    ),
    excluded_causes=(Cause.INADVERTENT_LOSS,),
)

claim = Claim(
    reference="CLM-2026-0114",
    kind=LossKind.DAMAGE,
    cause=Cause.STORM,
    loss_on=date(2026, 2, 12),
    filed_on=date(2026, 2, 20),
    status=Status.FILED,
    goods_value=185_000.0,
    claimed_amount=185_000.0,
    documents=(Document.INVOICE, Document.BILL_OF_LADING, Document.SURVEY_REPORT),
    evidence=Evidence.STRONG,
)

assessment = assess((claim,), policy)[0]
print(assessment.resolution.value)   # press_the_claim
print(assessment.amount_at_stake)     # 185000.0
print(assessment.recoverable_amount)  # 185000.0
```

## The parts

| file | what is in it |
|---|---|
| `src/cic/model.py` | the inputs: the claim, the policy, the enums |
| `src/cic/engine.py` | the judgement: coverage, deadlines, evidence, money |
| `src/cic/report.py` | what the reader sees |
| `scripts/run_demo.py` | a book of eleven claims that exercise every branch |
| `tests/` | 119 tests |
| `check_cic_regressions.py` | 37 reverts, each of which must break a test |
| `check_cic_readme.py` | checks that this README quotes the demo's own output |

## The checks

```bash
python3 -m pytest                  # 119 tests
python3 check_cic_regressions.py   # every revert must break a test
python3 check_cic_readme.py        # the README quotes the demo
```

The regression checker is the interesting one. Each entry undoes one decision
the code makes and runs the one test that is supposed to notice. A revert
that passes silently proves nothing, so the checker treats that as a
failure, and the cure is always to fix the fixture rather than to weaken the
assertion.

## No dependencies

Standard library only. `pytest` is needed to run the tests and nothing else.
