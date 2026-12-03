# MEP Submittal Gap Finder

Money disappears between the charge and the claim.

A practice does the work, codes it, and bills the patient. Then the
claim goes to the insurer, or it does not. Either way the practice hears
nothing. An insurer only tells you about a claim it has seen, so a claim
that was never filed is invisible until someone in the practice notices
it on a statement six months later. The same goes for a claim filed
without the document the payer demands, a claim filed after the payer's
deadline, and a claim sent to the wrong payer.

This tool reads the practice's charge book and the claims it has put on
those charges, and says which charges will never be paid, what each is
worth, and what to do about it.

It is a book of charges, a book of claims, a list of what the payers
require, and a policy of what the work costs. That is all it needs.

## What it does

The tool walks the charge book and, for each charge, works out what has
gone wrong with it:

- **never submitted** — the work was done and billed and no claim was
  ever made on it.
- **missing document** — the claim went in without a document the payer
  requires for that code.
- **late filed** — the claim went in after the payer's timely filing
  limit, which runs from the **date of service**, not from the date the
  claim was sent.
- **wrong payer** — the claim went to a payer that does not owe for this
  patient.
- **no pre-authorisation** — the service was done where the payer
  wanted it authorised first, and it was not.
- **code contradicts** — the paperwork on the claim supports a different
  code from the one that was billed.

Every other charge is clean. A clean charge costs nothing, has nothing
at stake, and says so.

The tool then decides, for each broken charge: whether the money can
still be had, whether it is gone for good, and what the practice should
do about it. The verdicts are *file it now*, *get the document*,
*request authorisation*, *refile with the right payer*, *appeal it*,
*work the live claim* and *write it off*.

The one rule worth reading twice: **the timely filing limit is measured
from the date of service.** A payer gives you ninety days from the day
the patient was seen, not ninety days from the day you got round to
sending the claim. A claim sent late measured from the date it was sent
looks fine on the claim screen and is dead on arrival at the payer.

## The checks

Each of these is a separate rule over one charge:

| Check | What it looks at | What it fires on |
| --- | --- | --- |
| Never submitted | a charge with no claim on it | the work was done and billed and nothing was ever claimed |
| Late filed | date of service + the payer's filing days | the claim, or the absence of one, is outside that window |
| Missing document | the payer's required documents | the payer requires a document for this charge and the claim does not have it |
| Wrong payer | the payer on the charge and the payer on the claim | they are not the same, so neither will pay it |
| No pre-authorisation | the payer's pre-authorisation codes | the code needs authorisation and there is no number on the charge |
| Code contradicts | the code billed and the code on the paperwork | they are not the same, so the payer will pay the paperwork, not the bill |

Two of these are deliberately narrow, because a rule that fires more
broadly than its subject is worse than no rule at all:

- A payer that requires no documents produces no missing-document gaps,
  no matter what is on the claim.
- A payer that requires pre-authorisation for some codes produces no
  pre-authorisation gap for the codes it does not name.

And a charge that was never submitted has no paperwork to be missing, so
it is reported as never submitted — not also as missing a document, and
not as a late filing while it is still inside the window.

Two of the checks are about the claim rather than about the charge:

- **The filing limit is checked against every claim carrying the
  charge.** A charge is late only where all of them are late. See
  *What if the charge is on more than one claim?* below.
- **A claim the payer has already paid settles the charge.** It is not
  checked against anything else, because there is nothing left to
  find.

## What the tool decides

Five judgements, and how they are made.

**Is the money still there?** A charge inside the filing window can be
filed and paid, so it is *recoverable*. A charge filed without a
required document, to the wrong payer, or without an authorisation can
also be put right, so it is *recoverable*. A charge whose code is
contradicted by its own paperwork can only be put right by an appeal,
so it is *recoverable by appeal*. A charge past the payer's filing
deadline cannot be brought back by anything, so it is *unrecoverable*,
and the tool tells the practice to write it off and take it off the
patient's bill rather than chase it.

**What has the payer already done with the claim?** A claim the payer
has **paid** is not a problem. The money has arrived, so the charge is
clean: no gap, no money at stake, nothing for a clerk to do. Reporting
a paid charge as a missing-document problem would put its whole amount
into the headline as money in trouble when the practice has already been
paid. A claim the payer has **denied** is a different thing: the
paperwork gap is still the reason it came back refused, but the remedy
is no longer to go and get the paperwork right and send it again. The
remedy is to appeal, so the money is *recoverable by appeal* and the
verdict is *appeal it*.

