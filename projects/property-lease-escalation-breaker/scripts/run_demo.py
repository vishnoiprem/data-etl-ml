#!/usr/bin/env python3
"""The demo.

A book of leases and the rent actually invoiced on them, and the report
on where the two disagree. The README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from lse import (  # noqa: E402
    Book,
    ChargeKind,
    EscalationType,
    IndexPeriod,
    IndexReading,
    Invoice,
    Lease,
    Policy,
    assess,
    render_report,
)

#: The date the review is done as at. Every judgement about whether a
#: review is due is made against this date and not against the clock,
#: so the demo says the same thing tomorrow as it does today.
AS_AT = date(2026, 6, 30)


def monthly(annual: float) -> float:
    """A yearly figure as a monthly one."""
    return annual / 12.0


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        tolerance=2.00,
        critical_value=15_000.0,
        high_value=10_000.0,
        medium_value=1_000.0,
        as_at=AS_AT,
        sublease_claimable=False,
    )

    leases = (
        # Clean. A fixed three percent a year, and the invoices follow
        # the lease exactly.
        Lease(
            lease_id="LS-2019-0012",
            landlord="Ridgeway Estates",
            property="Unit 4, Fairhaven Business Park",
            start_date=date(2019, 1, 1),
            end_date=date(2028, 12, 31),
            base_rent=120_000.0,
            service_charge=18_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.03,
            review_frequency_months=12,
        ),
        # The landlord has applied a percentage the lease does not
        # allow. The lease steps up by a fixed amount of 6,000 a year
        # and nothing else. From month thirteen the invoices are
        # running on four percent instead, and the gap grows every
        # year.
        Lease(
            lease_id="LS-2020-0034",
            landlord="Marchmont Property Company",
            property="Second Floor, Aldgate House",
            start_date=date(2020, 1, 1),
            end_date=date(2029, 12, 31),
            base_rent=240_000.0,
            escalation_type=EscalationType.FIXED_AMOUNT,
            escalation_amount=6_000.0,
            review_frequency_months=12,
        ),
        # The landlord has missed an escalation it was entitled to. The
        # lease steps up by 5,000 a year and the invoices have not
        # moved at all since the start of the term.
        Lease(
            lease_id="LS-2021-0007",
            landlord="Northgate Commercial",
            property="Unit 11, Northgate Retail Park",
            start_date=date(2021, 4, 1),
            end_date=date(2028, 3, 31),
            base_rent=96_000.0,
            escalation_type=EscalationType.FIXED_AMOUNT,
            escalation_amount=5_000.0,
            review_frequency_months=12,
        ),
        # A "greater of" lease. The fixed figure is 280,000 a year and
        # the index has moved from 100 to 105, so the landlord is
        # charging the index figure of 315,000 a year. The tenant was
        # entitled to argue for the lower figure, and the report says
        # what that was.
        Lease(
            lease_id="LS-2018-0056",
            landlord="Halcyon Estates",
            property="Floor 3, Halcyon Court",
            start_date=date(2018, 7, 1),
            end_date=date(2027, 6, 30),
            base_rent=300_000.0,
            escalation_type=EscalationType.GREATER_OF,
            greater_of_floor=280_000.0,
            review_frequency_months=12,
            index_period=IndexPeriod.REVIEW_DATE,
            index_source="the published consumer price index",
        ),
        # A lease that has already ended. There is no more rent to be
        # invoiced and no more rent to be paid, so nothing on it is
        # exposure.
        Lease(
            lease_id="LS-2016-0021",
            landlord="Cranmoor Investments",
            property="Warehouse 8, Cranmoor Estate",
            start_date=date(2016, 1, 1),
            end_date=date(2025, 12, 31),
            base_rent=180_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.025,
            review_frequency_months=12,
        ),
        # A lease whose review date has not arrived yet. The lease
        # started in the spring and reviews every year, so the first
        # review is still months away and nothing is late.
        Lease(
            lease_id="LS-2026-0090",
            landlord="Westbrook Estates",
            property="Suite 12, Westbrook Park",
            start_date=date(2026, 3, 1),
            end_date=date(2033, 2, 28),
            base_rent=72_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.04,
            review_frequency_months=12,
        ),
        # A lease with a three-month rent-free period. The escalations
        # start at the end of the free period, so month twenty-five
        # carries the first step and not the second.
        Lease(
            lease_id="LS-2022-0043",
            landlord="Silvermere Estates",
            property="Unit 6, Silvermere Trading Park",
            start_date=date(2022, 1, 1),
            end_date=date(2031, 12, 31),
            base_rent=150_000.0,
            rent_free_months=3,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.05,
            review_frequency_months=12,
        ),
        # A lease where only the service charge differs. The base rent
        # is right and the service charge has been inflated. The
        # escalation clause does not touch the service charge, so the
        # landlord has nothing to point at.
        Lease(
            lease_id="LS-2023-0018",
            landlord="Ashford Land Company",
            property="Unit 2, Ashford Works",
            start_date=date(2023, 7, 1),
            end_date=date(2030, 6, 30),
            base_rent=210_000.0,
            service_charge=24_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.03,
            review_frequency_months=12,
        ),
        # A lease where the landlord has not yet billed the rent for
        # the last two months of the term. The service charge has been
        # invoiced for those months, so the months are on the book, but
        # there is no rent invoice on them. The rent will be asked for
        # -- the lease allows it -- but the landlord has not asked for
        # it yet, so this is not a charge the tenant has received and
        # under-paid on. It is a charge the tenant has not received.
        Lease(
            lease_id="LS-2025-0093",
            landlord="Wexford Property Group",
            property="Unit 7, Wexford Trade Park",
            start_date=date(2025, 1, 1),
            end_date=date(2029, 12, 31),
            base_rent=96_000.0,
            service_charge=12_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.0,
            review_frequency_months=12,
        ),
        # A sub-lease. The tenant is not the head tenant and cannot
        # usually claim against the head lease, so the over-charge is
        # reported but not claimed back.
        Lease(
            lease_id="LS-2024-0079",
            landlord="Kestrel Holdings",
            property="Unit 9, Kestrel House (sub-let)",
            start_date=date(2024, 1, 1),
            end_date=date(2029, 12, 31),
            base_rent=60_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.03,
            review_frequency_months=12,
            is_sublease=True,
        ),
        # A small difference, inside the tolerance. The landlord has
        # rounded the rent in its own way and nobody should waste a
        # morning on it.
        Lease(
            lease_id="LS-2023-0061",
            landlord="Bellamy Property Group",
            property="Unit 5, Bellamy Wharf",
            start_date=date(2023, 1, 1),
            end_date=date(2028, 12, 31),
            base_rent=48_000.0,
            escalation_type=EscalationType.FIXED_PERCENT,
            escalation_percent=0.02,
            review_frequency_months=12,
        ),
    )

    invoices = (
        # LS-2019-0012: the invoices follow the lease exactly. Months
        # one to twelve at 10,000, then 10,300, then 10,609.
        *[
            Invoice(
                lease_id="LS-2019-0012",
                period_start=date(2019, 1, 1),
                period_end=date(2019, 2, 1),
                amount=10_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2019-0012",
                period_start=date(2020, 1, 1),
                period_end=date(2020, 2, 1),
                amount=10_300.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        *[
            Invoice(
                lease_id="LS-2019-0012",
                period_start=date(2021, 1, 1),
                period_end=date(2021, 2, 1),
                amount=10_609.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(25, 37)
        ],
        *[
            Invoice(
                lease_id="LS-2019-0012",
                period_start=date(2019, 1, 1),
                period_end=date(2019, 2, 1),
                amount=1_500.0,
                charge_kind=ChargeKind.SERVICE_CHARGE,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        # LS-2020-0034: the lease allows 20,000 a month, then 20,500
        # from month thirteen, then 21,000 from month twenty-five. The
        # landlord has used four percent instead of the fixed 6,000 a
        # year, so from month thirteen the invoices are too high and
        # the gap grows every year.
        *[
            Invoice(
                lease_id="LS-2020-0034",
                period_start=date(2020, 1, 1),
                period_end=date(2020, 2, 1),
                amount=20_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2020-0034",
                period_start=date(2021, 1, 1),
                period_end=date(2021, 2, 1),
                amount=20_800.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        *[
            Invoice(
                lease_id="LS-2020-0034",
                period_start=date(2022, 1, 1),
                period_end=date(2022, 2, 1),
                amount=21_632.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(25, 37)
        ],
        # LS-2021-0007: the lease allows 8,000 a month, then 8,416.67
        # from month thirteen and 8,833.33 from month twenty-five. The
        # landlord has invoiced 8,000 throughout, so it has missed two
        # escalations.
        *[
            Invoice(
                lease_id="LS-2021-0007",
                period_start=date(2021, 4, 1),
                period_end=date(2021, 5, 1),
                amount=8_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2021-0007",
                period_start=date(2022, 4, 1),
                period_end=date(2022, 5, 1),
                amount=8_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        *[
            Invoice(
                lease_id="LS-2021-0007",
                period_start=date(2023, 4, 1),
                period_end=date(2023, 5, 1),
                amount=8_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(25, 37)
        ],
        # LS-2018-0056: the greater-of lease. The lease allows 25,000
        # a month, and at the first review the index says 1.05 so the
        # rent is 26,250; the fixed floor of 40,000 a year is 3,333.33
        # a month and is far lower. At the second review the index
        # says 1.08 and the landlord has charged 27,000.
        *[
            Invoice(
                lease_id="LS-2018-0056",
                period_start=date(2018, 7, 1),
                period_end=date(2018, 8, 1),
                amount=25_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2018-0056",
                period_start=date(2019, 7, 1),
                period_end=date(2019, 8, 1),
                amount=26_250.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        *[
            Invoice(
                lease_id="LS-2018-0056",
                period_start=date(2020, 7, 1),
                period_end=date(2020, 8, 1),
                amount=27_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(25, 37)
        ],
        # LS-2016-0021: the lease ended on the last day of 2025, so the
        # invoices stop there. The last twelve months of the term carry
        # the ninth escalation, and the rent is 180,000 a year at two
        # and a half percent, so 180,000 x 1.025 to the ninth divided
        # by twelve is 18,732.94 a month.
        *[
            Invoice(
                lease_id="LS-2016-0021",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 2, 1),
                amount=18_732.94,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(109, 121)
        ],
        # LS-2022-0043: the rent-free period runs for months one to
        # three. The first review falls at the end of month fifteen, so
        # months sixteen to twenty-seven carry the first step of five
        # percent and months twenty-eight onwards carry the second.
        #
        # The landlord has run the step from month thirteen instead --
        # a year after the start of the term rather than a year after
        # the end of the free period. Months thirteen, fourteen and
        # fifteen are therefore invoiced at the escalated figure when
        # the lease allows the un-escalated one.
        Invoice(
            lease_id="LS-2022-0043",
            period_start=date(2022, 1, 1),
            period_end=date(2022, 2, 1),
            amount=0.0,
            charge_kind=ChargeKind.BASE_RENT,
            lease_month=1,
        ),
        Invoice(
            lease_id="LS-2022-0043",
            period_start=date(2022, 2, 1),
            period_end=date(2022, 3, 1),
            amount=0.0,
            charge_kind=ChargeKind.BASE_RENT,
            lease_month=2,
        ),
        Invoice(
            lease_id="LS-2022-0043",
            period_start=date(2022, 3, 1),
            period_end=date(2022, 4, 1),
            amount=0.0,
            charge_kind=ChargeKind.BASE_RENT,
            lease_month=3,
        ),
        *[
            Invoice(
                lease_id="LS-2022-0043",
                period_start=date(2022, 4, 1),
                period_end=date(2022, 5, 1),
                amount=12_500.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(4, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2022-0043",
                period_start=date(2023, 1, 1),
                period_end=date(2023, 2, 1),
                amount=13_125.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 16)
        ],
        *[
            Invoice(
                lease_id="LS-2022-0043",
                period_start=date(2023, 4, 1),
                period_end=date(2023, 5, 1),
                amount=13_125.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(16, 28)
        ],
        *[
            Invoice(
                lease_id="LS-2022-0043",
                period_start=date(2024, 4, 1),
                period_end=date(2024, 5, 1),
                amount=13_781.25,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(28, 40)
        ],
        # LS-2023-0018: the base rent is right at 17,500 a month and
        # then 18,025 from month thirteen. The service charge is
        # 2,000 a month under the lease and has been invoiced at
        # 2,100, which the escalation clause does not allow.
        *[
            Invoice(
                lease_id="LS-2023-0018",
                period_start=date(2023, 7, 1),
                period_end=date(2023, 8, 1),
                amount=17_500.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2023-0018",
                period_start=date(2024, 7, 1),
                period_end=date(2024, 8, 1),
                amount=18_025.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        *[
            Invoice(
                lease_id="LS-2023-0018",
                period_start=date(2024, 7, 1),
                period_end=date(2025, 7, 1),
                amount=2_100.0,
                charge_kind=ChargeKind.SERVICE_CHARGE,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        # LS-2025-0093: the lease allows 8,000 a month for the rent
        # and 1,000 a month for the service charge. The rent has been
        # invoiced for months one to ten. Months eleven and twelve
        # carry a service charge invoice and no rent invoice at all --
        # the landlord has not got round to billing the rent for those
        # two months yet.
        *[
            Invoice(
                lease_id="LS-2025-0093",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 2, 1),
                amount=8_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 11)
        ],
        *[
            Invoice(
                lease_id="LS-2025-0093",
                period_start=date(2025, 11, 1),
                period_end=date(2025, 12, 1),
                amount=1_000.0,
                charge_kind=ChargeKind.SERVICE_CHARGE,
                lease_month=month,
            )
            for month in range(11, 13)
        ],
        # LS-2024-0079: the sub-lease allows 5,000 a month, then
        # 5,150 from month thirteen. The landlord has invoiced 5,200
        # from month thirteen.
        *[
            Invoice(
                lease_id="LS-2024-0079",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 2, 1),
                amount=5_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2024-0079",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 2, 1),
                amount=5_200.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
        # LS-2026-0090: the lease that has not reached its review date.
        # It started in the spring and reviews every year, so the first
        # review is still months away. The four months that have run
        # are all at the un-escalated 6,000 a month, which is right.
        *[
            Invoice(
                lease_id="LS-2026-0090",
                period_start=date(2026, 3, 1),
                period_end=date(2026, 4, 1),
                amount=6_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 5)
        ],
        # LS-2023-0061: the small difference. The lease allows 4,000 a
        # month, then 4,080 from month thirteen, and the landlord has
        # invoiced 4,081. The difference is inside the tolerance.
        *[
            Invoice(
                lease_id="LS-2023-0061",
                period_start=date(2023, 1, 1),
                period_end=date(2023, 2, 1),
                amount=4_000.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(1, 13)
        ],
        *[
            Invoice(
                lease_id="LS-2023-0061",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 2, 1),
                amount=4_081.0,
                charge_kind=ChargeKind.BASE_RENT,
                lease_month=month,
            )
            for month in range(13, 25)
        ],
    )

    readings = (
        # The index for the greater-of lease. The reading at the start
        # of the term is the base the rent was fixed on. The reading
        # on the review date is the one the lease asks for, and the
        # reading a month later is a different number that must not be
        # used: it would give a different answer for every month of
        # the year it was wrongly taken from.
        IndexReading(reading_date=date(2018, 7, 1), value=100.0),
        IndexReading(reading_date=date(2019, 7, 1), value=105.0),
        IndexReading(reading_date=date(2019, 8, 1), value=106.5),
        IndexReading(reading_date=date(2020, 7, 1), value=108.0),
        IndexReading(reading_date=date(2020, 8, 1), value=109.2),
        IndexReading(reading_date=date(2021, 7, 1), value=110.0),
    )

    return Book(
        leases=leases,
        invoices=invoices,
        index_readings=readings,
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
