# KYC Risk Scorer

Decide whether a customer can be onboarded — and say what has to happen next.

## The problem this solves

A bank opens an account after Know Your Customer checks. Most KYC
software gives you a pass or fail. This gives you the pass or fail, the
findings behind it, the tier it lands in, the review cycle that tier
implies, and the list of things still missing from the file.

The design decision that makes it work: **the evidence score and the risk
score are separate numbers.**

The **evidence score** is how good the paperwork is. It goes up with a
verified document, a corroborated address, a documented source of funds.
It measures the file, not the customer.

The **risk score** is how much the customer worries the bank. It goes up
with a PEP relationship, a high risk jurisdiction, unexplained money. It
measures the customer, not the file.

They move in opposite directions and combine into different decisions. A
cash-heavy small business with a weak file is high risk and weak
evidence. A retired pensioner with a missing document is low risk and a
poor file. The bank's response is different for each: a poor file needs
more documents, a risky customer needs more scrutiny. One score loses
that distinction.

```
============================================================================
  KYC ONBOARDING ASSESSMENT -- KYC-002
============================================================================

  Name              : Priya Raman
  Nationality       : not stated
  Date of birth     : 1994-11-30
  Account type      : personal
  Policy            : Standard KYC policy

----------------------------------------------------------------------------
  THE SCORES
----------------------------------------------------------------------------
  Risk score                35  (tier: standard)
  Evidence score            48  (out of 100)
  Decision          REFERRED TO COMPLIANCE
  Review cycle             24 months

----------------------------------------------------------------------------
  CHECKS RUN
----------------------------------------------------------------------------
  [x] sanctions_screening
  [x] pep_screening
  [x] identity_documents
  [x] address_corroboration
  [x] source_of_funds
  [x] profile_risk

----------------------------------------------------------------------------
  DOCUMENTS ON FILE
----------------------------------------------------------------------------
  drivers_licence            pending        620 days left

----------------------------------------------------------------------------
  STILL NEEDED
----------------------------------------------------------------------------
  - A verified identity document

----------------------------------------------------------------------------
  THE FINDINGS
----------------------------------------------------------------------------
  [MED] Identity documents pending  (+25)
          Identity documents are still with the verification provider. Onboarding waits on the result.
  [LOW] Expected activity not evidenced  (+10)
          Expected monthly activity of 1,900 has been stated but not evidenced.

----------------------------------------------------------------------------
  REQUIRED ACTIONS
----------------------------------------------------------------------------
  1. Refer to a compliance officer for a decision. Re-review in 24 months.
  2. Wait for the document verification to complete.

============================================================================
```

## What it does

**Distinguishes uploaded from checked.** A document that was supplied has
not been verified. A document still with the verification provider has not
been verified. Only a verified document of an acceptable type proves
anything, and a customer without one is referred regardless of how low
their risk score is. The decision and the "still needed" list cannot
contradict each other.

**Separates the PEP relationship from the arithmetic.** A PEP is a PEP
whatever else the file says, so a PEP relationship sets a floor on the
tier: elevated at minimum. Without that, a PEP with a clean address
scored 35 and was accepted outright while a PEP with a thin address
scored 60 and was referred — backwards, because the file with more
problems should not be the one waved through.

**Does not cap the risk score.** The score says how far past the line a
customer is. Two customers both at 100 cannot be told apart, and the one
who is only just over the threshold has been lumped in with the sanctioned
one. The tier is where the thresholds live.

**Scopes document rules to the documents that matter.** A utility bill has
a date on it, but a utility bill does not expire in the way an identity
document does. The expiry warning, the photocopy warning and the renewal
action all apply to identity documents only, and the renewal action names
the document that is expiring.

**Ends the action list when the onboarding stops.** A declined customer
is not asked to chase a proof of address. A confirmed sanctions match is
reported, not "cleared" — clearing is for a possible match that a human
has to work through.

**Produces a call script.** The outstanding list names the document:
"The original of the passport", not "the original of the document on
file".

## The decisions

