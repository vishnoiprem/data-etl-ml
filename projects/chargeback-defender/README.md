# Chargeback Defender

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

```
==============================================================================
  CHARGEBACK DISPUTE
  CB-001 -- 240.00 from A. Whitmore
==============================================================================

------------------------------------------------------------------------------
  THE DECISION
------------------------------------------------------------------------------
  Action                   File the evidence
  Reason code              Product not received
  Order                    ORD-88214
  Merchant                 Northfield Sports Ltd
  Raised on                2026-11-10
  Deadline                 2026-12-25  19 days left
  Evidence pack            8 of 9 points
  Pack status              Complete, ready to file
  Expected gain            148.80

------------------------------------------------------------------------------
  THE EVIDENCE IN THE PACK
------------------------------------------------------------------------------
  Strong    Proof of delivery               2026-11-15
            Courier tracking showing delivery at 09:14 with a signature.
  Strong    Order details                   2026-11-15
            Order confirmation, the line items and the delivery address.
  Adequate  Authentication evidence         2026-11-16
            3-D Secure two-factor result and the AVS and CVV checks.

------------------------------------------------------------------------------
  WHY
------------------------------------------------------------------------------
  - 240.00 GBP at stake against 30.00 of defence cost, and a 62% win rate.
  - The pack answers the reason code in full.
```

## What it does

**Decides which disputes are worth fighting.** Three rules, and they are
checked in order: the money at stake has to beat the cost of gathering the
evidence, the defence cannot cost more than the merchant is willing to spend
unless the expected gain pays for the overrun, and the merchant's own win
rate on that kind of dispute has to be worth it. A merchant who wins 22% of
fraud disputes should stop fighting them.

**Treats the defence cost cap as a guideline, not a wall.** A dispute costing
310 to defend against a 200 cap is still worth fighting when the expected
gain is 720. Rejecting those on cost alone throws away money the merchant
would have made. The report says so explicitly, so the analyst can see the
overrun was deliberate.

**Knows what each reason code is answered by.** A delivery dispute is
answered by proof of delivery, order details and authentication. A
subscription cancellation is answered by the cancellation record and the
customer's own emails. A duplicate is answered by the processing record. A
pack that answers the wrong question does not defend the case.

**Rejects evidence that does not count.** Three things disqualify a document:
it is too weak to be worth anything to the scheme, it was collected before the
dispute was raised, and so cannot have been made in response to it, or it was
collected so long after that it is an afterthought rather than a response. A
courier tracking number from eight months ago is not proof of delivery for an
order disputed last week. The report says which evidence was excluded and
why.

**Distinguishes a pack that is ready from one that is not.** Filing is not
the same as gathering. An incomplete pack is not a partial win, and saying
"file the evidence" on one is how a deadline gets spent.

**Counts business days.** A deadline that falls on a weekend moves to the
working day before it. A dispute with two days left is marked as urgent in
the book, so the analyst knows where to start.

**Puts the decision first and the paperwork last.** The analyst reading one
of these is usually under time pressure with several open at once.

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
| `evidence_max_days_after_raised` | 120 | How long after the dispute evidence can have been collected and still be accepted. |

## The outcomes

| Outcome | When |
|---|---|
| `FILE` | Worth fighting and the pack answers the reason code. |
| `GATHER_EVIDENCE` | Worth fighting but the pack is not ready. |
| `ACCEPT_LOSS` | Not worth fighting: too small, too expensive, or a win rate that is not worth it. |
| `EXPIRED` | The deadline has passed. The money has already gone. |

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

Nine disputes, each making the engine do something different: a complete pack,
one missing the evidence its reason code demands, one too small to be worth
defending, one the merchant loses so often they should stop fighting it, one
already past the deadline, one worth defending but expensive to defend, one
with evidence that predates the dispute, one where the pack has a weak
document in it, and one due in three days that cannot wait.

```
  ID                  AMOUNT  DEADLINE     DAYS    PACK  ACTION
  --------------------------------------------------------------------------
  CB-009              520.00  2026-12-02     2!     9/9  File the evidence
  CB-001              240.00  2026-12-25     19     8/9  File the evidence
  CB-007               75.00  2027-01-04     25     6/9  Gather the missing evidence
  CB-002              189.99  2027-01-06     27     6/9  Gather the missing evidence
  CB-006              890.00  2027-01-08     29     6/6  File the evidence
  CB-008              410.00  2027-01-11     30     6/9  Gather the missing evidence
  CB-004            1,450.00  2026-12-30     22     5/9  Accept the loss
  CB-003               18.50  2027-01-10     29     3/6  Accept the loss
  CB-005              320.00  2026-10-16  PASSED     0/9  Expired

  A ! on the days left means the deadline is inside 5 business days.
  Total disputed            4,113.49
  Worth defending           2,324.99
  Still missing evidence    674.99
```

CB-009 is at the top because it is due in two days, not because its pack is
the strongest. CB-007 has a delivery proof that was collected before the
dispute was raised, so it does not count, and the report says so.

## Tests

```bash
make test
```

77 tests. Several are regression tests for defects found by running the demo
and reading what it produced — evidence collected before the dispute was
raised being accepted into the pack; an incomplete pack reported as ready to
file; a dispute the merchant would have made money on being written off on
cost alone; a hardcoded urgency window that ignored the policy; and the
urgent dispute buried under three disputes with a month to run.

## Layout

```
src/chargeback_defender/
  model.py    the dataclasses, enums, evidence rules and policy
  engine.py   what each reason code needs, and what to do about a dispute
  report.py   the reports
scripts/
  run_demo.py   nine disputes, nine different decisions
tests/
  test_cb_model.py
  test_cb_engine.py
  test_cb_report.py
```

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
