#!/usr/bin/env python3
"""A book of freight claims, and what the tool makes of them.

Every branch in the engine is exercised here, so that reading the output
shows what the tool actually does rather than what it was meant to do.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fcr import (  # noqa: E402
    CarrierTerms,
    Claim,
    Evidence,
    Fault,
    LossType,
    Policy,
    Regime,
    assess,
    render_report,
)

AS_AT = date(2026, 3, 31)

POLICY = Policy(
    as_at=AS_AT,
    insured=True,
    deductible=2_500.0,
    covers_loss=True,
    sdr_rate=1.30,
    gold_franc_rate=1.40,
    claim_cost=500.0,
    critical_value=100_000.0,
    high_value=25_000.0,
    medium_value=5_000.0,
    lead_days=30,
)

#: The claims. Each one is chosen to reach a different branch.
CLAIMS = (
    Claim(
        reference="FRT-2026-0401",
        loss_type=LossType.CONCEALED_DAMAGE,
        fault=Fault.CARRIER,
        goods_value=185_000.0,
        packages=40,
        weight_kg=12_000.0,
        delivered_on=date(2026, 3, 20),
        notified_on=date(2026, 3, 24),
        evidence=Evidence.STRONG,
        note="crates found wet and crushed on arrival",
    ),
    Claim(
        reference="FRT-2026-0408",
        loss_type=LossType.APPARENT_DAMAGE,
        fault=Fault.SHIPPER,
        goods_value=92_000.0,
        packages=12,
        weight_kg=3_600.0,
        delivered_on=date(2026, 3, 25),
        notified_on=date(2026, 3, 27),
        evidence=Evidence.STRONG,
        note="pallets crushed because they were stacked badly",
    ),
    Claim(
        reference="FRT-2026-0412",
        loss_type=LossType.CONCEALED_DAMAGE,
        fault=Fault.CARRIER,
        goods_value=64_000.0,
        packages=8,
        weight_kg=2_400.0,
        delivered_on=date(2026, 3, 10),
        notified_on=None,
        evidence=Evidence.STRONG,
        note="reefer lost power and the cargo spoiled",
    ),
    Claim(
        reference="FRT-2026-0415",
        loss_type=LossType.SHORT_DELIVERY,
        fault=Fault.CARRIER,
        goods_value=38_500.0,
        packages=6,
        weight_kg=1_800.0,
        delivered_on=date(2026, 2, 20),
        notified_on=date(2026, 3, 2),
        evidence=Evidence.STRONG,
        note="two pallets short on delivery",
    ),
    Claim(
        reference="FRT-2026-0419",
        loss_type=LossType.APPARENT_DAMAGE,
        fault=Fault.NONE,
        goods_value=26_000.0,
        packages=1,
        weight_kg=20.0,
        delivered_on=date(2026, 3, 27),
        notified_on=None,
        evidence=Evidence.WEAK,
        note="a single crate arrived with a broken corner",
    ),
    Claim(
        reference="FRT-2026-0423",
        loss_type=LossType.DELAY,
        fault=Fault.CARRIER,
        goods_value=120_000.0,
        packages=20,
        weight_kg=6_000.0,
        delivered_on=date(2026, 1, 10),
        notified_on=date(2026, 2, 20),
        evidence=Evidence.STRONG,
        note="delivery missed the contract date by six weeks",
    ),
    Claim(
        reference="FRT-2026-0426",
        loss_type=LossType.LOSS,
        fault=Fault.CARRIER,
        goods_value=44_000.0,
        packages=4,
        weight_kg=1_200.0,
        delivered_on=date(2026, 2, 15),
        notified_on=date(2026, 3, 25),
        evidence=Evidence.STRONG,
        note="the container never arrived and was never found",
    ),
    Claim(
        reference="FRT-2026-0431",
        loss_type=LossType.TEMPERATURE,
        fault=Fault.CARRIER,
        goods_value=18_000.0,
        packages=3,
        weight_kg=900.0,
        delivered_on=date(2026, 3, 5),
        notified_on=date(2026, 3, 12),
        evidence=Evidence.NONE,
        note="pharmaceutical shipment arrived outside its temperature range",
    ),
    Claim(
        reference="FRT-2026-0434",
        loss_type=LossType.CONCEALED_DAMAGE,
        fault=Fault.CARRIER,
        goods_value=72_000.0,
        packages=10,
        weight_kg=3_000.0,
        delivered_on=date(2026, 3, 26),
        notified_on=date(2026, 3, 30),
        evidence=Evidence.STRONG,
        note="damage found when the cases were opened",
    ),
    Claim(
        reference="FRT-2026-0436",
        loss_type=LossType.CONCEALED_DAMAGE,
        fault=Fault.CARRIER,
        goods_value=41_000.0,
        packages=6,
        weight_kg=1_800.0,
        delivered_on=date(2026, 3, 27),
        notified_on=None,
        evidence=Evidence.STRONG,
        note="the claim has not been made yet and the clock is running",
    ),
)

#: The terms. Most claims are carried under the Hague-Visby rules; a few
#: are carried under other conventions, because the conventions differ.
TERMS = CarrierTerms(regime=Regime.HAGUE_VISBY)

#: Claims carried under a different convention, or on different terms.
#: The conventions cap the carrier differently and set different time
#: bars, so a book with only one convention would never show it.
OTHER_CLAIMS = (
    (
        Claim(
            reference="FRT-2026-0437",
            loss_type=LossType.CONCEALED_DAMAGE,
            fault=Fault.SHIPPER,
            goods_value=54_000.0,
            packages=5,
            weight_kg=1_500.0,
            delivered_on=date(2026, 3, 12),
            notified_on=date(2026, 3, 20),
            evidence=Evidence.STRONG,
            note="pallets crushed because they were stacked badly",
        ),
        CarrierTerms(regime=Regime.CMR),
    ),
    (
        Claim(
            reference="FRT-2026-0441",
            loss_type=LossType.APPARENT_DAMAGE,
            fault=Fault.CARRIER_WITH_PERIL,
            goods_value=31_000.0,
            packages=7,
            weight_kg=2_100.0,
            delivered_on=date(2026, 3, 18),
            notified_on=date(2026, 3, 24),
            evidence=Evidence.STRONG,
            note="hatch covers torn away in a storm at sea",
        ),
        CarrierTerms(regime=Regime.CMR),
    ),
    (
        Claim(
            reference="FRT-2026-0445",
            loss_type=LossType.SHORT_DELIVERY,
            fault=Fault.CARRIER,
            goods_value=22_500.0,
            packages=2,
            weight_kg=600.0,
            delivered_on=date(2026, 3, 22),
            notified_on=date(2026, 3, 28),
            evidence=Evidence.STRONG,
            note="one case short on a US import leg",
        ),
        CarrierTerms(regime=Regime.COGSA),
    ),
    (
        Claim(
            reference="FRT-2026-0448",
            loss_type=LossType.DELAY,
            fault=Fault.CARRIER,
            goods_value=48_000.0,
            packages=3,
            weight_kg=900.0,
            delivered_on=date(2026, 3, 8),
            notified_on=date(2026, 3, 16),
            evidence=Evidence.STRONG,
            note="a chartered vessel ran aground and missed the slot",
        ),
        CarrierTerms(regime=Regime.ENGLISH_LAW),
    ),
    (
        Claim(
            reference="FRT-2026-0449",
            loss_type=LossType.SHORT_DELIVERY,
            fault=Fault.CARRIER,
            goods_value=33_000.0,
            packages=4,
            weight_kg=1_500.0,
            delivered_on=date(2026, 3, 20),
            notified_on=None,
            evidence=Evidence.STRONG,
            note="the claim has not been made yet and English law sets no bar",
        ),
        CarrierTerms(regime=Regime.ENGLISH_LAW),
    ),
    (
        Claim(
            reference="FRT-2026-0452",
            loss_type=LossType.CONCEALED_DAMAGE,
            fault=Fault.CARRIER,
            goods_value=16_500.0,
            packages=4,
            weight_kg=1_200.0,
            delivered_on=date(2026, 3, 20),
            notified_on=date(2026, 3, 28),
            evidence=Evidence.STRONG,
            note="the carrier agreed to pay the full value of this one",
        ),
        CarrierTerms(regime=Regime.HAGUE_VISBY, cap_waived=True),
    ),
)

#: A shipment with no cargo insurance on it. The carrier is the only
#: route to the money, so most of the loss is simply lost.
UNINSURED_CLAIM = Claim(
    reference="FRT-2026-0455",
    loss_type=LossType.CONCEALED_DAMAGE,
    fault=Fault.CARRIER,
    goods_value=29_000.0,
    packages=5,
    weight_kg=1_500.0,
    delivered_on=date(2026, 3, 14),
    notified_on=date(2026, 3, 20),
    evidence=Evidence.STRONG,
    note="no cargo insurance was bought on this one",
)


def main() -> None:
    """Print the book."""
    assessments = list(assess(CLAIMS, POLICY, TERMS))
    for claim, terms in OTHER_CLAIMS:
        assessments.extend(assess((claim,), POLICY, terms))
    # The uninsured shipment is read against a policy that does not cover
    # it, so the carrier is the only route to the money.
    uninsured_policy = Policy(
        as_at=AS_AT,
        insured=False,
        deductible=0.0,
        covers_loss=False,
        sdr_rate=POLICY.sdr_rate,
        gold_franc_rate=POLICY.gold_franc_rate,
        claim_cost=POLICY.claim_cost,
        critical_value=POLICY.critical_value,
        high_value=POLICY.high_value,
        medium_value=POLICY.medium_value,
        lead_days=POLICY.lead_days,
    )
    assessments.extend(assess((UNINSURED_CLAIM,), uninsured_policy, TERMS))
    print(render_report(tuple(assessments), POLICY))


if __name__ == "__main__":
    main()
