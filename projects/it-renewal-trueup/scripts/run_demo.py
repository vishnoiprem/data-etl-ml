#!/usr/bin/env python3
"""The demo.

A book of licences, and the report on them. The README quotes this
output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tru import (  # noqa: E402
    Assignment,
    Billing,
    Book,
    Contract,
    License,
    Person,
    Policy,
    Usage,
    assess,
    render_report,
)

#: The day the renewal decision is made as at.
AS_AT = date(2026, 6, 1)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        underuse_ratio=0.5,
        peak_ratio=0.9,
        critical_value=6_000.0,
        high_value=2_500.0,
        medium_value=700.0,
        as_at=AS_AT,
        renewal_window_days=90,
        notice_window_days=30,
    )

    contracts = (
        # No notice period: nothing to miss, so no deadline to print.
        Contract(
            contract_id="CT-1001",
            renewal_notice_days=None,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=False,
            job_function="source control",
            department="Engineering",
        ),
        # Sixty days' notice and a ten percent discount for committing
        # early. The deadline falls inside the window.
        Contract(
            contract_id="CT-1002",
            renewal_notice_days=60,
            early_commitment_discount=0.10,
            early_commitment_days=90,
            offers_ramp=True,
            job_function="ci build",
            department="Engineering",
        ),
        # No discount at all, and no ramp. The tool must not invent one.
        Contract(
            contract_id="CT-1003",
            renewal_notice_days=30,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=False,
            job_function="ticketing",
            department="Support",
        ),
        # Thirty days' notice, no discount, and the vendor will ramp.
        Contract(
            contract_id="CT-1004",
            renewal_notice_days=30,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=True,
            job_function="project planning",
            department="Operations",
        ),
        # A true-up licence: the business is billed for what it uses.
        Contract(
            contract_id="CT-1005",
            renewal_notice_days=45,
            early_commitment_discount=0.05,
            early_commitment_days=60,
            offers_ramp=False,
            job_function="api monitoring",
            department="Engineering",
        ),
        # The same job as CT-1007, in the same department. A possible
        # duplicate.
        Contract(
            contract_id="CT-1006",
            renewal_notice_days=None,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=False,
            job_function="team chat",
            department="Support",
        ),
        Contract(
            contract_id="CT-1007",
            renewal_notice_days=30,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=False,
            job_function="team chat",
            department="Support",
        ),
        # Not up for renewal yet: the term runs to December.
        Contract(
            contract_id="CT-1008",
            renewal_notice_days=90,
            early_commitment_discount=0.08,
            early_commitment_days=90,
            offers_ramp=False,
            job_function="expenses",
            department="Finance",
        ),
        # Its own job, so nothing on the book duplicates it.
        Contract(
            contract_id="CT-1009",
            renewal_notice_days=None,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=False,
            job_function="note taking",
            department="Engineering",
        ),
        Contract(
            contract_id="CT-1010",
            renewal_notice_days=None,
            early_commitment_discount=None,
            early_commitment_days=None,
            offers_ramp=False,
            job_function="forms",
            department="Operations",
        ),
    )

    licenses = (
        # Well used. Every seat is held by somebody who is here and who
        # logs in. Nothing to say. Its term runs on past the review
        # date, so it is not a decision to make now.
        License(
            license_id="LIC-2001",
            vendor="GitForge",
            product="GitForge Enterprise",
            contract_id="CT-1001",
            licensed_seats=120,
            unit_price=144.0,
            term_start=date(2025, 7, 1),
            term_end=date(2026, 6, 30),
            billing=Billing.ANNUAL,
        ),
        # Seats held by leavers. This is the licence that quietly costs
        # the money: eighty seats, four of them held by people who left
        # in the middle of last year. The term ended last month, so the
        # decision is now.
        License(
            license_id="LIC-2002",
            vendor="BuildCo",
            product="BuildCo Pipelines",
            contract_id="CT-1002",
            licensed_seats=80,
            unit_price=96.0,
            term_start=date(2025, 5, 15),
            term_end=date(2026, 5, 14),
            billing=Billing.ANNUAL,
            minimum_term_months=12,
        ),
        # A lot of unused seats. Sixty seats are licensed and fifty are
        # assigned to current staff, but only twenty of them ever open
        # it. The term ends in July, and the notice deadline is in a
        # fortnight, so this is the one the business has to act on
        # first.
        License(
            license_id="LIC-2003",
            vendor="Deskline",
            product="Deskline Tickets",
            contract_id="CT-1003",
            licensed_seats=60,
            unit_price=210.0,
            term_start=date(2025, 8, 1),
            term_end=date(2026, 7, 31),
            billing=Billing.ANNUAL,
        ),
        # Nobody uses it at all. Not one login in the period. The term
        # ended last month, so it is running on and being paid for.
        License(
            license_id="LIC-2004",
            vendor="OldBoard",
            product="OldBoard Projects",
            contract_id="CT-1004",
            licensed_seats=25,
            unit_price=288.0,
            term_start=date(2025, 6, 1),
            term_end=date(2026, 5, 31),
            billing=Billing.ANNUAL,
        ),
        # The duplicated pair. Both tools are in use, both do the same
        # job in Support, and both are over-provisioned: twenty of
        # forty-five seats on one and twelve of thirty on the other are
        # ever opened.
        License(
            license_id="LIC-2005",
            vendor="Chatty",
            product="Chatty Business",
            contract_id="CT-1006",
            licensed_seats=45,
            unit_price=120.0,
            term_start=date(2025, 4, 1),
            term_end=date(2026, 3, 31),
            billing=Billing.ANNUAL,
        ),
        License(
            license_id="LIC-2006",
            vendor="TalkDesk",
            product="TalkDesk Team",
            contract_id="CT-1007",
            licensed_seats=30,
            unit_price=135.0,
            term_start=date(2025, 9, 1),
            term_end=date(2026, 8, 31),
            billing=Billing.ANNUAL,
        ),
        # Not up for renewal until December. Fourteen of the forty
        # seats are ever opened. The over-provisioning is still worth
        # knowing, but it is not a decision to make now.
        License(
            license_id="LIC-2007",
            vendor="Spendwise",
            product="Spendwise Expenses",
            contract_id="CT-1008",
            licensed_seats=40,
            unit_price=72.0,
            term_start=date(2025, 12, 1),
            term_end=date(2026, 11, 30),
            billing=Billing.ANNUAL,
        ),
        # A true-up licence billed on what it uses. Twenty seats are
        # licensed and nineteen are ever opened, but because the vendor
        # bills for the seats in use, that one idle seat is never
        # invoiced and there is no money to save by giving it up. The
        # report says so on the licence's own block, so the reader can
        # tell this licence apart from the ones billed for the seats
        # they hold. The usage was also measured in a peak month, so
        # the business should ask what a normal month costs.
        License(
            license_id="LIC-2008",
            vendor="PulseAPI",
            product="PulseAPI Monitor",
            contract_id="CT-1005",
            licensed_seats=20,
            unit_price=400.0,
            term_start=date(2025, 7, 28),
            term_end=date(2026, 7, 27),
            billing=Billing.MONTHLY,
            is_true_up=True,
        ),
        # Small, and only slightly over-provisioned. Up for renewal.
        License(
            license_id="LIC-2009",
            vendor="Notewise",
            product="Notewise Notes",
            contract_id="CT-1009",
            licensed_seats=8,
            unit_price=60.0,
            term_start=date(2025, 8, 1),
            term_end=date(2026, 7, 31),
            billing=Billing.ANNUAL,
        ),
        # Small and clean. Up for renewal, nothing to say.
        License(
            license_id="LIC-2010",
            vendor="Formly",
            product="Formly Forms",
            contract_id="CT-1010",
            licensed_seats=10,
            unit_price=54.0,
            term_start=date(2025, 7, 1),
            term_end=date(2026, 6, 30),
            billing=Billing.ANNUAL,
        ),
    )

    people = (
        Person(person_id="P-001", department="Engineering"),
        Person(person_id="P-002", department="Engineering"),
        Person(person_id="P-003", department="Engineering"),
        Person(person_id="P-004", department="Engineering"),
        # Left in the middle of last year. Two of the seats on the
        # BuildCo licence are still assigned to them.
        Person(
            person_id="P-101",
            department="Engineering",
            left_the_company_on=date(2025, 9, 30),
            status="terminated",
        ),
        Person(
            person_id="P-102",
            department="Engineering",
            left_the_company_on=date(2025, 11, 14),
            status="active",
        ),
        Person(person_id="P-201", department="Support"),
        Person(person_id="P-202", department="Support"),
        Person(person_id="P-301", department="Finance"),
        Person(person_id="P-401", department="Engineering"),
    )

    assignments = (
        # LIC-2001: everybody here, everybody uses it.
        Assignment(
            license_id="LIC-2001",
            holder="P-001",
            seats=60,
            assigned_on=date(2025, 2, 1),
        ),
        Assignment(
            license_id="LIC-2001",
            holder="P-002",
            seats=60,
            assigned_on=date(2025, 2, 1),
        ),
        # LIC-2002: four seats held by leavers, the rest by people who
        # are here. The leaver seats were never released.
        Assignment(
            license_id="LIC-2002",
            holder="P-101",
            seats=3,
            assigned_on=date(2025, 3, 15),
        ),
        Assignment(
            license_id="LIC-2002",
            holder="P-102",
            seats=1,
            assigned_on=date(2025, 3, 15),
        ),
        Assignment(
            license_id="LIC-2002",
            holder="P-003",
            seats=40,
            assigned_on=date(2025, 3, 15),
        ),
        Assignment(
            license_id="LIC-2002",
            holder="P-004",
            seats=36,
            assigned_on=date(2025, 3, 15),
        ),
        # LIC-2003: fifty seats assigned to current staff, and one of
        # them is a team. A team is not a leaver.
        Assignment(
            license_id="LIC-2003",
            holder="P-201",
            seats=25,
            assigned_on=date(2025, 6, 1),
        ),
        Assignment(
            license_id="LIC-2003",
            holder="Support Desk",
            seats=25,
            assigned_on=date(2025, 6, 1),
            is_team=True,
        ),
        # LIC-2004: twenty-five seats, and nobody has ever opened it.
        Assignment(
            license_id="LIC-2004",
            holder="P-301",
            seats=25,
            assigned_on=date(2025, 1, 1),
        ),
        # LIC-2005 and LIC-2006: the duplicated pair.
        Assignment(
            license_id="LIC-2005",
            holder="P-201",
            seats=45,
            assigned_on=date(2025, 4, 1),
        ),
        Assignment(
            license_id="LIC-2006",
            holder="P-202",
            seats=30,
            assigned_on=date(2025, 9, 1),
        ),
        # LIC-2007: not up for renewal yet, but half the seats are idle.
        Assignment(
            license_id="LIC-2007",
            holder="P-301",
            seats=20,
            assigned_on=date(2025, 12, 1),
        ),
        Assignment(
            license_id="LIC-2007",
            holder="P-401",
            seats=20,
            assigned_on=date(2025, 12, 1),
        ),
        # LIC-2008: a true-up licence. Twenty seats are licensed and
        # twenty are assigned, but only fourteen are ever opened.
        Assignment(
            license_id="LIC-2008",
            holder="P-401",
            seats=20,
            assigned_on=date(2025, 3, 1),
        ),
        # LIC-2009: small, with one seat too many.
        Assignment(
            license_id="LIC-2009",
            holder="P-004",
            seats=8,
            assigned_on=date(2025, 7, 1),
        ),
        # LIC-2010: clean.
        Assignment(
            license_id="LIC-2010",
            holder="P-003",
            seats=10,
            assigned_on=date(2025, 8, 1),
        ),
        # A seat that was given back. It is not being paid for now and
        # must not be counted.
        Assignment(
            license_id="LIC-2002",
            holder="P-202",
            seats=2,
            assigned_on=date(2025, 4, 1),
            released_on=date(2025, 10, 1),
        ),
    )

    usage = (
        Usage(
            license_id="LIC-2001",
            period="2025-11",
            active_seats=120,
            events=184_300,
        ),
        Usage(
            license_id="LIC-2002",
            period="2025-11",
            active_seats=76,
            events=41_900,
        ),
        Usage(
            license_id="LIC-2003",
            period="2025-11",
            active_seats=20,
            events=2_150,
        ),
        Usage(
            license_id="LIC-2004",
            period="2025-11",
            active_seats=0,
            events=0,
        ),
        Usage(
            license_id="LIC-2005",
            period="2025-11",
            active_seats=20,
            events=22_400,
        ),
        Usage(
            license_id="LIC-2006",
            period="2025-11",
            active_seats=12,
            events=14_800,
        ),
        Usage(
            license_id="LIC-2007",
            period="2025-11",
            active_seats=14,
            events=3_900,
        ),
        Usage(
            license_id="LIC-2008",
            period="2025-11",
            active_seats=19,
            events=9_600,
            is_peak=True,
        ),
        Usage(
            license_id="LIC-2009",
            period="2025-11",
            active_seats=7,
            events=520,
        ),
        Usage(
            license_id="LIC-2010",
            period="2025-11",
            active_seats=10,
            events=3_100,
        ),
    )

    return Book(
        licenses=licenses,
        assignments=assignments,
        people=people,
        usage=usage,
        contracts=contracts,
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
