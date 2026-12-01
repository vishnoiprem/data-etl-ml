#!/usr/bin/env python3
"""Write the README, with every output block taken from the demo.

The README is generated rather than written by hand so that it cannot
drift from what the tool actually prints. Every block of report
output below is lifted out of the demo's own stdout, character for
character, and `check_kyc_readme.py` checks the result.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def demo_output() -> str:
    completed = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if completed.returncode != 0:
        raise SystemExit(completed.stdout + completed.stderr)
    return completed.stdout


def section(output: str, header: str, until: str | None = None) -> str:
    """The block of output that starts with a header.

    The demo delimits its blocks with a row of equals signs, so the
    block runs from the rule above the header to the rule below it.
    """
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == header.strip():
            start = index
            break
    if start is None:
        raise SystemExit(f"the demo does not print {header!r}")

    # Walk back to the rule above the header. The rule that closes
    # the header's own title is one line further up, so the search
    # starts *after* it.
    top = start
    while top > 0 and set(lines[top - 1].strip()) != {"="}:
        top -= 1
    if top > 0 and set(lines[top - 1].strip()) == {"="}:
        top -= 1

    end = len(lines)
    for index in range(start + 1, len(lines)):
        if until is not None and lines[index].strip() == until.strip():
            end = index
            break
        if lines[index].strip() and set(lines[index].strip()) == {"="}:
            end = index
            break

    block = lines[top:end]
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(block)


def report_for(output: str, customer_id: str) -> str:
    """The whole report for one customer."""
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if f"KYC ONBOARDING ASSESSMENT -- {customer_id}" in line:
            start = index - 1
            break
    if start is None:
        raise SystemExit(f"the demo does not assess {customer_id}")

    end = len(lines)
    for index in range(start + 3, len(lines)):
        if lines[index].startswith("====") and index > start + 3:
            end = index
            break
    return "\n".join(lines[start:end]).rstrip()


def summary(output: str) -> str:
    """The summary table at the end of the demo."""
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == "SUMMARY":
            start = index
            break
    if start is None:
        raise SystemExit("the demo does not print a summary")

    # The rule that closes the "SUMMARY" title is two lines below the
    # title itself, so the search for the closing rule starts after
    # it. Starting at the title would cut the block off before the
    # first row.
    end = len(lines)
    for index in range(start + 2, len(lines)):
        if lines[index].strip() and set(lines[index].strip()) == {"="}:
            end = index
            break
    block = lines[start - 1 : end + 1]
    return "\n".join(block)


def main() -> int:
    output = demo_output()

    thin_address = report_for(output, "KYC-006")
    two_policies = section(output, "  THE SAME CUSTOMER UNDER TWO POLICIES")
    table = summary(output)

    readme = f"""# KYC Risk Scorer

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
{thin_address}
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

## The policy decides, and it decides everything

The address on the file is the weakest link in most onboarding files. A
utility bill proves it; a self-declared address proves nothing. Which of
those is good enough is not a fact about the customer — it is a fact
about the bank's appetite for risk, so it belongs in the policy.

`Policy.min_standard_address_quality` says the lowest quality the bank
will take. Every part of the assessment reads it:

- the **check** flags the address when it falls below the floor, and the
  points scale with how many steps below the floor it is;
- the **evidence score** gives an address below the floor no credit at
  all, because an address the bank will not accept is not evidence;
- the **decision** refers the customer rather than accepting them, on
  the same grounds the pipeline already applies to a missing identity
  document: the report lists a proof of address as outstanding, so an
  accept would contradict it three lines below;
- the **outstanding list** asks for a proof of address, so the call
  script agrees with the assessment.

The floor is a floor, so meeting it passes. The qualities are ordered by
how much evidence they represent, and the order is not the order they
were declared in — the members are strings, and alphabetically
"corroborated" comes *before* "self_declared". An implementation that
leaned on the enum's own comparison would rank the best address as the
worst.

The same customer, the same file, two policies:

```
{two_policies}
```

Nothing about the customer changed. The policy decided.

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
| `address_corroboration` | Below the policy's address floor, recently moved, non-residential, high risk jurisdiction |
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

A different bank's appetite is a different `Policy` object rather than a
code change:

```python
policy = Policy(
    name="Enhanced address policy",
    min_standard_address_quality=AddressQuality.CORROBORATED,
)
assessment = assess(customer, policy)
```

## Run the demo

```bash
make demo
```

Six scenarios — a clean customer, one whose document has not been
verified, a politically exposed person, a customer in a high risk
jurisdiction, a crypto exchange, and a confirmed sanctions match — then
the same customer assessed under two policies.

```
{table}
```

## Tests

```bash
make test
```

143 tests. Several are regression tests for defects that were found by
running the demo and reading what it produced — including an entire
check function that was imported and exported but never called, a model
validation that made the name-mismatch finding unreachable, and a
policy field that no code ever read.

`check_kyc_regressions.py` breaks each of those defects on purpose and
checks the suite notices. A defect the suite still passes is not guarded
by anything.

## Layout

```
src/kyc_risk_scorer/
  model.py       the dataclasses, enums and policy
  checks.py      the six checks, each returning findings
  pipeline.py    evidence score, risk score, tier, decision, actions
  report.py      the human-readable report
scripts/
  run_demo.py    six scenarios and two policies
tests/
  test_kyc_model.py
  test_kyc_checks.py
  test_kyc_pipeline.py
```

## Extending it

Add a check in `checks.py`, call it from `risk_score` in `pipeline.py`, and
add its code to the action list in `required_actions`. The thresholds,
country lists, acceptable document types, the expiry window and the
address floor all live in `Policy`, so a different bank's appetite is a
different `Policy` object rather than a code change.

This is a demonstration project. It is not a compliance system: the
country lists and thresholds are placeholders, and a production
deployment would need sanctions list screening against real data,
audit logging, and a human sign-off workflow.
"""

    (ROOT / "README.md").write_text(readme)
    print(f"README.md written ({len(readme.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