**What if the charge is on more than one claim?** A charge can
legitimately sit on two claims — a practice that files, finds a
mistake, and files again. The order the claims arrive in is an accident
of how the practice's systems export them, and it must not decide
whether the money is lost. So the rule is: **a charge is late only
where every claim carrying it was filed late.** Where one claim was
filed in time, that claim is still live and the payer will pay it, so
the money is not gone. The late claim is still reported, so that nobody
chases it, but the verdict is *work the live claim* and the reason
names both claims and says which one to work. Writing such a charge
off would take the money off a patient's bill that the payer is about
to pay.

**What is it worth?** The amount at stake on a broken charge is the
amount billed. That is the money the practice expected and will not get.
The cost of doing the work is separate and is never added to it — the
cost of chasing a document is not money lost, and adding the two would
make the headline a number that means nothing. The headline is the sum
of the rows, and the rows are the only place it comes from.

**How bad is it?** Severity is cut on the amount at stake, never on a
rate, a share, or a count. A 8,400.00 charge that was never filed is
critical because 8,400.00 is behind it. A 310.00 charge sent to the
wrong payer is low, but it is still worth the fix. The bands come from
the policy: critical at 5,000.00 and above, high at 2,000.00, medium at
500.00, low below that.

Every total says how many charges it covers, so a reader never has to
guess what population a figure is about.

## The output

Run the demo:

```
python3 scripts/run_demo.py
```

The output is below, exactly as it comes out. The book at the top is
the headline; the charge blocks at the bottom have the detail.

