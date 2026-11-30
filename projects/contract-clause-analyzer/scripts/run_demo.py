#!/usr/bin/env python3
"""
run_demo.py -- review a contract and see what to push back on.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from contract_clause_analyzer import (  # noqa: E402
    render_report,
    render_summary,
    run,
    supplier_playbook,
)

#: A master services agreement with a realistic mixture: some
#: clauses are the ones you would sign without reading, and three of
#: them are not.
CONTRACT = """
MASTER SERVICES AGREEMENT

This Master Services Agreement (the "Agreement") is entered into between
Northwind Analytics Limited ("Customer") and Contoso Data Systems Ltd
("Supplier").

1. Definitions

1.1 "Deliverables" means the reports, models and software described in
each Statement of Work. "Confidential Information" means any information
disclosed by one party to the other that is marked confidential or that
would reasonably be understood to be confidential.

2. Term and Termination

2.1 This Agreement commences on the Effective Date and continues for an
initial term of thirty-six (36) months.

2.2 Either party may terminate this Agreement at any time for convenience
on ninety (90) days written notice.

2.3 Either party may terminate immediately on written notice if the other
party commits a material breach of this Agreement and fails to remedy that
breach within thirty (30) days of notice requiring remedy.

2.4 Either party may terminate this Agreement immediately if the other
party becomes insolvent or suffers an insolvency event, or undergoes a
change of control.

3. Fees and Payment

3.1 Customer shall pay the fees set out in the applicable Statement of
Work. Supplier shall invoice monthly in arrears and Customer shall pay
each invoice within sixty (60) days of receipt.

3.2 Supplier may suspend performance of the Services where any invoice
remains unpaid for more than fifteen (15) days after its due date,
provided that Supplier has first given Customer written notice of the
overdue amount and a further seven (7) days to pay.

3.3 All overdue amounts accrue interest at four percent (4%) per annum
from the due date until payment is received in full.

4. Intellectual Property

4.1 All Deliverables created by Supplier in the course of performing the
Services shall be deemed works made for hire and all right, title and
interest in them shall vest in Customer upon creation.

4.2 Nothing in this Agreement operates to transfer any intellectual
property that Supplier owned before the Effective Date. The parties
agree that Supplier may continue to use any general know-how, skills or
ideas retained in the unaided memory of its personnel.

4.3 Supplier grants Customer a non-exclusive, perpetual licence to use
any feedback provided by Customer for the purposes of improving
Supplier's products and services.

5. Confidentiality

5.1 Each party shall keep confidential all Confidential Information of
the other party and shall not disclose it to any third party except to
its employees and professional advisers who need to know it.

5.2 The obligations in clause 5.1 are perpetual and survive termination
of this Agreement. These obligations do not apply to information that is
or becomes public through no breach of this Agreement, that the
recipient already held before disclosure, or that the recipient
independently developed without reference to the disclosed information.

6. Data Protection

6.1 The parties acknowledge that in respect of Personal Data processed
in connection with the Services, Customer is the controller and Supplier
is the processor, and Supplier shall process Personal Data only on
Customer's documented instructions.

6.2 Supplier shall not engage any sub-processor without Customer's prior
written consent. Supplier shall impose on each sub-processor data
protection obligations no less protective than those in this Agreement.

6.3 In respect of any breach of this clause 6 by Supplier, Supplier's
aggregate liability to Customer shall be unlimited liability and shall
not be subject to any limitation set out in clause 7.

7. Limitation of Liability

7.1 Except for liability arising from a party's breach of clause 6
(data protection) or a breach of clause 5 (confidentiality), each party's
aggregate liability arising out of or in connection with this Agreement
shall not exceed the total fees paid by Customer in the twelve (12)
months preceding the event giving rise to the claim.

7.2 Neither party shall be liable for any indirect or consequential loss
or damage, loss of profit, loss of revenue, loss of anticipated savings,
loss of business opportunity or loss of goodwill, in each case whether
direct or indirect and whether arising in contract, tort (including
negligence), strict liability or otherwise.

7.3 The limitations in clauses 7.1 and 7.2 apply notwithstanding any other
provision of this Agreement to the contrary.

8. Indemnities

8.1 Supplier shall indemnify Customer against all losses, damages,
costs and expenses (including reasonable legal fees) suffered or incurred
by Customer arising out of or in connection with any breach by Supplier
of its obligations under this Agreement, and against any claims brought
against Customer by any third party to the extent that such claims arise
out of Supplier's negligence.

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

9.3 Where Supplier fails to meet the availability target in three (3)
consecutive months, Customer may terminate this Agreement on thirty (30)
days notice without charge.

10. Insurance

10.1 Supplier shall maintain professional indemnity insurance of not less
than five million pounds (GBP 5,000,000) in the aggregate for the term
of this Agreement and for two (2) years following termination.

11. Audit

11.1 Customer may, on giving not less than ten (10) business days notice,
audit Supplier's records relating to the Services and the fees charged,
not more than once in any twelve (12) month period.

12. Governing Law

12.1 This Agreement is governed by the laws of England and Wales, and the
parties submit to the exclusive jurisdiction of the courts of England
and Wales.

13. Renewal

13.1 This Agreement shall automatically renew for successive periods of
twelve (12) months unless either party gives written notice of
non-renewal at least ninety (90) days before the end of the then current
term. Supplier may increase the fees on renewal by up to five percent
(5%) above the rates in the preceding term.
"""


def main() -> int:
    playbook = supplier_playbook()
    review = run(CONTRACT, playbook)
    print(render_report(review, playbook))
    print(render_summary(review))

    print()
    print("THE SAME CONTRACT, READ FROM THE CUSTOMER'S SIDE")
    print("=" * 78)
    from contract_clause_analyzer import customer_playbook

    customer = customer_playbook()
    customer_review = run(CONTRACT, customer)
    print(render_summary(customer_review))
    for finding in customer_review.findings[:5]:
        print(f"  [{finding.severity.value:>13}] {finding.name} -- {finding.risk.value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