| Decision | When |
|---|---|
| `ACCEPT` | Low or standard risk, identity established, file complete enough |
| `ACCEPT_WITH_MONITORING` | Low risk, file thin — solved by asking for documents, not by escalating |
| `REFER` | Elevated risk, or identity not established, or the file is too thin to open on |
| `DECLINE` | A disqualifying finding, or risk above appetite |

The tier sets the review cycle: 36 months low, 24 standard, 12
elevated, 6 high.

## Checks

| Check | Looks for |
|---|---|
| `sanctions_screening` | Confirmed matches, possible hits, sanctioned jurisdictions |
| `pep_screening` | Politically exposed persons and their close associates |
| `identity_documents` | Missing, unverified, pending, rejected, expired, expiring, photocopied, mismatched names and dates of birth |
| `address_corroboration` | Self-declared, thin, recently moved, non-residential, high risk jurisdiction |
| `source_of_funds` | Unstated, crypto, cash, unevidenced, activity that does not reconcile |
| `profile_risk` | Criminal record, exposed industry, risky account type, dormant reactivation, open accounts elsewhere |

## Install

```bash
cd projects/kyc-risk-scorer
pip install -r requirements.txt
```

## Use it

```python
from kyc_risk_scorer import (
    Address, AddressQuality, Customer, Document, DocumentType,
    Policy, SourceOfFunds, VerificationStatus, assess, render,
)

customer = Customer(
    customer_id="KYC-002",
    full_name="Priya Raman",
    date_of_birth="1994-11-30",
    address=Address(
        country="GB",
        quality=AddressQuality.STANDARD,
        months_at_address=30,
    ),
    documents=(
        Document(
            doc_type=DocumentType.DRIVERS_LICENCE,
            status=VerificationStatus.PENDING,
            days_until_expiry=620,
        ),
    ),
    source_of_funds=SourceOfFunds.SALARY,
    source_of_funds_amount=2_100,
    source_of_funds_documented=True,
    expected_monthly_volume=1_900,
)

assessment = assess(customer, Policy())
print(render(assessment, customer))
```

`assessment.decision`, `assessment.tier`, `assessment.score`,
`assessment.evidence_score`, `assessment.findings`,
`assessment.required_actions` and `assessment.review_months` are all
available directly for a service that wants to drive a workflow rather
than print a report.

## Run the demo

```bash
make demo
```

Six scenarios: a clean customer, one whose document has not been
verified, a politically exposed person, a customer in a high risk
jurisdiction, a crypto exchange, and a confirmed sanctions match.

```
  KYC-001  [OK] score   0 evidence 100 tier low
  KYC-002  [REFER] score  35 evidence  48 tier standard
  KYC-003  [REFER] score  65 evidence 100 tier elevated
  KYC-004  [DECLINE] score 217 evidence  28 tier high
  KYC-005  [DECLINE] score 110 evidence  98 tier high
  KYC-006  [DECLINE] score 252 evidence  18 tier high
```

## Tests

```bash
make test
```

123 tests. Several are regression tests for defects that were found by
running the demo and reading what it produced — including an entire
check function that was imported and exported but never called, and a
model validation that made the name-mismatch finding unreachable.

## Layout

```
src/kyc_risk_scorer/
  model.py       the dataclasses, enums and policy
  checks.py      the six checks, each returning findings
  pipeline.py    evidence score, risk score, tier, decision, actions
  report.py      the human-readable report
scripts/
  run_demo.py    six scenarios
tests/
  test_kyc_model.py
  test_kyc_checks.py
  test_kyc_pipeline.py
```

## Extending it

Add a check in `checks.py`, call it from `risk_score` in `pipeline.py`, and
add its code to the action list in `required_actions`. The thresholds,
country lists, acceptable document types and the expiry window all live
in `Policy`, so a different bank's appetite is a different `Policy` object
rather than a code change.

This is a demonstration project. It is not a compliance system: the
country lists and thresholds are placeholders, and a production
deployment would need sanctions list screening against real data,
audit logging, and a human sign-off workflow.