```
MEP SUBMITTAL GAP FINDER

  13 charges in the book
  10 of them have something wrong with them
  3 of them are clean
  the worst of them is critical
  26,905.00 is what it costs to fix the 10 broken charges
  12,650.00 of that is gone for good and cannot be recovered
  14,255.00 of it can still be had if the practice gets to it
  606.00 is what it will cost the practice to do the work
  the gaps on the book are: 2 never_submitted, 4 late_filed, 1 missing_document, 1 wrong_payer, 1 no_pre_authorisation, 1 code_contradicts

WHAT NEEDS ATTENTION
  CHG-2026-0412  8,400.00  critical  file it now  never_submitted
  CHG-2026-0092  6,900.00  critical  write it off  late_filed
  CHG-2026-0188  3,150.00  high  write it off  late_filed
  CHG-2026-0431  2,600.00  high  write it off  late_filed
  CHG-2026-0437  1,850.00  medium  work the live claim  late_filed
  CHG-2026-0355  1,480.00  medium  get the document  missing_document
  CHG-2026-0407  1,240.00  medium  file it now  never_submitted
  CHG-2026-0390  780.00  medium  appeal it  no_pre_authorisation
  CHG-2026-0361  310.00  low  refile with the right payer  wrong_payer
  CHG-2026-0404  195.00  low  appeal it  code_contradicts

WHAT TO DO
  CHG-2026-0412
    File it now.
    Patient PT-1001 (Marisol Alvarez), billed to BCBS-PPO.
      The work was done on 2026-10-03 and was coded and billed, but no claim has ever been made on it. Blue Cross Blue Shield PPO will not know it is owed anything, and neither will the practice, because an insurer only tells you about a claim it has seen.
      WHAT TO DO        File the claim now. Blue Cross Blue Shield PPO will pay it until 2027-01-01, after which it will not.
  CHG-2026-0092
    Write it off.
    Patient PT-1004 (Rosa Duarte), billed to UHC-CHOICE.
      The work was done on 2026-05-04 and UnitedHealthcare Choice Plus allows 90 days to file it, so the claim had to be in by 2026-08-02. Nothing was filed at all, and it is now 123 days past that date.
      WHAT TO DO        Write the charge off and take it off the patient's bill. Nothing brings a late claim back.
  CHG-2026-0188
    Write it off.
    Patient PT-1003 (Lian Chen), billed to BCBS-PPO.
      The work was done on 2026-06-12 and Blue Cross Blue Shield PPO allows 90 days to file it, so the claim had to be in by 2026-09-10. The claim went in on 2026-11-12, 63 days late. The payer will not pay a claim filed outside that window.
      WHAT TO DO        Write the charge off and take it off the patient's bill. Nothing brings a late claim back.
  CHG-2026-0431
    Write it off.
    Patient PT-1001 (Marisol Alvarez), billed to AETNA-HMO.
      The work was done on 2026-07-06 and Aetna HMO allows 120 days to file it, so the claim had to be in by 2026-11-03. The claim went in on 2026-12-02, 29 days late. The payer will not pay a claim filed outside that window.
      WHAT TO DO        Write the charge off and take it off the patient's bill. Nothing brings a late claim back.
  CHG-2026-0437
    Work the live claim.
    Patient PT-1002 (Devon Barnes), billed to AETNA-HMO.
      The work was done on 2026-08-12 and Aetna HMO allows 120 days to file it, so the claim had to be in by 2026-12-10. Claim CLM-2026-1415 went in after that date, and the payer will not pay a claim filed outside the window. Claim CLM-2026-1408 was filed on 2026-09-03 and is still live, so the money is not lost -- but do not chase the late one.
      WHAT TO DO        Work claim CLM-2026-1408, which was filed in time. Leave the late claim alone; the payer will not pay it.
  CHG-2026-0355
    Get the document.
    Patient PT-1004 (Rosa Duarte), billed to BCBS-PPO.
      Blue Cross Blue Shield PPO pays for CPT-93000 only when a signed order is on the claim, and this claim has no signed order with it. The payer will deny the claim without it.
      WHAT TO DO        Get a signed order on the file and send it with the claim. If the payer has already denied it, appeal with the signed order attached.
  CHG-2026-0407
    File it now.
    Patient PT-1005 (Callum Evans), billed to MEDICARE-B.
      The work was done on 2026-10-16 and was coded and billed, but no claim has ever been made on it. Medicare Part B will not know it is owed anything, and neither will the practice, because an insurer only tells you about a claim it has seen.
      WHAT TO DO        File the claim now. Medicare Part B will pay it until 2027-10-16, after which it will not.
  CHG-2026-0390
    Appeal it.
    Patient PT-1001 (Marisol Alvarez), billed to BCBS-PPO.
      Blue Cross Blue Shield PPO pays for CPT-99214 only where it was authorised first, and there is no authorisation number on this claim. The payer has already refused this claim (CLM-2026-1241), so the only way to get the money now is to appeal.
      WHAT TO DO        Appeal the refusal on CLM-2026-1241. Put the paperwork together again with the appeal and send it to the payer.
  CHG-2026-0361
    Refile with the right payer.
    Patient PT-1004 (Rosa Duarte), billed to UHC-CHOICE.
      The charge was booked to UHC-CHOICE but the claim was sent to BCBS-PPO. The claim is with a payer that does not owe for this patient, so it will not be paid by either.
      WHAT TO DO        Take the claim off BCBS-PPO and send it to UHC-CHOICE, or change the charge to the payer the patient is really covered by, and send it there.
  CHG-2026-0404
    Appeal it.
    Patient PT-1002 (Devon Barnes), billed to AETNA-HMO.
      The charge was billed as CPT-99213 but the paperwork on the claim supports CPT-99212. The payer pays for the service the documents describe, so this will come back short or come back refused.
      WHAT TO DO        Ask the payer to reprocess the claim on CPT-99212, and correct the charge to match so the books agree with what was paid.

WHAT THE GAPS MEAN
  never_submitted            the work was done and billed but never claimed
  missing_document           the claim went in without a document the payer asks for
  late_filed                 the claim went in after the payer's timely filing limit
  wrong_payer                the claim went to a payer that does not owe for the patient
  no_pre_authorisation       the service was done without the authorisation the payer wants
  code_contradicts           the paperwork does not support the code that was billed

WHAT THE SEVERITIES MEAN
  critical     a lot of money is behind this charge
  high         a meaningful amount is behind this charge
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong

THE PATIENTS
  PT-1001  11,780.00  3 broken charges  Marisol Alvarez
  PT-1004  8,690.00  3 broken charges  Rosa Duarte
  PT-1003  3,150.00  1 broken charge  Lian Chen
  PT-1002  2,045.00  2 broken charges  Devon Barnes
  PT-1005  1,240.00  1 broken charge  Callum Evans

THE CHARGES

  CHG-2026-0412
    patient         PT-1001 (Marisol Alvarez)
    billed          8,400.00
    code            CPT-29881
    payer           BCBS-PPO
    date of service 2026-10-03
    provider        Dr H. Okonkwo
    claim           none, this charge was never filed
    gaps            1
    money at stake  8,400.00
    can be recovered recoverable
    cost to fix     12.00
    verdict         file it now
    gap                never_submitted
      The work was done on 2026-10-03 and was coded and billed, but no claim has ever been made on it. Blue Cross Blue Shield PPO will not know it is owed anything, and neither will the practice, because an insurer only tells you about a claim it has seen.
      WHAT TO DO        File the claim now. Blue Cross Blue Shield PPO will pay it until 2027-01-01, after which it will not.

  CHG-2026-0092
    patient         PT-1004 (Rosa Duarte)
    billed          6,900.00
    code            CPT-29881
    payer           UHC-CHOICE
    date of service 2026-05-04
    provider        Dr R. Adeyemi
    claim           none, this charge was never filed
    gaps            1
    money at stake  6,900.00
    can be recovered unrecoverable
    cost to fix     0.00
    verdict         write it off
    gap                late_filed
      The work was done on 2026-05-04 and UnitedHealthcare Choice Plus allows 90 days to file it, so the claim had to be in by 2026-08-02. Nothing was filed at all, and it is now 123 days past that date.
      WHAT TO DO        Write the charge off and take it off the patient's bill. Nothing brings a late claim back.

  CHG-2026-0188
    patient         PT-1003 (Lian Chen)
    billed          3,150.00
    code            CPT-73721
    payer           BCBS-PPO
    date of service 2026-06-12
    provider        Dr M. Ferreira
    claim           CLM-2026-0731, sent 2026-11-12
    gaps            1
    money at stake  3,150.00
    can be recovered unrecoverable
    cost to fix     0.00
    verdict         write it off
    gap                late_filed
      The work was done on 2026-06-12 and Blue Cross Blue Shield PPO allows 90 days to file it, so the claim had to be in by 2026-09-10. The claim went in on 2026-11-12, 63 days late. The payer will not pay a claim filed outside that window.
      WHAT TO DO        Write the charge off and take it off the patient's bill. Nothing brings a late claim back.

  CHG-2026-0431
    patient         PT-1001 (Marisol Alvarez)
    billed          2,600.00
    code            CPT-73721
    payer           AETNA-HMO
    date of service 2026-07-06
    provider        Dr R. Adeyemi
    claim           CLM-2026-1402, sent 2026-12-02
    gaps            1
    money at stake  2,600.00
    can be recovered unrecoverable
    cost to fix     0.00
    verdict         write it off
    gap                late_filed
      The work was done on 2026-07-06 and Aetna HMO allows 120 days to file it, so the claim had to be in by 2026-11-03. The claim went in on 2026-12-02, 29 days late. The payer will not pay a claim filed outside that window.
      WHAT TO DO        Write the charge off and take it off the patient's bill. Nothing brings a late claim back.

  CHG-2026-0437
    patient         PT-1002 (Devon Barnes)
    billed          1,850.00
    code            CPT-99213
    payer           AETNA-HMO
    date of service 2026-08-12
    provider        Dr H. Okonkwo
    claim           CLM-2026-1408, sent 2026-09-03
    gaps            1
    money at stake  1,850.00
    can be recovered recoverable
    cost to fix     0.00
    verdict         work the live claim
    gap                late_filed
      The work was done on 2026-08-12 and Aetna HMO allows 120 days to file it, so the claim had to be in by 2026-12-10. Claim CLM-2026-1415 went in after that date, and the payer will not pay a claim filed outside the window. Claim CLM-2026-1408 was filed on 2026-09-03 and is still live, so the money is not lost -- but do not chase the late one.
      WHAT TO DO        Work claim CLM-2026-1408, which was filed in time. Leave the late claim alone; the payer will not pay it.

  CHG-2026-0355
    patient         PT-1004 (Rosa Duarte)
    billed          1,480.00
    code            CPT-93000
    payer           BCBS-PPO
    date of service 2026-09-21
    provider        Dr M. Ferreira
    claim           CLM-2026-1204, sent 2026-09-29
    gaps            1
    money at stake  1,480.00
    can be recovered recoverable
    cost to fix     35.00
    verdict         get the document
    gap                missing_document
      Blue Cross Blue Shield PPO pays for CPT-93000 only when a signed order is on the claim, and this claim has no signed order with it. The payer will deny the claim without it.
      WHAT TO DO        Get a signed order on the file and send it with the claim. If the payer has already denied it, appeal with the signed order attached.

  CHG-2026-0407
    patient         PT-1005 (Callum Evans)
    billed          1,240.00
    code            CPT-97110
    payer           MEDICARE-B
    date of service 2026-10-16
    provider        Dr R. Adeyemi
    claim           none, this charge was never filed
    gaps            1
    money at stake  1,240.00
    can be recovered recoverable
    cost to fix     12.00
    verdict         file it now
    gap                never_submitted
      The work was done on 2026-10-16 and was coded and billed, but no claim has ever been made on it. Medicare Part B will not know it is owed anything, and neither will the practice, because an insurer only tells you about a claim it has seen.
      WHAT TO DO        File the claim now. Medicare Part B will pay it until 2027-10-16, after which it will not.

  CHG-2026-0390
    patient         PT-1001 (Marisol Alvarez)
    billed          780.00
    code            CPT-99214
    payer           BCBS-PPO
    date of service 2026-09-30
    provider        Dr H. Okonkwo
    claim           CLM-2026-1241, sent 2026-10-05
    gaps            1
    money at stake  780.00
    can be recovered recoverable by appeal
    cost to fix     285.00
    verdict         appeal it
    gap                no_pre_authorisation
      Blue Cross Blue Shield PPO pays for CPT-99214 only where it was authorised first, and there is no authorisation number on this claim. The payer has already refused this claim (CLM-2026-1241), so the only way to get the money now is to appeal.
      WHAT TO DO        Appeal the refusal on CLM-2026-1241. Put the paperwork together again with the appeal and send it to the payer.

  CHG-2026-0361
    patient         PT-1004 (Rosa Duarte)
    billed          310.00
    code            CPT-99213
    payer           UHC-CHOICE
    date of service 2026-09-24
    provider        Dr M. Ferreira
    claim           CLM-2026-1209, sent 2026-09-30
    gaps            1
    money at stake  310.00
    can be recovered recoverable
    cost to fix     12.00
    verdict         refile with the right payer
    gap                wrong_payer
      The charge was booked to UHC-CHOICE but the claim was sent to BCBS-PPO. The claim is with a payer that does not owe for this patient, so it will not be paid by either.
      WHAT TO DO        Take the claim off BCBS-PPO and send it to UHC-CHOICE, or change the charge to the payer the patient is really covered by, and send it there.

  CHG-2026-0404
    patient         PT-1002 (Devon Barnes)
    billed          195.00
    code            CPT-99213
    payer           AETNA-HMO
    date of service 2026-10-14
    provider        Dr H. Okonkwo
    claim           CLM-2026-1255, sent 2026-10-20
    gaps            1
    money at stake  195.00
    can be recovered recoverable by appeal
    cost to fix     250.00
    verdict         appeal it
    gap                code_contradicts
      The charge was billed as CPT-99213 but the paperwork on the claim supports CPT-99212. The payer pays for the service the documents describe, so this will come back short or come back refused.
      WHAT TO DO        Ask the payer to reprocess the claim on CPT-99212, and correct the charge to match so the books agree with what was paid.

  CHG-2026-0442
    patient         PT-1003 (Lian Chen)
    billed          1,100.00
    code            CPT-99214
    payer           BCBS-PPO
    date of service 2026-09-03
    provider        Dr M. Ferreira
    claim           CLM-2026-1420, sent 2026-09-20
    gaps            0
    money at stake  nothing at stake, this charge is clean
    can be recovered clean, nothing is wrong with it
    cost to fix     nothing to fix
    verdict         nothing to do
    gap                none

  CHG-2026-0411
    patient         PT-1005 (Callum Evans)
    billed          240.00
    code            CPT-99214
    payer           MEDICARE-B
    date of service 2026-10-20
    provider        Dr R. Adeyemi
    claim           CLM-2026-1270, sent 2026-10-24
    gaps            0
    money at stake  nothing at stake, this charge is clean
    can be recovered clean, nothing is wrong with it
    cost to fix     nothing to fix
    verdict         nothing to do
    gap                none

  CHG-2026-0418
    patient         PT-1002 (Devon Barnes)
    billed          215.00
    code            CPT-99214
    payer           AETNA-HMO
    date of service 2026-10-08
    provider        Dr H. Okonkwo
    claim           CLM-2026-1180, sent 2026-10-14
    gaps            0
    money at stake  nothing at stake, this charge is clean
    can be recovered clean, nothing is wrong with it
    cost to fix     nothing to fix
    verdict         nothing to do
    gap                none
```

