#!/usr/bin/env python3
"""Write the README, pulling the output blocks straight from the demo.

The README quotes what the tool prints. If the prose is written by
hand and the output is pasted by hand, they drift. So the output
blocks are generated here, from the demo's own output, and the prose
lives in this file next to them.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

sys.path.insert(0, str(ROOT))
from check_cb_regressions import REVERTS  # noqa: E402


def demo_output() -> str:
    completed = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if completed.returncode != 0:
        print(completed.stdout + completed.stderr)
        raise SystemExit("the demo did not run")
    return completed.stdout


def section(text: str, heading: str, upto: str | None = None) -> str:
    """A named section of the report."""
    i = text.find(heading)
    if i < 0:
        raise SystemExit(f"the demo does not print {heading!r}")
    rest = text[i:]
    if upto:
        j = rest.find(upto)
        if j > 0:
            rest = rest[:j]
    return rest.rstrip()


def dispute_report(text: str, dispute_id: str) -> str:
    """The full report for one dispute, from the demo's output."""
    marker = f"  {dispute_id} --"
    i = text.find(marker)
    if i < 0:
        raise SystemExit(f"the demo does not print {dispute_id}")
    # Back up to the rule line above the heading.
    start = text.rfind("=" * 78, 0, i)
    rest = text[start:]
    # And on to the end of that dispute's report.
    end = rest.find("=" * 78, len(marker) + 1)
    if end < 0:
        raise SystemExit(f"the demo does not finish {dispute_id}")
    return rest[: end + len("=" * 78)].rstrip()


