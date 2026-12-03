"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

from datetime import date

import pytest

from tru import (
    Assignment,
    Billing,
    BillingBasis,
    Book,
    Contract,
    FindingKind,
    License,
    Person,
    Policy,
    Usage,
    Verdict,
    assess,
    assess_license,
    decision_license_count,
    finding_counts,
    missed_deadlines,
    total_saving,
    total_term_cost,
    verdict_counts,
    worst_severity,
)
from tru.model import Severity

#: The day the tests are written as at. Every test uses this date
#: rather than today's, so the suite does not break tomorrow.
AS_AT = date(2026, 6, 1)


def make_contract(
    contract_id: str = "CT-TEST-0001",
    renewal_notice_days: int | None = 30,
    early_commitment_discount: float | None = None,
    early_commitment_days: int | None = None,
    offers_ramp: bool = False,
    job_function: str = "ticketing",
    department: str = "Support",
) -> Contract:
    """A contract the tests can vary."""
    return Contract(
        contract_id=contract_id,
        renewal_notice_days=renewal_notice_days,
        early_commitment_discount=early_commitment_discount,
        early_commitment_days=early_commitment_days,
        offers_ramp=offers_ramp,
        job_function=job_function,
        department=department,
    )


def make_license(
    license_id: str = "LIC-TEST-0001",
    contract_id: str = "CT-TEST-0001",
    licensed_seats: int = 100,
    unit_price: float = 100.0,
    term_start: date = date(2025, 7, 1),
    term_end: date = date(2026, 6, 30),
    billing: Billing = Billing.ANNUAL,
    auto_renews: bool = True,
    minimum_term_months: int | None = None,
    is_true_up: bool = False,
    vendor: str = "TestVendor",
    product: str = "TestProduct",
) -> License:
    """A licence the tests can vary."""
    return License(
        license_id=license_id,
        vendor=vendor,
        product=product,
        contract_id=contract_id,
        licensed_seats=licensed_seats,
        unit_price=unit_price,
        term_start=term_start,
        term_end=term_end,
        billing=billing,
        auto_renews=auto_renews,
        minimum_term_months=minimum_term_months,
        is_true_up=is_true_up,
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    base = {"as_at": AS_AT, "renewal_window_days": 90}
    base.update(overrides)
    return Policy(**base)  # type: ignore[arg-type]


def book(
    licenses: tuple[License, ...] = (),
    assignments: tuple[Assignment, ...] = (),
    people: tuple[Person, ...] = (),
    usage: tuple[Usage, ...] = (),
    contracts: tuple[Contract, ...] = (),
    **overrides: object,
) -> Book:
    """A book the tests can vary."""
    return Book(
        licenses=licenses,
        assignments=assignments,
        people=people,
        usage=usage,
        contracts=contracts,
        policy=policy(**overrides),
    )


class TestTheLeaverSeats:
    """A seat assigned to somebody who has left."""

    def _book(self) -> Book:
        """A licence with one seat held by a leaver and one by staff."""
        return book(
            licenses=(make_license(licensed_seats=2),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-LEAVER",
                    seats=1,
                    assigned_on=date(2025, 7, 1),
                ),
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=1,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(
                Person(
                    person_id="P-LEAVER",
                    department="Support",
                    left_the_company_on=date(2025, 11, 14),
                    status="terminated",
                ),
                Person(person_id="P-CURRENT", department="Support"),
            ),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=1,
                    events=120,
                ),
            ),
            contracts=(make_contract(),),
        )

    def test_only_the_leavers_seat_is_counted(self):
        """One seat held by a leaver, one by somebody still here.

        The rule has to be scoped to the leavers. Counting both seats
        would double the finding and hide the actual problem.
        """
        assessment = assess_license(
            make_license(licensed_seats=2), self._book()
        )
        assert assessment.held_by_leavers == 1
        assert assessment.held_by_current_staff == 1

    def test_the_finding_is_only_about_the_leavers_seat(self):
        assessment = assess_license(
            make_license(licensed_seats=2), self._book()
        )
        leaver_findings = [
            f
            for f in assessment.findings
            if f.kind is FindingKind.SEAT_HELD_BY_LEAVER
        ]
        assert len(leaver_findings) == 1
        assert leaver_findings[0].seats == 1

    def test_a_team_seat_is_not_a_leaver_seat(self):
        """A team is not a person, and a team does not leave.

        The team here is named after a person who has left, so the
        directory does have an entry for it. Without the team check
        the rule would read the leaving date off that entry and take
        the team's seats away, which would wipe out every shared
        licence on the book.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=5),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-LEAVER",
                    seats=5,
                    assigned_on=date(2025, 7, 1),
                    is_team=True,
                ),
            ),
            people=(
                Person(
                    person_id="P-LEAVER",
                    department="Support",
                    left_the_company_on=date(2025, 11, 14),
                ),
            ),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=5,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=5), the_book)
        assert assessment.held_by_leavers == 0
        assert not any(
            f.kind is FindingKind.SEAT_HELD_BY_LEAVER for f in assessment.findings
        )

    def test_a_leavers_seat_is_not_subtracted_twice_from_the_cut(self):
        """A leaver cannot log in, so their seat is already outside the
        active count.

        Ten seats are licensed, eight of them are in use and two are
        held by people who have left. The two leaver seats are already
        inside the waste, because nobody is using them. Taking them off
        again would tell the business to keep six seats when it needs
        eight, and would cut the saving off twice.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=10, unit_price=100.0),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-LEAVER",
                    seats=2,
                    assigned_on=date(2025, 7, 1),
                ),
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=8,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(
                Person(
                    person_id="P-LEAVER",
                    department="Support",
                    left_the_company_on=date(2025, 11, 14),
                ),
                Person(person_id="P-CURRENT", department="Support"),
            ),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=8,
                    events=900,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0), the_book
        )
        assert assessment.held_by_leavers == 2
        # Two seats for one year at 100.00 a seat, and no more.
        assert assessment.saving_from_cut == pytest.approx(2 * 100.0)

    def test_a_released_assignment_is_not_counted(self):
        """A seat that was given back is not a seat being paid for.

        The seat was given back on the very day the review is done as
        at, so the rule has to treat a release on that day as a
        release. A rule that only released seats given back *before*
        the day would keep counting a seat that has gone.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=2),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-LEAVER",
                    seats=1,
                    assigned_on=date(2025, 7, 1),
                    released_on=AS_AT,
                ),
            ),
            people=(
                Person(
                    person_id="P-LEAVER",
                    department="Support",
                    left_the_company_on=date(2025, 11, 14),
                ),
            ),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=0,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=2), the_book)
        assert assessment.held_by_leavers == 0

    def test_a_person_in_the_directory_with_no_leaving_date_is_still_here(self):
        """The status field drifts; the leaving date is the fact."""
        the_book = book(
            licenses=(make_license(licensed_seats=1),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=1,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(
                Person(
                    person_id="P-CURRENT",
                    department="Support",
                    status="terminated",
                ),
            ),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=1,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=1), the_book)
        assert assessment.held_by_leavers == 0


class TestTheUnusedSeats:
    """A seat assigned to somebody who never logged in."""

    def _book(self) -> Book:
        """A licence with eight seats assigned and two in use.

        Two of eight is well under the business's half-used line, so
        this is a licence that counts as underused.
        """
        return book(
            licenses=(make_license(licensed_seats=8),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=8,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=2,
                    events=200,
                ),
            ),
            contracts=(make_contract(),),
        )

    def test_the_six_unused_seats_are_a_finding(self):
        """Assignment and usage are different measures.

        Eight seats are assigned. Two people used the product. The
        other six are seats the business is paying for and nobody
        needs.
        """
        assessment = assess_license(make_license(licensed_seats=8), self._book())
        unused = [
            f
            for f in assessment.findings
            if f.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED
        ]
        assert len(unused) == 1
        assert unused[0].seats == 6

    def test_the_finding_is_worth_the_six_seats(self):
        assessment = assess_license(make_license(licensed_seats=8), self._book())
        unused = [
            f
            for f in assessment.findings
            if f.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED
        ]
        assert unused[0].amount == pytest.approx(6 * 100.0)

    def test_a_licence_used_above_the_share_is_not_called_underused(self):
        """The business sets the share at which a licence counts as
        underused.

        Seven of eight seats in use is one seat spare. Calling that
        underused would put every slightly untidy licence on the
        report and teach the reader to ignore the list.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=8),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=8,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=7,
                    events=200,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=8), the_book)
        assert not any(
            f.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED
            for f in assessment.findings
        )

    def test_the_seats_above_the_share_are_not_money(self):
        """The share decides whether the licence is worth chasing.

        One spare seat on a well-used tool is not worth the renewal
        conversation, and claiming it would put every untidy licence
        on the report and teach the reader to ignore the list. The
        licence renews as it is and carries no money.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=8),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=8,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=7,
                    events=200,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=8), the_book)
        assert assessment.saving_from_cut == pytest.approx(0.0)
        assert assessment.verdict is Verdict.RENEW
        assert assessment.severity is Severity.NONE

    def test_a_licence_with_no_usage_record_is_not_a_licence_nobody_uses(self):
        """Nobody has measured it. That is not the same as nobody using it."""
        the_book = book(
            licenses=(make_license(licensed_seats=8),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=8,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=8), the_book)
        assert not any(
            f.kind is FindingKind.NO_ACTIVE_USERS for f in assessment.findings
        )
        assert not any(
            f.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED for f in assessment.findings
        )

    def test_a_licence_nobody_uses_is_a_finding(self):
        the_book = book(
            licenses=(make_license(licensed_seats=12),),
            assignments=(),
            people=(),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=0,
                    events=0,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=12), the_book)
        nobody = [
            f for f in assessment.findings if f.kind is FindingKind.NO_ACTIVE_USERS
        ]
        assert len(nobody) == 1

    def test_a_licence_nobody_uses_is_not_reported_twice_over(self):
        """One problem, one finding.

        When nobody used the product at all, the finding that says so
        covers every seat. Saying it a second time as "unused seats"
        would put the same money on the book twice.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=12),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=12,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=0,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=12), the_book)
        assert len(assessment.findings) == 1
        assert assessment.findings[0].kind is FindingKind.NO_ACTIVE_USERS

    def test_a_licence_with_no_seats_assigned_is_still_worth_money(self):
        """Nobody holds a seat, and the licence is still being billed.

        The unused entitlement is the money. A licence with no
        assignments is not a licence with nothing at stake.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=12, unit_price=50.0),),
            assignments=(),
            people=(),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=0,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(
            make_license(licensed_seats=12, unit_price=50.0), the_book
        )
        assert assessment.saving_from_cut == pytest.approx(12 * 50.0)
        assert assessment.amount_at_stake > 0.0

    def test_the_money_is_counted_on_the_licensed_seats_not_the_assigned_ones(self):
        """Twelve seats are licensed, four of them are used, and not one
        of them is assigned to anybody.

        The business is billed for twelve seats and uses four. The
        eight it does not use are the money. Counting the waste
        against the assigned seats instead would count it against
        nothing at all, because there are no assignments, and would say
        the licence was worth nothing.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=12, unit_price=50.0),),
            assignments=(),
            people=(),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=4,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(
            make_license(licensed_seats=12, unit_price=50.0), the_book
        )
        assert assessment.saving_from_cut == pytest.approx(8 * 50.0)
        unused = [
            f
            for f in assessment.findings
            if f.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED
        ]
        assert len(unused) == 1
        assert unused[0].seats == 8