Three charges in the demo book turn on the filing limit, and they turn on
it in opposite ways:

- **CHG-2026-0188** was done on 2026-06-12 and the claim went in on
  2026-11-12. Blue Cross allows 90 days, so the deadline was 2026-09-10.
  The claim is 63 days late and the money is gone. Measured from the
  date the claim was sent, the gap between the two dates is 92 days and
  the same answer comes out — which is exactly why this charge alone
  cannot tell the two readings apart.
- **CHG-2026-0431** was done on 2026-07-06, Aetna allows 120 days, and
  the deadline was 2026-11-03. The claim went in on 2026-12-02, 29 days
  late. Measured from the submission date, the gap is 0 days and the
  claim looks perfectly on time.
- **CHG-2026-0437** was done on 2026-08-12 and is on **two** claims.
  Aetna allows 120 days, so the deadline was 2026-12-10. The first
  claim, CLM-2026-1408, went in on 2026-09-03 and is still live; the
  second, CLM-2026-1415, went in on 2026-12-15, outside the window, and
  the payer will refuse it. The money is not lost, because the payer is
  going to pay the first claim, so the charge is not written off — the
  clerk is told to work the live claim and to leave the late one alone.
  A tool that looked at only one of the two claims would call the same
  charge either 1,850.00 gone for good or perfectly clean, depending on
  which claim happened to be first in the export.