def main() -> int:
    demo = demo_output()

    ready = dispute_report(demo, "CB-001")
    gaps = dispute_report(demo, "CB-002")
    overrun = dispute_report(demo, "CB-006")
    old = dispute_report(demo, "CB-010")
    book = section(demo, "  CHARGEBACK BOOK")

    readme = f"""# Chargeback Defender

Decide which chargebacks to fight, and work out what evidence each one needs
before the deadline.

## The problem this solves

A cardholder disputes a transaction. The card scheme gives the merchant a
window to respond, usually about 45 days, and the money goes back to the
cardholder by default unless the merchant answers in time.

Most chargeback tools answer the wrong question. They tell you whether you
won. The question that matters is whether to fight at all, and whether the
pack you are about to file actually answers the reason code the issuer
raised.

Two mistakes cost merchants money:

**Fighting everything.** A 18.50 GBP dispute costs 25 GBP of evidence
gathering to defend. The merchant is worse off for winning it. Fight the
disputes that pay, let the rest go.

**Filing an incomplete pack.** A delivery dispute is answered by proof of
delivery. Filing a pack with the order details and the authentication
record but no delivery proof spends the deadline on a filing that loses.
The engine names the gap before the deadline is spent.

## The pack that is ready

```
{ready}
```

## The pack that is not

The same dispute, with the delivery proof missing. It is worth fighting, so
the engine says so — but it says *gather*, not *file*.

```
{gaps}
```

## Two questions, not one

The engine answers two questions about every dispute, and both have to be
answered before anything is filed.

**Is it worth fighting?** The money at stake has to beat the cost of
gathering the evidence. The merchant's own win rate on that reason code has
to be worth it. A merchant who wins 22% of fraud disputes should stop
fighting them.

**Is the pack ready?** The reason code decides what evidence is expected,
the policy says how good that evidence has to be, and the deadline says how
long there is to collect it.

Filing a weak pack early is the same as losing.

## The defence cost cap is a guideline, not a wall

A dispute costing 310 to defend against a 200 cap is still worth fighting
when the expected gain pays for the overrun. Rejecting those on cost alone
throws away money the merchant would have made.

```
{overrun}
```

The report says the overrun was deliberate, so the analyst can see it was
not a mistake.

## The reason codes

| Reason code | What it is answered by |
|---|---|
| `PRODUCT_NOT_RECEIVED` | Proof of delivery, order details, authentication |
| `PRODUCT_UNSATISFACTORY` | Proof of delivery, order details, customer communication |
| `FRAUDULENT` | Authentication, customer history, order details |
| `UNRECOGNISED` | Authentication, customer history |
| `CREDIBILITY` | Customer communication, customer history, order details |
| `SUBSCRIPTION_CANCELLED` | Cancellation and refund record, customer communication |
| `DUPLICATE` | Duplicate processing record, order details |

The order matters: it is the order the gaps are reported in, so the most
important missing evidence is named first.

## The evidence

| Type | What it is |
|---|---|
| `DELIVERY_PROOF` | Signed delivery note, courier tracking, photo at the door |
| `AUTHENTICATION` | 3-D Secure result, one-time password, device fingerprint, AVS and CVV |
| `ORDER_DETAILS` | The line items, the price and the delivery address |
| `CUSTOMER_COMMUNICATION` | Receipt, invoice, welcome email, the exchange before the dispute |
| `CANCELLATION_PROOF` | The cancellation request and the refund confirmation |
| `DUPLICATE_PROOF` | The record showing the transaction was processed once |
| `CUSTOMER_HISTORY` | The account, the customer and the history |

Every piece of evidence is `STRONG`, `ADEQUATE` or `WEAK`, worth 3, 2 or 1
points. The policy sets the minimum that counts, so a weak document can be
in the pack without pretending to be a strong one.

## Four ways a document does not count

**It is too weak.** Below the policy's minimum quality, it is not worth
anything to the scheme.

**It was collected before the dispute was raised.** It cannot have been
made in response to the dispute.

**It was collected too long after the dispute was raised.** A pack
assembled months later is an afterthought, not a response.

**It is too old.** A courier tracking number from two years ago is not
proof of delivery for anything happening now.

The last two are different questions and both are needed. The window after
the dispute closes only if the dispute is recent; the age limit closes
even when the dispute is old. A document gathered twenty days after a
dispute raised seven hundred days ago passes the window and is still
nearly two years old.

```
{old}
```

## The policy

`DefencePolicy` is what the merchant will and will not do, and it is one
object rather than a set of constants scattered through the code.

| Setting | Default | What it does |
|---|---|---|
| `min_amount_to_defend` | 50.00 | Below this, the cost of the evidence is more than the money at stake. |
| `max_defence_cost` | 200.00 | What the merchant normally spends on one dispute. |
| `min_gain_multiple` | 1.0 | How many times over the defence cost the expected gain has to be before an overrun is justified. |
| `min_win_rate` | 0.30 | Below this win rate the merchant does not bother fighting. |
| `urgent_within_days` | 5 | How close to the deadline a dispute is flagged as urgent. |
| `minimum_quality` | ADEQUATE | The weakest evidence that counts towards a complete pack. |
| `evidence_max_age_days` | 365 | How old a document may be, measured against today. |
| `evidence_max_days_after_raised` | 120 | How long after the dispute evidence can have been collected and still be accepted. |

## The outcomes

| Outcome | When |
|---|---|
| `FILE` | Worth fighting and the pack answers the reason code. |
| `GATHER_EVIDENCE` | Worth fighting but the pack is not ready. |
| `ACCEPT_LOSS` | Not worth fighting: too small, too expensive, or a win rate that is not worth it. |
| `EXPIRED` | The deadline has passed. The money has already gone. |

## The book

```
{book}
```

CB-009 is at the top because it is due in two days, not because its pack is
the strongest. CB-010 is second because it has thirteen days left and
nothing to file. The book is ordered by what needs attention first, and the
disputes being written off sit at the bottom.

## Install

```bash
cd projects/chargeback-defender
pip install -r requirements.txt
```

## Use it

```python
from chargeback_defender import (
    DefencePolicy, Dispute, Evidence, EvidenceQuality, EvidenceType,
    ReasonCode, assess_dispute, render_assessment,
)

dispute = Dispute(
    dispute_id="CB-001",
    order_id="ORD-88214",
    merchant_name="Northfield Sports Ltd",
    cardholder_name="A. Whitmore",
    amount=240.0,
    currency="GBP",
    reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
    raised_on=date(2026, 11, 10),
    respond_by=date(2026, 12, 25),
    evidence=(
        Evidence(
            evidence_type=EvidenceType.DELIVERY_PROOF,
            quality=EvidenceQuality.STRONG,
            collected_on=date(2026, 11, 15),
            description="Courier tracking showing delivery with a signature.",
        ),
    ),
    defence_cost=30.0,
    win_rate=0.62,
)

assessment = assess_dispute(dispute, DefencePolicy())
print(render_assessment(assessment))
```

`assessment.outcome`, `assessment.evidence_complete`, `assessment.strength`,
`assessment.gaps`, `assessment.unusable`, `assessment.expected_gain` and
`assessment.net_value` are all available directly.
`assess_portfolio` scores a whole book, and `render_queue(assessments,
policy)` prints it ordered by what needs attention first.

## Run the demo

```bash
make demo
```

Ten disputes, each making the engine do something different: a complete
pack, one missing the evidence its reason code demands, one too small to be
worth defending, one the merchant loses so often they should stop fighting
it, one already past the deadline, one worth defending but expensive to
defend, one with evidence that predates the dispute, one where the pack has
a weak document in it, one due in three days that cannot wait, and one whose
evidence is too old to count.

## Layout

```
src/chargeback_defender/
  model.py    the dataclasses, enums, evidence rules and policy
  engine.py   what each reason code needs, and what to do about a dispute
  report.py   the reports
scripts/
  run_demo.py   ten disputes, ten different decisions
tests/
  conftest.py
  test_cb_model.py
  test_cb_engine.py
  test_cb_report.py
```

## How it is checked

```
python3 -m pytest                # the suite
python3 check_cb_regressions.py   # every defect is guarded by a test
python3 check_cb_readme.py       # every output block is what the demo prints
```

`check_cb_regressions.py` puts each of the {len(REVERTS)} defects back into
the code and checks that the suite fails. A defect the suite still passes
is a defect nothing is guarding, and the fix is always to write the missing
test — never to weaken the assertion.

`check_cb_readme.py` checks that every block of report output quoted above
is what the demo actually prints, character for character.

The defects worth knowing about:

- **The age limit on the evidence was never applied.** `evidence_max_age_days`
  was defined, validated and never read. A merchant who tightened it to
  ninety days saw no effect and no error, and a document nearly two years
  old was accepted into the pack as strong evidence.
- **The two staleness rules were described as one.** The docstrings for
  `evidence_max_age_days` and `evidence_max_days_after_raised` said the same
  thing, so it was not obvious which one the age limit was meant to be. The
  age limit is the age of the document measured against today; the other is
  the window after the dispute was raised. Only the first catches a
  document gathered inside the window for a dispute raised seven hundred
  days ago.
- **The reason for rejecting old evidence blamed the wrong rule.** A
  document rejected for being too old was reported as being outside the
  window after the dispute — a false statement about a document that was in
  fact inside it.
- **The reason code did not always decide what evidence was needed.** Every
  dispute was checked against the same list, so a cancellation record could
  have been counted towards a delivery dispute.
- **The defence cost cap was a wall.** A dispute whose expected gain paid
  for the overrun was written off, throwing away money the merchant would
  have made.
- **The expected gain was not always weighted by the win rate.** A dispute
  the merchant won 20% of the time looked like a full amount of expected
  gain, and an expensive defence was fought on a number that was twice too
  big.
- **The money still missing evidence was not totalled.** The book printed
  the label without the figure, which is a heading rather than a number.

## Extending it

Every reason code, evidence type, policy limit and threshold is data. To add
a reason code, add it to `ReasonCode` and map it in `REQUIRED_EVIDENCE` in
`engine.py`; the evidence it demands then flows through the pack check, the
gaps and the report without any other change.

This is a demonstration project. The win rates, defence costs and evidence
quality judgements are placeholders, and a real deployment would need the
scheme's actual rules for each reason code, per-reason-code deadlines that
vary by scheme and card network, network fee schedules, a tracking system
for evidence collection, and an out-of-band notification when a deadline is
approaching.
"""

    (ROOT / "README.md").write_text(readme)
    print(f"wrote README.md ({len(readme.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
