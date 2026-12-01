"""Ten disputes, each showing a different decision.

The disputes are chosen to make the engine do something different each
time: one with a complete pack, one missing the evidence its reason code
demands, one too small to be worth defending, one the merchant loses so
often they should stop fighting it, one already past the deadline, one
worth defending but expensive to defend, one with evidence that predates
the dispute, one where the pack has a weak document in it, one that is
due in three days and cannot wait, and one whose evidence is too old to
count even though it was gathered in answer to the dispute.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chargeback_defender import (  # noqa: E402
    DefencePolicy,
    Dispute,
    DisputeStatus,
    Evidence,
    EvidenceQuality,
    EvidenceType,
    ReasonCode,
    assess_portfolio,
    render_assessment,
    render_queue,
)

BASE = date(2026, 11, 30)


def the_disputes() -> tuple[Dispute, ...]:
    """Ten disputes, each showing a different decision."""
    return (
        Dispute(
            dispute_id="CB-001",
            order_id="ORD-88214",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="A. Whitmore",
            amount=240.0,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
            raised_on=BASE - timedelta(days=20),
            respond_by=BASE + timedelta(days=25),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=15),
                    description="Courier tracking showing delivery at 09:14 with a signature.",
                ),
                Evidence(
                    evidence_type=EvidenceType.ORDER_DETAILS,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=15),
                    description="Order confirmation, the line items and the delivery address.",
                ),
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.ADEQUATE,
                    collected_on=BASE - timedelta(days=14),
                    description="3-D Secure two-factor result and the AVS and CVV checks.",
                ),
            ),
            defence_cost=30.0,
            win_rate=0.62,
        ),
        Dispute(
            dispute_id="CB-002",
            order_id="ORD-88107",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="M. Oyelaran",
            amount=189.99,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
            raised_on=BASE - timedelta(days=8),
            respond_by=BASE + timedelta(days=37),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.ORDER_DETAILS,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=5),
                    description="Order confirmation and the delivery address.",
                ),
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=5),
                    description="3-D Secure result and the device fingerprint.",
                ),
            ),
            defence_cost=30.0,
            win_rate=0.58,
        ),
        Dispute(
            dispute_id="CB-003",
            order_id="ORD-88012",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="J. Kowalski",
            amount=18.5,
            currency="GBP",
            reason_code=ReasonCode.UNRECOGNISED,
            raised_on=BASE - timedelta(days=4),
            respond_by=BASE + timedelta(days=41),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=2),
                    description="3-D Secure result and the one-time password.",
                ),
            ),
            defence_cost=25.0,
            win_rate=0.71,
        ),
        Dispute(
            dispute_id="CB-004",
            order_id="ORD-87890",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="R. Delacroix",
            amount=1_450.0,
            currency="GBP",
            reason_code=ReasonCode.FRAUDULENT,
            raised_on=BASE - timedelta(days=15),
            respond_by=BASE + timedelta(days=30),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=10),
                    description="3-D Secure result, AVS match and the device fingerprint.",
                ),
                Evidence(
                    evidence_type=EvidenceType.CUSTOMER_HISTORY,
                    quality=EvidenceQuality.ADEQUATE,
                    collected_on=BASE - timedelta(days=10),
                    description="Three years of prior purchases on the same account.",
                ),
            ),
            defence_cost=40.0,
            win_rate=0.22,
        ),
        Dispute(
            dispute_id="CB-005",
            order_id="ORD-87110",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="P. Nkemelu",
            amount=320.0,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_UNSATISFACTORY,
            raised_on=BASE - timedelta(days=90),
            respond_by=BASE - timedelta(days=45),
            evidence=(),
            defence_cost=30.0,
            win_rate=0.55,
        ),
        Dispute(
            dispute_id="CB-006",
            order_id="ORD-88045",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="L. Fontaine",
            amount=890.0,
            currency="GBP",
            reason_code=ReasonCode.SUBSCRIPTION_CANCELLED,
            raised_on=BASE - timedelta(days=6),
            respond_by=BASE + timedelta(days=39),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.CANCELLATION_PROOF,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=3),
                    description="Cancellation request and the refund confirmation.",
                ),
                Evidence(
                    evidence_type=EvidenceType.CUSTOMER_COMMUNICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=3),
                    description="The emails showing the customer cancelling in writing.",
                ),
            ),
            defence_cost=310.0,
            win_rate=0.81,
        ),
        Dispute(
            dispute_id="CB-007",
            order_id="ORD-87900",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="S. Bergstrom",
            amount=75.0,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
            raised_on=BASE - timedelta(days=10),
            respond_by=BASE + timedelta(days=35),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    quality=EvidenceQuality.ADEQUATE,
                    collected_on=BASE - timedelta(days=200),
                    description="Courier tracking, collected before the dispute was raised.",
                ),
                Evidence(
                    evidence_type=EvidenceType.ORDER_DETAILS,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=4),
                    description="Order confirmation and the delivery address.",
                ),
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=4),
                    description="3-D Secure result and the one-time password.",
                ),
            ),
            defence_cost=25.0,
            win_rate=0.60,
        ),
        Dispute(
            dispute_id="CB-009",
            order_id="ORD-88133",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="H. Vasquez",
            amount=520.0,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
            raised_on=BASE - timedelta(days=42),
            respond_by=BASE + timedelta(days=2),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=30),
                    description="Courier tracking showing delivery with a signature.",
                ),
                Evidence(
                    evidence_type=EvidenceType.ORDER_DETAILS,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=30),
                    description="Order confirmation and the delivery address.",
                ),
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=30),
                    description="3-D Secure result and the one-time password.",
                ),
            ),
            defence_cost=30.0,
            win_rate=0.60,
        ),
        Dispute(
            dispute_id="CB-008",
            order_id="ORD-88098",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="T. Andersen",
            amount=410.0,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_UNSATISFACTORY,
            raised_on=BASE - timedelta(days=3),
            respond_by=BASE + timedelta(days=42),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    quality=EvidenceQuality.WEAK,
                    collected_on=BASE - timedelta(days=2),
                    description="An undated photo of the parcel on a porch.",
                ),
                Evidence(
                    evidence_type=EvidenceType.ORDER_DETAILS,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=2),
                    description="Order confirmation and the product specification.",
                ),
                Evidence(
                    evidence_type=EvidenceType.CUSTOMER_COMMUNICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=1),
                    description="The exchange before the dispute, and the return label.",
                ),
            ),
            defence_cost=30.0,
            win_rate=0.64,
        ),
        Dispute(
            dispute_id="CB-010",
            order_id="ORD-87620",
            merchant_name="Northfield Sports Ltd",
            cardholder_name="E. Szymanski",
            amount=265.0,
            currency="GBP",
            reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
            # Raised 700 days ago. The evidence was gathered 20 days
            # after that, so it is inside the window and was made in
            # answer to the dispute -- but it is nearly two years old,
            # and a courier tracking number from two years ago is not
            # proof of delivery for anything happening now.
            raised_on=BASE - timedelta(days=700),
            respond_by=BASE + timedelta(days=20),
            evidence=(
                Evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=680),
                    description="Courier tracking showing delivery with a signature.",
                ),
                Evidence(
                    evidence_type=EvidenceType.ORDER_DETAILS,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=680),
                    description="Order confirmation and the delivery address.",
                ),
                Evidence(
                    evidence_type=EvidenceType.AUTHENTICATION,
                    quality=EvidenceQuality.STRONG,
                    collected_on=BASE - timedelta(days=680),
                    description="3-D Secure result and the one-time password.",
                ),
            ),
            defence_cost=30.0,
            win_rate=0.60,
        ),
    )


def main() -> None:
    policy = DefencePolicy()
    assessments = assess_portfolio(the_disputes(), policy)
    for assessment in assessments:
        print(render_assessment(assessment))
    print(render_queue(assessments, policy))


if __name__ == "__main__":
    main()