class TestTheRampAndTheCut:
    """Two ways of shrinking the same licence."""

    def _book(self, offers_ramp: bool) -> Book:
        """Ten seats licensed, ten assigned, three in use."""
        return book(
            licenses=(make_license(licensed_seats=10, unit_price=100.0),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=3,
                ),
            ),
            contracts=(make_contract(offers_ramp=offers_ramp),),
        )

    def test_the_ramp_and_the_cut_are_on_the_same_seats(self):
        """Seven seats go either way. The ramp saves half of the cut.

        A ramp that saved exactly the same as an outright cut would
        not be worth reading about, and the two options have to be
        measured on the same licence and the same seats for the
        comparison to mean anything.
        """
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0),
            self._book(offers_ramp=True),
        )
        assert assessment.saving_from_cut == pytest.approx(7 * 100.0)
        assert assessment.saving_from_ramp == pytest.approx(3.5 * 100.0)

    def test_there_is_no_ramp_figure_where_the_vendor_offers_no_ramp(self):
        """There is no such number, so the tool does not print one."""
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0),
            self._book(offers_ramp=False),
        )
        assert assessment.saving_from_ramp is None

    def test_a_licence_with_a_ramp_is_ramped_down(self):
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0),
            self._book(offers_ramp=True),
        )
        assert assessment.verdict is Verdict.RAMP

    def test_a_licence_without_a_ramp_is_cut(self):
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0),
            self._book(offers_ramp=False),
        )
        assert assessment.verdict is Verdict.CUT


