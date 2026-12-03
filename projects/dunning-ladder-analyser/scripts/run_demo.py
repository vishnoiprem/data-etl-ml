"""The demo: a collections book that is not worth what it looks like.

Run it with `make demo`.

The scenario is a small B2B software business with a receivables book
that looks like it is worth chasing: 40,000 of overdue invoices
across eleven customers. Four of them are big and old and are going
to be a problem. The rest are small, recent, and mostly not worth
the cost of a phone call.

The ladder is five rungs: a reminder email, a phone call, a formal
letter, a debt collector, and court. Each rung costs something and
each rung lifts the odds of the invoice being paid.

The reports:

1. what to do about the biggest invoice, and why
2. what the whole book is worth dunning
3. every invoice, in the order they should be worked
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dunning_ladder import (  # noqa: E402
    Invoice,
    LadderStep,
    Policy,
    StepKind,
    plan_for,
    plan_portfolio,
    portfolio_summary,
    render_ladder,
    render_plan,
    render_portfolio,
    render_summary,
)

TODAY = date(2026, 12, 1)

#: The ladder the business duns on.
#:
#: Each step lifts the odds by a share of what was **left**, so the
#: ladder has diminishing returns: the first email is nearly free and
#: moves the odds a long way, and the court step costs a great deal
#: and moves them a little.
LADDER = (
    LadderStep(
        kind=StepKind.EMAIL,
        name="reminder email",
        cost=0.35,
        minutes=2.0,
        lift=0.25,
        gap_days=7,
    ),
    LadderStep(
        kind=StepKind.CALL,
        name="collections call",
        cost=3.50,
        minutes=12.0,
        lift=0.20,
        gap_days=10,
    ),
    LadderStep(
        kind=StepKind.LETTER,
        name="formal letter",
        cost=8.00,
        minutes=20.0,
        lift=0.12,
        gap_days=21,
    ),
    LadderStep(
        kind=StepKind.COLLECTOR,
        name="debt collector",
        cost=45.00,
        minutes=30.0,
        lift=0.08,
        gap_days=30,
    ),
    LadderStep(
        kind=StepKind.COURT,
        name="court filing",
        cost=350.00,
        minutes=90.0,
        lift=0.05,
        gap_days=60,
    ),
)

POLICY = Policy(
    steps=LADDER,
    base_pay_off_rate=0.55,
    history_penalty=0.12,
    step_fatigue=0.08,
    hourly_cost=42.0,
    max_spend_per_invoice=180.0,
    max_minutes_per_invoice=60.0,
    min_amount_to_chase=250.0,
    refer_after_days=90,
    referral_recovery_rate=0.30,
)

BOOK = (
    # The big, old, difficult one. Three late payments before, and
    # two steps already sent, so the odds are poor and the money is
    # going to cost a lot to get.
    Invoice(
        invoice_id="INV-2841",
        customer_id="C-104",
        customer_name="Northgate Systems",
        amount=14_800.0,
        due_on=date(2026, 6, 14),
        days_overdue=170,
        late_history=3,
        steps_sent=2,
    ),
    # Big and recent, with a good customer. Worth a call.
    Invoice(
        invoice_id="INV-2907",
        customer_id="C-221",
        customer_name="Halcyon Media",
        amount=9_400.0,
        due_on=date(2026, 10, 28),
        days_overdue=34,
        late_history=0,
        steps_sent=0,
    ),
    # Big, and already been chased twice. The odds are poor.
    Invoice(
        invoice_id="INV-2812",
        customer_id="C-088",
        customer_name="Ravelin Logistics",
        amount=7_650.0,
        due_on=date(2026, 7, 30),
        days_overdue=124,
        late_history=2,
        steps_sent=2,
    ),
    # A customer who has always paid, a year late, and a big invoice.
    Invoice(
        invoice_id="INV-2766",
        customer_id="C-150",
        customer_name="Brackwell & Co",
        amount=6_200.0,
        due_on=date(2026, 9, 15),
        days_overdue=77,
        late_history=0,
        steps_sent=0,
    ),
    # Handed to a collector already. The ladder has run out.
    Invoice(
        invoice_id="INV-2701",
        customer_id="C-051",
        customer_name="Sable Analytics",
        amount=5_400.0,
        due_on=date(2026, 5, 2),
        days_overdue=213,
        late_history=1,
        steps_sent=4,
        referred=True,
    ),
    # Middling, and a customer who pays late sometimes.
    Invoice(
        invoice_id="INV-2933",
        customer_id="C-310",
        customer_name="Ironwood Trading",
        amount=3_150.0,
        due_on=date(2026, 11, 6),
        days_overdue=25,
        late_history=1,
        steps_sent=0,
    ),
    Invoice(
        invoice_id="INV-2921",
        customer_id="C-277",
        customer_name="Verity Labs",
        amount=2_800.0,
        due_on=date(2026, 11, 12),
        days_overdue=19,
        late_history=0,
        steps_sent=1,
    ),
    # Too small to be worth a phone call, but the email might work.
    Invoice(
        invoice_id="INV-2944",
        customer_id="C-330",
        customer_name="Pellow Print",
        amount=640.0,
        due_on=date(2026, 11, 18),
        days_overdue=13,
        late_history=0,
        steps_sent=0,
    ),
    # Too small even for that.
    Invoice(
        invoice_id="INV-2951",
        customer_id="C-341",
        customer_name="Cardew Bros",
        amount=180.0,
        due_on=date(2026, 11, 21),
        days_overdue=10,
        late_history=0,
        steps_sent=0,
    ),
    # A customer with a bad history and a small invoice.
    Invoice(
        invoice_id="INV-2918",
        customer_id="C-198",
        customer_name="Quillon Design",
        amount=410.0,
        due_on=date(2026, 10, 30),
        days_overdue=32,
        late_history=4,
        steps_sent=1,
    ),
    # Paid, so there is nothing to say.
    Invoice(
        invoice_id="INV-2955",
        customer_id="C-355",
        customer_name="Ashcombe Ltd",
        amount=2_200.0,
        due_on=date(2026, 11, 24),
        days_overdue=7,
        late_history=0,
        steps_sent=0,
        paid=True,
    ),
)


def main() -> None:
    plans = plan_portfolio(list(BOOK), POLICY)

    biggest = max(BOOK, key=lambda i: i.amount)
    plan = plan_for(biggest, POLICY)

    print(render_plan(plan))
    print()
    print(render_portfolio(plans))
    print()
    print(render_ladder(plans))
    print()
    summary = portfolio_summary(plans)
    at_risk = sum(p.outstanding for p in plans)
    print(
        f"{summary['invoices']} invoices, {summary['escalating']} to escalate, "
        f"{summary['writing_off']} to write off, "
        f"{summary['total_recovered']:,.2f} recovered, "
        f"{summary['total_cost']:,.2f} spent, "
        f"{summary['net_recovery']:,.2f} net, "
        f"{at_risk:,.2f} still at risk"
    )


if __name__ == "__main__":
    main()
