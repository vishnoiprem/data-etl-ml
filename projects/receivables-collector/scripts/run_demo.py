"""The demo: a merchant's overdue invoices, and what to chase.

A building supplies merchants. Its receivables book has a couple of
hundred thousand pounds in it, most of it more than thirty days
overdue, and one person whose whole job is to chase it.

The scenario has every case that matters:

- a big debt from a customer who always pays, where one call is
  obviously worth it
- a bigger debt from a customer who has defaulted before, which is
  worth much less than it looks and goes to the bottom of the list
- a debt that is not worth chasing at all, because the money is
  worth less than the call costs
- a debt that would not be worth a call on its own, but is covered
  by a call the merchant is making anyway
- a customer with four invoices, where one call covers the lot
- a debt that is disputed, which must not be chased at all
- a debt that is not yet old enough to chase
- a debt too small to be worth a call
- a debt too old to chase
- a customer who has already been chased twice
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from collect import (  # noqa: E402
    CollectionPolicy,
    Customer,
    Debt,
    DisputeStatus,
    PaymentBehaviour,
    build_plan,
    render_customers,
    render_plan,
    render_plan_detail,
    render_skipped,
)

AS_OF = date(2026, 11, 30)

POLICY = CollectionPolicy(
    write_off_days=180,
    minimum_amount=10.0,
    recovery_rate_normal=0.80,
    recovery_rate_defaulter=0.25,
    decay_per_chase=0.25,
    minimum_recovery_rate=0.05,
    cost_per_chase=5.0,
    days_before_first_chase=7,
)


def customer(
    name: str,
    annual_value: float,
    behaviour: PaymentBehaviour = PaymentBehaviour.USUAL,
    typical_days: int = 30,
    dispute: DisputeStatus = DisputeStatus.NONE,
    cost_to_chase: float | None = None,
) -> Customer:
    return Customer(
        name=name,
        annual_value=annual_value,
        typical_payment_days=typical_days,
        behaviour=behaviour,
        dispute_status=dispute,
        cost_to_chase=cost_to_chase,
    )


def build_debts() -> list[Debt]:
    """The overdue book."""
    debts: list[Debt] = []

    northgate = customer("Northgate Trading", 180_000.0, PaymentBehaviour.PROMPT, 21)
    harbour = customer("Harbour Foods", 95_000.0, PaymentBehaviour.USUAL, 34)
    whitlock = customer("Whitlock & Sons", 210_000.0, PaymentBehaviour.PROMPT, 18)
    elm = customer("Elm Street Cafe", 22_000.0, PaymentBehaviour.SLOW, 58)
    redfern = customer("Redfern Hardware", 340_000.0, PaymentBehaviour.USUAL, 29)
    kestrel = customer("Kestrel Logistics", 46_000.0, PaymentBehaviour.SLOW, 61)
    pelham = customer("Pelham Textiles", 8_000.0, PaymentBehaviour.DEFAULTER, 96)
    corrigan = customer(
        "Corrigan Engineering", 120_000.0, PaymentBehaviour.DEFAULTER, 88
    )
    marchmont = customer("Marchmont Schools", 75_000.0, PaymentBehaviour.PROMPT, 25)
    dunmore = customer("Dunmore Vets", 18_000.0, PaymentBehaviour.USUAL, 37)
    # A customer who is expensive to ring: they are a long way away and
    # the courier has to be paid. The merchant's standard call is five
    # pounds; ringing Ashcombe costs thirty.
    ashcombe = customer(
        "Ashcombe Joinery", 64_000.0, PaymentBehaviour.USUAL, 41, cost_to_chase=30.0
    )

    # The plain cases: overdue, worth chasing.
    debts.append(Debt("INV-2001", northgate, 4_250.00, AS_OF - timedelta(days=12)))
    debts.append(Debt("INV-2005", redfern, 7_300.00, AS_OF - timedelta(days=9)))
    debts.append(Debt("INV-2010", harbour, 1_180.50, AS_OF - timedelta(days=24)))
    debts.append(Debt("INV-2016", kestrel, 1_640.25, AS_OF - timedelta(days=31)))

    # A debt from a customer who is expensive to ring. The money is
    # worth chasing, but the call costs thirty rather than five, and
    # that comes off the value of the chase.
    debts.append(Debt("INV-2018", ashcombe, 2_850.00, AS_OF - timedelta(days=28)))

    # A big debt from a customer who has defaulted before. The amount
    # is large but the chances are poor, so it is worth a lot less
    # than it looks. It goes below debts a fraction of its size.
    debts.append(Debt("INV-1962", corrigan, 6_800.00, AS_OF - timedelta(days=41)))

    # The same customer, on an invoice that has been chased twice. The
    # odds have fallen with each chase, so the money is worth very
    # little against the cost of another call.
    debts.append(
        Debt("INV-1968", corrigan, 900.00, AS_OF - timedelta(days=52), chases_sent=2)
    )

    # A big debt from a customer who pays promptly. This is the best
    # chase in the book.
    debts.append(Debt("INV-1974", whitlock, 12_450.00, AS_OF - timedelta(days=19)))

    # A customer with a standing dispute on the account.
    debts.append(
        Debt(
            "INV-1980",
            customer("Marchmont Schools", 0.0, PaymentBehaviour.PROMPT, 25,
                     DisputeStatus.DISPUTED),
            3_200.00,
            AS_OF - timedelta(days=26),
            dispute_status=DisputeStatus.DISPUTED,
        )
    )

    # A customer who has queried the invoice. A query is a question,
    # not a refusal, so the money may still be collectable.
    debts.append(
        Debt(
            "INV-1990",
            elm,
            640.75,
            AS_OF - timedelta(days=33),
            dispute_status=DisputeStatus.QUERY,
        )
    )

    # Not yet old enough to chase.
    debts.append(Debt("INV-2020", dunmore, 855.00, AS_OF - timedelta(days=3)))

    # Too small to be worth a call.
    debts.append(Debt("INV-2025", dunmore, 4.50, AS_OF - timedelta(days=45)))

    # Too old to chase.
    debts.append(Debt("INV-1900", pelham, 22_000.00, AS_OF - timedelta(days=240)))

    # Already chased twice. The odds have fallen with each chase.
    debts.append(
        Debt("INV-1930", pelham, 3_400.00, AS_OF - timedelta(days=110), chases_sent=2)
    )

    # Chased three times, so it is left alone.
    debts.append(
        Debt("INV-1940", pelham, 1_900.00, AS_OF - timedelta(days=140), chases_sent=3)
    )

    # A debt that would not be worth a call on its own. Pelham is
    # rung anyway for INV-1930, and one call covers every invoice the
    # customer owes, so this one is covered by a call that is being
    # made regardless. It costs nothing extra to ask about it.
    debts.append(
        Debt("INV-1945", pelham, 60.00, AS_OF - timedelta(days=95), chases_sent=2)
    )

    # A debt from a customer with nothing else outstanding, where the
    # money really is worth less than the call. A defaulter who has
    # been chased twice: five per cent of 60 is 3, against a call
    # that costs 5. Chasing this on its own throws money away.
    debts.append(
        Debt(
            "INV-1946",
            customer("Bexley Foundry", 4_000.0, PaymentBehaviour.DEFAULTER, 120),
            60.00,
            AS_OF - timedelta(days=88),
            chases_sent=2,
        )
    )

    # A customer with several invoices, so one call covers all of them.
    debts.append(Debt("INV-2101", redfern, 3_400.00, AS_OF - timedelta(days=15)))
    debts.append(Debt("INV-2102", redfern, 2_100.00, AS_OF - timedelta(days=15)))
    debts.append(Debt("INV-2103", redfern, 900.00, AS_OF - timedelta(days=15)))

    return debts


def main() -> None:
    debts = build_debts()
    plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

    print(render_plan(plan))
    print(render_plan_detail(plan))
    print(render_customers(plan))
    print(render_skipped(plan))


if __name__ == "__main__":
    main()