class TestTheRenewalWindow:
    """A licence that is not up for renewal yet."""

    def _book(self) -> Book:
        """One licence up for renewal and one with months to run."""
        return book(
            licenses=(
                make_license(
                    license_id="LIC-DUE",
                    licensed_seats=10,
                    unit_price=100.0,
                    term_end=date(2026, 6, 30),
                ),
                make_license(
                    license_id="LIC-LATER",
                    licensed_seats=10,
                    unit_price=100.0,
                    term_start=date(2025, 12, 1),
                    term_end=date(2026, 11, 30),
                ),
            ),
            assignments=(
                Assignment(
                    license_id="LIC-DUE",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
                Assignment(
                    license_id="LIC-LATER",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 12, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-DUE",
                    period="2025-11",
                    active_seats=4,
                ),
                Usage(
                    license_id="LIC-LATER",
                    period="2025-11",
                    active_seats=4,
                ),
            ),
            contracts=(make_contract(),),
        )

    def test_a_licence_with_months_to_run_is_not_a_decision(self):
        assessments = assess(self._book())
        later = [a for a in assessments if a.license.license_id == "LIC-LATER"][0]
        assert later.up_for_renewal is False
        assert later.verdict is Verdict.NOT_YET

    def test_its_over_provisioning_is_still_reported(self):
        """Two different findings, not one merged one.

        The over-provisioning is still worth knowing six months early.
        Hiding it until the renewal would lose the business the
        chance to give the seats back in time.
        """
        assessments = assess(self._book())
        later = [a for a in assessments if a.license.license_id == "LIC-LATER"][0]
        assert any(
            f.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED for f in later.findings
        )

    def test_it_is_not_in_the_saving(self):
        """There is no decision to take on it, so there is no saving."""
        assessments = assess(self._book())
        later = [a for a in assessments if a.license.license_id == "LIC-LATER"][0]
        due = [a for a in assessments if a.license.license_id == "LIC-DUE"][0]
        assert decision_license_count(assessments) == 1
        assert total_saving(assessments) == pytest.approx(due.amount_at_stake)

    def test_a_licence_with_nothing_wrong_is_renewed_as_it_is(self):
        the_book = book(
            licenses=(make_license(licensed_seats=10),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=10,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=10), the_book)
        assert assessment.verdict is Verdict.RENEW
        assert assessment.findings == ()


class TestTheNoticeDeadline:
    """When the business has to decide."""

    def test_the_deadline_is_counted_back_from_the_end_of_the_term(self):
        """Not from the start.

        The notice is what stops the term rolling on, so the deadline
        is the last day before the term ends. Counting from the start
        would give a date a year early.
        """
        the_book = book(
            licenses=(
                make_license(
                    term_start=date(2025, 7, 1),
                    term_end=date(2026, 6, 30),
                ),
            ),
            contracts=(make_contract(renewal_notice_days=60),),
        )
        assessment = assess_license(
            make_license(term_start=date(2025, 7, 1), term_end=date(2026, 6, 30)),
            the_book,
        )
        assert assessment.notice_deadline == date(2026, 5, 1)

    def test_there_is_no_deadline_where_the_contract_says_nothing(self):
        """Nothing to miss, so no deadline to invent."""
        the_book = book(
            licenses=(make_license(),),
            contracts=(make_contract(renewal_notice_days=None),),
        )
        assessment = assess_license(make_license(), the_book)
        assert assessment.notice_deadline is None
        assert assessment.days_to_deadline is None

    def test_there_is_no_deadline_where_the_book_has_no_contract(self):
        the_book = book(licenses=(make_license(),), contracts=())
        assessment = assess_license(make_license(), the_book)
        assert assessment.notice_deadline is None

    def test_the_days_to_the_deadline_are_counted_from_the_review_date(self):
        the_book = book(
            licenses=(
                make_license(
                    term_start=date(2025, 7, 1),
                    term_end=date(2026, 6, 30),
                ),
            ),
            contracts=(make_contract(renewal_notice_days=60),),
        )
        assessment = assess_license(
            make_license(term_start=date(2025, 7, 1), term_end=date(2026, 6, 30)),
            the_book,
        )
        assert assessment.days_to_deadline == (date(2026, 5, 1) - AS_AT).days

    def test_a_missed_deadline_is_still_a_deadline(self):
        """The point is to tell the reader it has gone."""
        the_book = book(
            licenses=(
                make_license(
                    term_start=date(2025, 6, 1),
                    term_end=date(2026, 5, 31),
                ),
            ),
            contracts=(make_contract(renewal_notice_days=30),),
        )
        assessments = assess(the_book)
        assert len(missed_deadlines(assessments, policy())) == 1
        assert assessments[0].notice_deadline == date(2026, 5, 1)
        assert assessments[0].days_to_deadline < 0


class TestTheCommitmentDiscount:
    """The discount for committing early."""

    def test_the_discount_is_counted_where_the_contract_offers_one(self):
        """The discount is on the seats the business renews.

        The licence is licensed for ten seats and three of them are
        used. The business renews for three, and commits early for
        three, so the discount is on three seats and not ten.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=10, unit_price=100.0),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=3,
                ),
            ),
            contracts=(
                make_contract(early_commitment_discount=0.10, early_commitment_days=90),
            ),
        )
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0), the_book
        )
        # Three seats kept, at 100.00 a seat for a year, less ten
        # percent.
        assert assessment.saving_from_discount == pytest.approx(3 * 100.0 * 0.10)

    def test_there_is_no_discount_where_the_contract_offers_none(self):
        """A discount that is not in the contract is money that does
        not exist."""
        the_book = book(
            licenses=(make_license(licensed_seats=10, unit_price=100.0),),
            contracts=(make_contract(early_commitment_discount=None),),
        )
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=100.0), the_book
        )
        assert assessment.saving_from_discount is None

    def test_a_zero_discount_is_not_a_discount(self):
        the_book = book(
            licenses=(make_license(),),
            contracts=(make_contract(early_commitment_discount=0.0),),
        )
        assessment = assess_license(make_license(), the_book)
        assert assessment.saving_from_discount is None


class TestTheDuplicates:
    """Two licences doing the same job."""

    def _book(self) -> Book:
        return book(
            licenses=(
                make_license(
                    license_id="LIC-A",
                    contract_id="CT-A",
                    product="Tool A",
                ),
                make_license(
                    license_id="LIC-B",
                    contract_id="CT-B",
                    product="Tool B",
                ),
            ),
            usage=(
                Usage(license_id="LIC-A", period="2025-11", active_seats=10),
                Usage(license_id="LIC-B", period="2025-11", active_seats=8),
            ),
            contracts=(
                make_contract(
                    contract_id="CT-A",
                    job_function="chat",
                    department="Support",
                ),
                make_contract(
                    contract_id="CT-B",
                    job_function="chat",
                    department="Support",
                ),
            ),
        )

    def test_both_licences_are_flagged(self):
        assessments = assess(self._book())
        for assessment in assessments:
            assert any(
                f.kind is FindingKind.POSSIBLE_DUPLICATE for f in assessment.findings
            )

    def test_the_flag_carries_no_money(self):
        """It is a flag, not a decision.

        The tool cannot know whether two teams genuinely need two
        tools, so it must not put a saving on the book for it.
        """
        assessments = assess(self._book())
        for assessment in assessments:
            flags = [
                f for f in assessment.findings if f.kind is FindingKind.POSSIBLE_DUPLICATE
            ]
            assert flags[0].amount is None

    def test_a_licence_nobody_uses_is_not_a_duplicate(self):
        the_book = self._book()
        the_book = Book(
            licenses=the_book.licenses,
            assignments=the_book.assignments,
            people=the_book.people,
            usage=(
                Usage(license_id="LIC-A", period="2025-11", active_seats=10),
                Usage(license_id="LIC-B", period="2025-11", active_seats=0),
            ),
            contracts=the_book.contracts,
            policy=the_book.policy,
        )
        assessments = assess(the_book)
        only_a = [a for a in assessments if a.license.license_id == "LIC-A"][0]
        assert not any(
            f.kind is FindingKind.POSSIBLE_DUPLICATE for f in only_a.findings
        )

    def test_two_licences_in_different_departments_are_not_duplicates(self):
        the_book = self._book()
        the_book = Book(
            licenses=the_book.licenses,
            assignments=the_book.assignments,
            people=the_book.people,
            usage=the_book.usage,
            contracts=(
                make_contract(
                    contract_id="CT-A",
                    job_function="chat",
                    department="Support",
                ),
                make_contract(
                    contract_id="CT-B",
                    job_function="chat",
                    department="Finance",
                ),
            ),
            policy=the_book.policy,
        )
        assessments = assess(the_book)
        for assessment in assessments:
            assert not any(
                f.kind is FindingKind.POSSIBLE_DUPLICATE for f in assessment.findings
            )


class TestThePeak:
    """A licence billed on a peak."""

    def test_a_peak_is_flagged(self):
        the_book = book(
            licenses=(make_license(licensed_seats=20),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=20,
                    is_peak=True,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=20), the_book)
        assert any(f.kind is FindingKind.PEAK_BILLED for f in assessment.findings)

    def test_a_peak_licence_is_renegotiated_not_cut(self):
        the_book = book(
            licenses=(make_license(licensed_seats=20),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=20,
                    is_peak=True,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(licensed_seats=20), the_book)
        assert assessment.verdict is Verdict.RENEGOTIATE


class TestTheSeverity:
    """How much a licence is worth worrying about."""

    def test_the_band_is_cut_on_the_money_not_the_rate(self):
        """The band has to be about the size of the problem.

        A usage rate is a fraction by construction, so a band cut on
        the rate would call a licence with nine tenths of its seats
        idle "low" and would be measuring how careless the business
        has been rather than how much money is in it.
        """
        the_book = book(
            licenses=(make_license(licensed_seats=10, unit_price=1_000.0),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=1,
                ),
            ),
            contracts=(make_contract(),),
            critical_value=5_000.0,
            high_value=2_000.0,
            medium_value=500.0,
        )
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=1_000.0), the_book
        )
        # Nine seats idle, at 1,000.00 a seat for a year.
        assert assessment.amount_at_stake == pytest.approx(9_000.0)
        assert assessment.severity is Severity.CRITICAL

    def test_a_small_saving_is_low(self):
        """Six seats at ten pounds a seat is sixty pounds, and sixty
        pounds is worth knowing about."""
        the_book = book(
            licenses=(make_license(licensed_seats=10, unit_price=10.0),),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=4,
                ),
            ),
            contracts=(make_contract(),),
            critical_value=5_000.0,
            high_value=2_000.0,
            medium_value=500.0,
        )
        assessment = assess_license(
            make_license(licensed_seats=10, unit_price=10.0), the_book
        )
        assert assessment.amount_at_stake == pytest.approx(6 * 10.0)
        assert assessment.severity is Severity.LOW

    def test_a_licence_with_nothing_wrong_is_none(self):
        the_book = book(
            licenses=(make_license(),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2025-11",
                    active_seats=100,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(make_license(), the_book)
        assert assessment.severity is Severity.NONE


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> Book:
        """One clean, one over-provisioned, one not yet due."""
        return book(
            licenses=(
                make_license(
                    license_id="LIC-CLEAN",
                    licensed_seats=10,
                    unit_price=100.0,
                    term_end=date(2026, 6, 30),
                ),
                make_license(
                    license_id="LIC-WASTE",
                    licensed_seats=10,
                    unit_price=100.0,
                    term_end=date(2026, 6, 30),
                ),
                make_license(
                    license_id="LIC-LATER",
                    licensed_seats=10,
                    unit_price=100.0,
                    term_start=date(2025, 12, 1),
                    term_end=date(2026, 11, 30),
                ),
            ),
            assignments=(
                Assignment(
                    license_id="LIC-CLEAN",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
                Assignment(
                    license_id="LIC-WASTE",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 7, 1),
                ),
                Assignment(
                    license_id="LIC-LATER",
                    holder="P-CURRENT",
                    seats=10,
                    assigned_on=date(2025, 12, 1),
                ),
            ),
            people=(Person(person_id="P-CURRENT", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-CLEAN", period="2025-11", active_seats=10
                ),
                Usage(
                    license_id="LIC-WASTE", period="2025-11", active_seats=4
                ),
                Usage(
                    license_id="LIC-LATER", period="2025-11", active_seats=4
                ),
            ),
            contracts=(make_contract(),),
        )

    def test_the_saving_covers_the_licences_up_for_renewal(self):
        assessments = assess(self._book())
        assert decision_license_count(assessments) == 2

    def test_the_saving_is_the_sum_of_the_per_licence_money(self):
        """The headline and the rows have to reconcile.

        A reader who adds up the rows and gets a different number
        from the headline has been told one thing and shown another.
        """
        assessments = assess(self._book())
        expected = sum(
            a.amount_at_stake
            for a in assessments
            if a.up_for_renewal and a.amount_at_stake > 0.0
        )
        assert total_saving(assessments) == pytest.approx(expected)

    def test_the_term_cost_covers_every_licence(self):
        """The whole book, not just the ones up for renewal.

        The business is paying for all of them until their terms end.
        """
        assessments = assess(self._book())
        assert total_term_cost(assessments) == pytest.approx(
            sum(a.term_cost for a in assessments)
        )
        assert total_term_cost(assessments) > total_saving(assessments)

    def test_the_verdict_counts_cover_the_whole_book(self):
        assessments = assess(self._book())
        counts = verdict_counts(assessments)
        assert sum(counts.values()) == len(assessments)

    def test_the_finding_counts_are_of_findings(self):
        assessments = assess(self._book())
        counts = finding_counts(assessments)
        assert sum(counts.values()) == sum(
            len(a.findings) for a in assessments
        )

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE


class TestTheTermCost:
    """What a licence costs."""

    def test_the_term_cost_is_the_seats_for_the_whole_term(self):
        """A yearly licence is twelve months of seats, not one month's."""
        the_book = book(
            licenses=(
                make_license(
                    licensed_seats=10,
                    unit_price=100.0,
                    term_start=date(2025, 7, 1),
                    term_end=date(2026, 6, 30),
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(
            make_license(
                licensed_seats=10,
                unit_price=100.0,
                term_start=date(2025, 7, 1),
                term_end=date(2026, 6, 30),
            ),
            the_book,
        )
        assert assessment.term_cost == pytest.approx(10 * 100.0)

    def test_a_monthly_billed_licence_costs_the_same_for_the_term(self):
        """The money goes out in twelve pieces, but the term is a year."""
        annual = make_license(
            licensed_seats=10,
            unit_price=100.0,
            billing=Billing.ANNUAL,
        )
        monthly = make_license(
            licensed_seats=10,
            unit_price=100.0,
            billing=Billing.MONTHLY,
        )
        the_book = book(
            licenses=(annual, monthly),
            contracts=(make_contract(),),
        )
        a = assess_license(annual, the_book)
        b = assess_license(monthly, the_book)
        assert a.term_cost == pytest.approx(b.term_cost)


class TestTheTrueUpBasis:
    """A licence billed on what it uses rather than on what it holds.

    These licences look the same on the invoice as any other seat
    licence, and they are not. The vendor bills for the seats that were
    actually used, so an idle seat is never invoiced and there is
    nothing to save by giving it up. The whole point of the tool here
    is to keep the two apart: a reader who is told a true-up licence
    has nine thousand pounds of waste on it will go looking for a
    saving that no invoice will ever deliver.
    """

    def _true_up_book(self) -> Book:
        """A book with one true-up licence, mostly unused."""
        the_license = make_license(
            license_id="LIC-TEST-0001",
            licensed_seats=100,
            unit_price=100.0,
            is_true_up=True,
        )
        return book(
            licenses=(the_license,),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-001",
                    seats=10,
                    assigned_on=date(2025, 1, 1),
                ),
            ),
            people=(Person(person_id="P-001", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2026-05",
                    active_seats=10,
                    events=500,
                ),
            ),
            contracts=(make_contract(),),
        )

    def test_an_unused_seat_on_a_true_up_licence_saves_nothing(self):
        """The vendor never invoiced for the idle seats, so there is
        no saving to be had."""
        the_book = self._true_up_book()
        assessment = assess_license(the_book.licenses[0], the_book)
        assert assessment.saving_from_cut == 0.0
        assert assessment.amount_at_stake == 0.0

    def test_a_true_up_licence_is_not_reported_as_having_waste(self):
        """No finding may claim money on a licence billed on usage."""
        the_book = self._true_up_book()
        assessment = assess_license(the_book.licenses[0], the_book)
        assert not [
            finding
            for finding in assessment.findings
            if finding.amount is not None and finding.amount > 0.0
        ]

    def test_a_true_up_licence_costs_only_the_seats_it_used(self):
        """Ten seats used at a hundred each is a thousand, not ten
        thousand."""
        the_book = self._true_up_book()
        assessment = assess_license(the_book.licenses[0], the_book)
        assert assessment.term_cost == pytest.approx(10 * 100.0)

    def test_an_ordinary_licence_still_charges_for_the_seats_it_holds(self):
        """The fix must not change how an ordinary licence is read."""
        the_license = make_license(
            license_id="LIC-TEST-0001",
            licensed_seats=100,
            unit_price=100.0,
            is_true_up=False,
        )
        the_book = book(
            licenses=(the_license,),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-001",
                    seats=10,
                    assigned_on=date(2025, 1, 1),
                ),
            ),
            people=(Person(person_id="P-001", department="Support"),),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2026-05",
                    active_seats=10,
                    events=500,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(the_license, the_book)
        assert assessment.saving_from_cut == pytest.approx(90 * 100.0)
        assert assessment.term_cost == pytest.approx(100 * 100.0)

    def test_the_tool_says_which_basis_a_licence_is_on(self):
        """A reader has to be able to tell the two kinds apart."""
        the_book = self._true_up_book()
        assessment = assess_license(the_book.licenses[0], the_book)
        assert assessment.billed_on is BillingBasis.USAGE

    def test_a_true_up_licence_with_nobody_using_it_costs_nothing(self):
        """Nothing used means nothing invoiced, so there is no money
        in it and no figure to print."""
        the_license = make_license(
            license_id="LIC-TEST-0001",
            licensed_seats=25,
            unit_price=288.0,
            is_true_up=True,
        )
        the_book = book(
            licenses=(the_license,),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2026-05",
                    active_seats=0,
                    events=0,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(the_license, the_book)
        assert assessment.term_cost == 0.0
        assert assessment.amount_at_stake == 0.0
        for finding in assessment.findings:
            assert finding.amount is None

    def test_a_true_up_licence_is_not_told_to_be_cut(self):
        """There is no seat count to bring down, so there is nothing
        to cut and no money to save by cutting it."""
        the_license = make_license(
            license_id="LIC-TEST-0001",
            licensed_seats=100,
            unit_price=100.0,
            is_true_up=True,
        )
        the_book = book(
            licenses=(the_license,),
            assignments=(
                Assignment(
                    license_id="LIC-TEST-0001",
                    holder="P-001",
                    seats=5,
                    assigned_on=date(2025, 1, 1),
                ),
            ),
            people=(
                Person(
                    person_id="P-001",
                    department="Support",
                    left_the_company_on=date(2026, 1, 1),
                ),
            ),
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2026-05",
                    active_seats=10,
                    events=500,
                ),
            ),
            contracts=(make_contract(),),
        )
        assessment = assess_license(the_license, the_book)
        assert assessment.verdict is Verdict.RENEW
        assert assessment.amount_at_stake == 0.0


