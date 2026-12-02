"""Shared fixtures for the contract clause analyzer tests."""

from __future__ import annotations

import pytest

from contract_clause_analyzer import (
    ClauseType,
    Playbook,
    Position,
    supplier_playbook,
    supplier_positions,
)


@pytest.fixture
def playbook() -> Playbook:
    """The standard supplier playbook."""
    return supplier_playbook()


@pytest.fixture
def positions() -> dict:
    """The standard supplier positions."""
    return supplier_positions()


@pytest.fixture
def contract() -> str:
    """A contract with a realistic mixture of clauses.

    The bad ones are: uncapped data protection liability, an
    indemnity covering the other side's negligence, IP that vests on
    creation, and a liability cap on the total fees.
    """
    return """
MASTER SERVICES AGREEMENT

This Master Services Agreement (the "Agreement") is entered into between
Northwind Analytics Limited ("Customer") and Contoso Data Systems Ltd
("Supplier").

1. Definitions

1.1 "Deliverables" means the reports, models and software described in
each Statement of Work. "Confidential Information" means any information
disclosed by one party to the other that is marked confidential.

2. Term and Termination

2.1 This Agreement commences on the Effective Date and continues for an
initial term of thirty-six (36) months.

2.2 Either party may terminate this Agreement at any time for convenience
on ninety (90) days written notice.

2.3 Either party may terminate immediately on written notice if the other
party commits a material breach of this Agreement and fails to remedy that
breach within thirty (30) days of notice requiring remedy.

3. Fees and Payment

3.1 Customer shall pay the fees set out in the applicable Statement of
Work. Customer shall pay each invoice within sixty (60) days of receipt.

3.2 Supplier may suspend performance of the Services where any invoice
remains unpaid for more than fifteen (15) days after its due date.

4. Intellectual Property

4.1 All Deliverables created by Supplier in the course of performing the
Services shall be deemed works made for hire and all right, title and
interest in them shall vest in Customer upon creation.

4.2 Nothing in this Agreement operates to transfer any intellectual
property that Supplier owned before the Effective Date.

5. Confidentiality

5.1 Each party shall keep confidential all Confidential Information of
the other party and shall not disclose it to any third party.

6. Data Protection

6.1 The parties acknowledge that in respect of Personal Data processed
in connection with the Services, Customer is the controller and Supplier
is the processor.

6.2 Supplier shall not engage any sub-processor without Customer's prior
written consent.

6.3 In respect of any breach of this clause 6 by Supplier, Supplier's
aggregate liability to Customer shall be unlimited liability and shall
not be subject to any limitation set out in clause 7.

7. Limitation of Liability

7.1 Except for liability arising from a party's breach of clause 6
(data protection) or a breach of clause 5 (confidentiality), each party's
aggregate liability shall not exceed the total fees paid by Customer in
the twelve (12) months preceding the event giving rise to the claim.

7.2 Neither party shall be liable for any indirect or consequential loss
or damage, loss of profit, loss of revenue or loss of goodwill.

7.3 The limitations in clauses 7.1 and 7.2 apply notwithstanding any other
provision of this Agreement to the contrary.

8. Indemnities

8.1 Supplier shall indemnify Customer against all losses, damages,
costs and expenses suffered or incurred by Customer arising out of any
breach by Supplier, and against any claims brought against Customer by
any third party to the extent that such claims arise out of Supplier's
negligence.

8.2 Supplier shall indemnify Customer against any claims brought by a
third party alleging that the Deliverables infringe that third party's
intellectual property rights.

9. Service Levels

9.1 Supplier shall provide the Services with an availability of 99.9% per
calendar month. Where Supplier fails to meet this target, Customer is
entitled to a service credit of 5% of the monthly fee for the affected
month.

9.2 Service credits are Customer's sole and exclusive remedy for any
failure by Supplier to meet the service levels.
"""


@pytest.fixture
def clean_contract() -> str:
    """A contract with nothing wrong in it."""
    return """
MASTER SERVICES AGREEMENT

7. Limitation of Liability

7.1 Each party's aggregate liability shall not exceed the total fees paid
by Customer in the twelve (12) months preceding the event giving rise to
the claim.

7.2 Neither party shall be liable for any indirect or consequential loss
or damage, loss of profit, loss of revenue or loss of goodwill.

2. Term and Termination

2.3 Either party may terminate immediately on written notice if the other
party commits a material breach of this Agreement and fails to remedy that
breach within thirty (30) days of notice requiring remedy.

5. Confidentiality

5.1 Each party shall keep confidential all Confidential Information of
the other party and shall not disclose it to any third party.

6. Data Protection

6.1 The parties acknowledge that in respect of Personal Data processed
in connection with the Services, Customer is the controller and Supplier
is the processor.
"""


@pytest.fixture
def liability_position() -> Position:
    """The standard liability position."""
    return Position(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        text="Aggregate liability capped at the fees paid in the preceding twelve months.",
    )
