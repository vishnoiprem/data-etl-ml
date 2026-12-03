#!/usr/bin/env python3
"""The demo.

A book of charges, claims and payers, and the report on them. The
README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mep import (  # noqa: E402
    Book,
    Charge,
    Claim,
    ClaimLine,
    DocumentKind,
    Patient,
    Payer,
    Policy,
    assess,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        document_chase_cost=35.0,
        filing_cost=12.0,
        appeal_cost=250.0,
        critical_value=5_000.0,
        high_value=2_000.0,
        medium_value=500.0,
        as_at=date(2026, 12, 3),
    )

    # The practice's patients.
    alvarez = Patient("PT-1001", "Marisol Alvarez", "BCBS-PPO")
    barnes = Patient("PT-1002", "Devon Barnes", "AETNA-HMO")
    chen = Patient("PT-1003", "Lian Chen", "BCBS-PPO")
    duarte = Patient("PT-1004", "Rosa Duarte", "UHC-CHOICE")
    evans = Patient("PT-1005", "Callum Evans", "MEDICARE-B")

    # The plans the practice bills. Each one has its own rules, and
    # they are the rules every charge is judged against.
    bcbs = Payer(
        plan_id="BCBS-PPO",
        plan_name="Blue Cross Blue Shield PPO",
        timely_filing_days=90,
        required_documents=(DocumentKind.SIGNED_ORDER,),
        requires_pre_authorisation=True,
        pre_authorisation_codes=("CPT-99214",),
    )
    aetna = Payer(
        plan_id="AETNA-HMO",
        plan_name="Aetna HMO",
        timely_filing_days=120,
        required_documents=(DocumentKind.REFERRAL,),
        requires_pre_authorisation=True,
        pre_authorisation_codes=("CPT-73721",),
    )
    uhc = Payer(
        plan_id="UHC-CHOICE",
        plan_name="UnitedHealthcare Choice Plus",
        timely_filing_days=90,
        required_documents=(),
    )
    medicare = Payer(
        plan_id="MEDICARE-B",
        plan_name="Medicare Part B",
        timely_filing_days=365,
        required_documents=(),
        requires_pre_authorisation=True,
        pre_authorisation_codes=("CPT-97140",),
    )

    charges = (
        # A big arthroscopy that was never submitted. The largest thing
        # on the book, and it is still inside the filing window, so it
        # can simply be filed.
        Charge(
            charge_id="CHG-2026-0412",
            patient=alvarez,
            date_of_service=date(2026, 10, 3),
            procedure_code="CPT-29881",
            charge_amount=8_400.00,
            plan_id="BCBS-PPO",
            provider="Dr H. Okonkwo",
        ),
        # Clean. Filed on time, referral attached, no authorisation
        # wanted for this code.
        Charge(
            charge_id="CHG-2026-0418",
            patient=barnes,
            date_of_service=date(2026, 10, 8),
            procedure_code="CPT-99214",
            charge_amount=215.00,
            plan_id="AETNA-HMO",
            provider="Dr H. Okonkwo",
            documents=(DocumentKind.REFERRAL,),
        ),
        # Filed late. The work was done on 12 June and the claim went
        # in on 12 November. Read from the date of service it is 152
        # days, well past BCBS's 90-day limit. Read from the date the
        # claim was submitted it would look like it was filed on the
        # day it was filed, and the charge would come out clean.
        Charge(
            charge_id="CHG-2026-0188",
            patient=chen,
            date_of_service=date(2026, 6, 12),
            procedure_code="CPT-73721",
            charge_amount=3_150.00,
            plan_id="BCBS-PPO",
            provider="Dr M. Ferreira",
            documents=(DocumentKind.SIGNED_ORDER,),
        ),
        # Missing the signed order BCBS asks for. Filed on time, and
        # the money is still there once the document is chased up.
        Charge(
            charge_id="CHG-2026-0355",
            patient=duarte,
            date_of_service=date(2026, 9, 21),
            procedure_code="CPT-93000",
            charge_amount=1_480.00,
            plan_id="BCBS-PPO",
            provider="Dr M. Ferreira",
        ),
        # Booked to the plan that covers the patient, but the claim
        # was sent to the wrong payer. The claim is with a payer that
        # does not owe for this patient, so nobody will pay it.
        Charge(
            charge_id="CHG-2026-0361",
            patient=duarte,
            date_of_service=date(2026, 9, 24),
            procedure_code="CPT-99213",
            charge_amount=310.00,
            plan_id="UHC-CHOICE",
            provider="Dr M. Ferreira",
            documents=(DocumentKind.SIGNED_ORDER,),
        ),
        # Done without the authorisation BCBS wants for a 99214, and
        # the claim has been denied for it.
        Charge(
            charge_id="CHG-2026-0390",
            patient=alvarez,
            date_of_service=date(2026, 9, 30),
            procedure_code="CPT-99214",
            charge_amount=780.00,
            plan_id="BCBS-PPO",
            provider="Dr H. Okonkwo",
            documents=(DocumentKind.SIGNED_ORDER,),
        ),
        # Small. The paperwork supports a different code from the one
        # that was billed, so it will come back short.
        Charge(
            charge_id="CHG-2026-0404",
            patient=barnes,
            date_of_service=date(2026, 10, 14),
            procedure_code="CPT-99213",
            charge_amount=195.00,
            plan_id="AETNA-HMO",
            provider="Dr H. Okonkwo",
            documents=(DocumentKind.REFERRAL,),
            supported_code="CPT-99212",
        ),
        # A second patient of the practice's, so the per-patient
        # figures can be seen to keep their own money to themselves.
        Charge(
            charge_id="CHG-2026-0407",
            patient=evans,
            date_of_service=date(2026, 10, 16),
            procedure_code="CPT-97110",
            charge_amount=1_240.00,
            plan_id="MEDICARE-B",
            provider="Dr R. Adeyemi",
        ),
        # Clean, and small. Medicare Part B asks for no documents at
        # all, so nothing is missing.
        Charge(
            charge_id="CHG-2026-0411",
            patient=evans,
            date_of_service=date(2026, 10, 20),
            procedure_code="CPT-99214",
            charge_amount=240.00,
            plan_id="MEDICARE-B",
            provider="Dr R. Adeyemi",
        ),
        # Never submitted, and now well past the filing limit. The
        # money on this one is gone.
        Charge(
            charge_id="CHG-2026-0092",
            patient=duarte,
            date_of_service=date(2026, 5, 4),
            procedure_code="CPT-29881",
            charge_amount=6_900.00,
            plan_id="UHC-CHOICE",
            provider="Dr R. Adeyemi",
        ),
        # Filed late against a payer with a 120-day limit. The service
        # was on 6 July, so the claim had to be in by 3 November, and
        # it went in on 2 December.
        Charge(
            charge_id="CHG-2026-0431",
            patient=alvarez,
            date_of_service=date(2026, 7, 6),
            procedure_code="CPT-73721",
            charge_amount=2_600.00,
            plan_id="AETNA-HMO",
            provider="Dr R. Adeyemi",
            documents=(DocumentKind.REFERRAL,),
            authorisation_number="AUTH-90310",
        ),
        # On two claims. The first was filed in time and is still
        # live; the second was filed after the window had shut and the
        # payer will not pay it. The money is not lost, because the
        # first claim is still good -- but the clerk has to know not to
        # chase the second one.
        Charge(
            charge_id="CHG-2026-0437",
            patient=barnes,
            date_of_service=date(2026, 8, 12),
            procedure_code="CPT-99213",
            charge_amount=1_850.00,
            plan_id="AETNA-HMO",
            provider="Dr H. Okonkwo",
            documents=(DocumentKind.REFERRAL,),
        ),
        # Already paid. The payer has settled it, so there is nothing
        # wrong with it and nothing for a clerk to do.
        Charge(
            charge_id="CHG-2026-0442",
            patient=chen,
            date_of_service=date(2026, 9, 3),
            procedure_code="CPT-99214",
            charge_amount=1_100.00,
            plan_id="BCBS-PPO",
            provider="Dr M. Ferreira",
        ),
    )

    claims = (
        Claim(
            claim_id="CLM-2026-1180",
            plan_id="AETNA-HMO",
            submitted_on=date(2026, 10, 14),
            lines=(ClaimLine("CHG-2026-0418", 215.00),),
        ),
        # The late claim. The date of service is 12 June and the claim
        # went in on 12 November.
        Claim(
            claim_id="CLM-2026-0731",
            plan_id="BCBS-PPO",
            submitted_on=date(2026, 11, 12),
            lines=(ClaimLine("CHG-2026-0188", 3_150.00),),
        ),
        Claim(
            claim_id="CLM-2026-1204",
            plan_id="BCBS-PPO",
            submitted_on=date(2026, 9, 29),
            lines=(ClaimLine("CHG-2026-0355", 1_480.00),),
        ),
        # Sent to BCBS with a charge that belongs on UHC.
        Claim(
            claim_id="CLM-2026-1209",
            plan_id="BCBS-PPO",
            submitted_on=date(2026, 9, 30),
            lines=(ClaimLine("CHG-2026-0361", 310.00),),
        ),
        # Denied for want of an authorisation.
        Claim(
            claim_id="CLM-2026-1241",
            plan_id="BCBS-PPO",
            submitted_on=date(2026, 10, 5),
            lines=(ClaimLine("CHG-2026-0390", 780.00),),
            status="denied",
        ),
        Claim(
            claim_id="CLM-2026-1255",
            plan_id="AETNA-HMO",
            submitted_on=date(2026, 10, 20),
            lines=(ClaimLine("CHG-2026-0404", 195.00),),
        ),
        Claim(
            claim_id="CLM-2026-1270",
            plan_id="MEDICARE-B",
            submitted_on=date(2026, 10, 24),
            lines=(ClaimLine("CHG-2026-0411", 240.00),),
        ),
        # The referral claim that went in late. AETNA allows 120 days
        # from the date of service and this one went in on 2 December,
        # 29 days after the window closed.
        Claim(
            claim_id="CLM-2026-1402",
            plan_id="AETNA-HMO",
            submitted_on=date(2026, 12, 2),
            lines=(ClaimLine("CHG-2026-0431", 2_600.00),),
        ),
        # Two claims carrying the same charge. The first was filed on
        # 3 September, well inside AETNA's 120 days from the 12 August
        # service, and is still live. The second was filed on 15
        # December, outside the window, and the payer will not pay it.
        # The charge is not lost, because the first claim is still
        # good, but nobody should chase the second one.
        Claim(
            claim_id="CLM-2026-1408",
            plan_id="AETNA-HMO",
            submitted_on=date(2026, 9, 3),
            lines=(ClaimLine("CHG-2026-0437", 1_850.00),),
        ),
        Claim(
            claim_id="CLM-2026-1415",
            plan_id="AETNA-HMO",
            submitted_on=date(2026, 12, 15),
            lines=(ClaimLine("CHG-2026-0437", 1_850.00),),
        ),
        # Settled. The payer has paid this one, so there is nothing
        # wrong with the charge behind it.
        Claim(
            claim_id="CLM-2026-1420",
            plan_id="BCBS-PPO",
            submitted_on=date(2026, 9, 20),
            lines=(ClaimLine("CHG-2026-0442", 1_100.00),),
            status="paid",
        ),
    )

    return Book(
        patients=(alvarez, barnes, chen, duarte, evans),
        charges=charges,
        claims=claims,
        payers=(bcbs, aetna, uhc, medicare),
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