class TestTheSeatsAreOnlyCountedOnce:
    """A seat must be claimed by one finding and one finding only.

    Two findings that both carry the same seat put the same money on
    the book twice, so the total the reader is shown is bigger than
    the money the business can actually get back. The saving is
    worked out from the seats, so the findings have to add up to it.
    """

    def _book_with_leavers(
        self,
        licensed_seats: int,
        active_seats: int,
        people: int,
        leavers: int,
    ) -> Book:
        """A licence with some seats held by leavers and the rest in use."""
        people_on_the_book = tuple(
            Person(
                person_id=f"P-{index:03d}",
                department="Support",
                left_the_company_on=(
                    date(2026, 1, 1) if index <= leavers else None
                ),
                status="terminated" if index <= leavers else "active",
            )
            for index in range(1, people + 1)
        )
        assignments = tuple(
            Assignment(
                license_id="LIC-TEST-0001",
                holder=f"P-{index:03d}",
                seats=1,
                assigned_on=date(2025, 7, 1),
            )
            for index in range(1, people + 1)
        )
        return book(
            licenses=(make_license(licensed_seats=licensed_seats),),
            assignments=assignments,
            people=people_on_the_book,
            usage=(
                Usage(
                    license_id="LIC-TEST-0001",
                    period="2026-05",
                    active_seats=active_seats,
                    events=10,
                ),
            ),
            contracts=(make_contract(),),
        )

    def test_the_findings_add_up_to_the_saving(self):
        """Nobody uses the product at all, and two seats are leavers'.

        The leaver finding claims its two seats and the nobody-uses
        finding claims the rest. Between them they have to add up to
        the saving, because that is the money the business can get
        back by giving the licence up.
        """
        the_license = make_license(licensed_seats=10)
        the_book = self._book_with_leavers(
            licensed_seats=10, active_seats=0, people=2, leavers=2
        )
        assessment = assess_license(the_license, the_book)

        claimed = sum(
            finding.amount for finding in assessment.findings
            if finding.amount is not None
        )
        assert claimed == pytest.approx(assessment.saving_from_cut)

    def test_the_nobody_uses_finding_does_not_claim_the_leavers_seats(self):
        """The leaver seats are claimed by the leaver finding.

        The nobody-uses finding says the whole licence is paid for and
        nobody opens it. If it also carried the leaver seats, the
        reader would be shown the same money twice.
        """
        the_license = make_license(licensed_seats=10)
        the_book = self._book_with_leavers(
            licensed_seats=10, active_seats=0, people=2, leavers=2
        )
        assessment = assess_license(the_license, the_book)

        nobody_uses = [
            finding
            for finding in assessment.findings
            if finding.kind is FindingKind.NO_ACTIVE_USERS
        ]
        assert len(nobody_uses) == 1
        assert nobody_uses[0].seats == 8

    def test_the_unused_seats_sentence_adds_up_to_the_seats_it_claims(self):
        """The sentence is split into two numbers and they are added.

        Five seats are wasted. The sentence says how many of them are
        assigned to somebody who never opened the product and how
        many were never assigned to anybody. Those two numbers have
        to add up to the five, because the reader is going to add
        them up.
        """
        the_license = make_license(licensed_seats=10)
        the_book = self._book_with_leavers(
            licensed_seats=10, active_seats=3, people=7, leavers=2
        )
        assessment = assess_license(the_license, the_book)

        unused = [
            finding
            for finding in assessment.findings
            if finding.kind is FindingKind.SEAT_ASSIGNED_BUT_UNUSED
        ]
        assert len(unused) == 1
        finding = unused[0]
        assert finding.seats == 5

        # The two numbers the sentence puts in front of the reader.
        assert "2 of them are assigned to people who are still here" in (
            finding.reason_text
        )
        assert "3 were never assigned to anybody" in finding.reason_text