Five patients carry the book, so the per-patient figures cannot be right
by accident: PT-1001 (Marisol Alvarez) has 11,780.00 across three
broken charges, PT-1004 (Rosa Duarte) 8,690.00 across three, PT-1003
(Lian Chen) 3,150.00, PT-1005 (Callum Evans) 1,240.00, and PT-1002
(Devon Barnes) 2,045.00 across two. Those five figures add up to the
26,905.00 in the headline.

Three charges in the book turn on what the payer has already done with
the claim, and they turn on it in three different ways:

- **CHG-2026-0442** is on claim CLM-2026-1420, which the payer has
  **paid**. The money has arrived. There is no gap on it, no money at
  stake and nothing for a clerk to do, and it is not in the headline.
- **CHG-2026-0390** is on claim CLM-2026-1241, which the payer has
  **denied** for want of an authorisation. The paperwork gap is still
  the reason it came back refused, but the remedy is no longer to go
  and get the paperwork right and send it again — the payer has already
  said no. The remedy is to appeal, and the money is *recoverable by
  appeal*, which is a different thing from *recoverable*.

## What the gaps mean

| Gap | What it means |
| --- | --- |
| `never_submitted` | the work was done and billed but never claimed |
| `missing_document` | the claim went in without a document the payer asks for |
| `late_filed` | the claim went in after the payer's timely filing limit |
| `wrong_payer` | the claim went to a payer that does not owe for the patient |
| `no_pre_authorisation` | the service was done without the authorisation the payer wants |
| `code_contradicts` | the paperwork does not support the code that was billed |

## What the severities mean

| Severity | What it means |
| --- | --- |
| `critical` | a lot of money is behind this charge |
| `high` | a meaningful amount is behind this charge |
| `medium` | worth working towards |
| `low` | worth knowing, not worth the work |
| `none` | nothing here is wrong |

## Layout

```
src/mep/model.py     the charge book, the claims, the payers, the policy
src/mep/engine.py    the rules and the judgements
src/mep/report.py    what the reader sees
scripts/run_demo.py  the demo book
tests/               the tests
```

## Running it

```
python3 -m pytest -p no:cacheprovider     # the tests
python3 scripts/run_demo.py                # the demo
python3 check_mep_regressions.py           # every defect is guarded
python3 check_mep_readme.py                # this file quotes the demo
```

or `make test`, `make demo`, `make check`, `make check-readme`.

The tool itself is standard library only. pytest is needed to run the
tests.
