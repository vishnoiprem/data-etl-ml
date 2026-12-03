#!/usr/bin/env python3
"""Run the tool over a worked book and print the report.

The book has one shipment of each kind of exposure, so the report
shows every branch of the judgement.

    python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from roo import Agreement, Policy, Rule, RuleKind, Shipment, assess  # noqa: E402
from roo.report import render_report  # noqa: E402

POLICY = Policy(
    domestic_value_tolerance=0.40,
    de_minimis_value=1_000.0,
    direct_transport_required=True,
    value_threshold=5_000.0,
)

#: The agreement the shipments are made under.
EU_VIETNAM = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
    expires_on=date(2030, 12, 31),
    rules=(
        Rule(
            rule_id="EVFTA-R1",
            description="frozen concentrated orange juice",
            kind=RuleKind.VALUE_TOLERANCE,
            domestic_value_share=0.40,
            required_tariff_code="2009.12",
        ),
        Rule(
            rule_id="EVFTA-R2",
            description="stainless steel butt weld fittings",
            kind=RuleKind.TARIFF_CHANGE,
            required_tariff_code="7307.29",
        ),
        Rule(
            rule_id="EVFTA-R3",
            description="woven polyester filtration cloth",
            kind=RuleKind.WHOLLY_OBTAINED,
            required_tariff_code="5602.11",
        ),
        Rule(
            rule_id="EVFTA-R4",
            description="branded pharmaceutical formulations",
            kind=RuleKind.VALUE_TOLERANCE,
            domestic_value_share=0.60,
            required_tariff_code="3004.90",
        ),
        Rule(
            rule_id="EVFTA-R5",
            description="aluminium sheet coils",
            kind=RuleKind.DIRECT_TRANSPORT,
            required_tariff_code="7606.11",
        ),
    ),
)


def main() -> None:
    """Build the book and print it."""
    shipments = (
        # The rule is met, the evidence is on file. Nothing to do.
        Shipment(
            shipment_id="RO-1001",
            description="frozen concentrated orange juice",
            tariff_code="2009.12",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=3_600_000.0,
            duty_paid=0.0,
            domestic_value_share=0.62,
            evidence_on_file=True,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 3, 14),
            note="our orange juice programme",
        ),
        # The rule is met on the facts, but nothing is on file to
        # support it.
        Shipment(
            shipment_id="RO-1002",
            description="branded pharmaceutical formulations",
            tariff_code="3004.90",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=500_000.0,
            duty_paid=0.0,
            domestic_value_share=0.71,
            evidence_on_file=False,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 4, 2),
            note="the licence fee and the packing go on top of the price",
        ),
        # The rule is not met: not enough of the value was added in
        # Vietnam.
        Shipment(
            shipment_id="RO-1003",
            description="woven polyester filtration cloth",
            tariff_code="5602.11",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=300_000.0,
            duty_paid=0.0,
            domestic_value_share=0.22,
            evidence_on_file=True,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 5, 19),
            note="the cloth is woven and finished in Bangladesh",
        ),
        # The rule is not met: the goods did not change heading.
        Shipment(
            shipment_id="RO-1004",
            description="stainless steel butt weld fittings",
            tariff_code="7307.29",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=24_000.0,
            duty_paid=0.0,
            domestic_value_share=0.90,
            origin_tariff_code="7307.29",
            evidence_on_file=True,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 6, 8),
            note="the fittings we build frames with",
        ),
        # The goods went through another country on the way.
        Shipment(
            shipment_id="RO-1005",
            description="aluminium sheet coils",
            tariff_code="7606.11",
            claimed_origin="Vietnam",
            shipped_from="Malaysia",
            value=500_000.0,
            duty_paid=0.0,
            domestic_value_share=0.85,
            evidence_on_file=True,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 7, 1),
            note="coils staged in Malaysia before they came over",
        ),
        # No rule for this product under the agreement.
        Shipment(
            shipment_id="RO-1006",
            description="precision moulded plastic housings",
            tariff_code="3926.90",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=250_000.0,
            duty_paid=0.0,
            domestic_value_share=0.80,
            evidence_on_file=True,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 8, 21),
            note="supplied free to the works that assemble them",
        ),
        # No preferential claim was made: the shipment was declared at
        # the standard rate, so nothing is at stake.
        Shipment(
            shipment_id="RO-1007",
            description="hand tools for the service centre",
            tariff_code="8205.40",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=90_000.0,
            duty_paid=7_200.0,
            domestic_value_share=0.70,
            evidence_on_file=True,
            claim_made=False,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 9, 9),
            note="declared at the standard rate; the preference was not claimed",
        ),
        # Below the de minimis: no duty is collected on goods this
        # small, so there is nothing to be short of.
        Shipment(
            shipment_id="RO-1008",
            description="a sample case of fittings",
            tariff_code="7307.29",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=600.0,
            duty_paid=0.0,
            domestic_value_share=0.10,
            origin_tariff_code="7307.29",
            evidence_on_file=False,
            agreement=EU_VIETNAM,
            claimed_on=date(2026, 9, 30),
            note="a sample case, sent free",
        ),
    )

    book = assess(shipments, POLICY)
    print(render_report(book))


if __name__ == "__main__":
    main()
