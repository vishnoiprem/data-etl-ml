"""The report: what the reader sees."""

from __future__ import annotations

from datetime import date

from cbd.engine import assess
from cbd.model import (
    Book,
    Bond,
    BondType,
    Facility,
    FacilityKind,
    Policy,
    Resolution,
    Severity,
    StockLine,
)
from cbd.report import render_book, render_facilities, render_facility, render_report

AS_AT = date(2026, 3, 31)


def make_facility(
    facility_id: str,
    name: str,
    duty: float,
    face_value: float | None,
    expires_on: date = date(2027, 6, 30),
    renewal_notice_days: int = 60,
    kind: FacilityKind = FacilityKind.BONDED_WAREHOUSE,
) -> Facility:
    """One facility, with a bond unless the face value is None."""
    bond = None
    if face_value is not None:
        bond = Bond(
            bond_number=f"BND-{facility_id}",
            face_value=face_value,
            expires_on=expires_on,
            bond_type=BondType.CONTINUOUS,
            renewal_notice_days=renewal_notice_days,
        )
    return Facility(
        facility_id=facility_id,
        name=name,
        kind=kind,
        stock=(
            StockLine(
                reference=f"INV-{facility_id}",
                description="Test goods",
                duty_value=duty / 0.05,
                duty_rate=0.05,
                quantity=100,
            ),
        ),
        bond=bond,
    )


def build_book() -> Book:
    """A book with one of every kind of facility."""
    return Book(
        facilities=(
            make_facility("BW-001", "Melbourne Road", 11_000.0, 250_000.0),
            make_facility(
                "FTZ-002",
                "Wodonga",
                55_000.0,
                60_000.0,
                kind=FacilityKind.FOREIGN_TRADE_ZONE,
            ),
            make_facility(
                "DD-003",
                "Altona",
                90_000.0,
                105_000.0,
                kind=FacilityKind.DUTY_DEFERRAL,
            ),
            make_facility("BW-004", "Albion Street", 2_750.0, 60_000.0, date(2026, 3, 15)),
            make_facility("FTZ-005", "Tullamarine", 13_000.0, 300_000.0, date(2026, 5, 20)),
            make_facility("DD-006", "Dandenong", 900.0, None),
            make_facility(
                "FTZ-007",
                "Wodonga South",
                600_000.0,
                180_000.0,
                kind=FacilityKind.FOREIGN_TRADE_ZONE,
            ),
            make_facility("BW-008", "Laverton North", 100_000.0, 150_000.0, date(2026, 4, 20)),
        ),
        policy=Policy(as_at=AS_AT),
    )


def section(text: str, heading: str, until: str) -> str:
    """One section of the report, from its heading to the next one."""
    start = text.index(heading)
    end = text.index(until, start)
    return text[start:end]


class TestTheHeadline:
    """The book at the top of the page."""

    def test_it_counts_the_facilities(self) -> None:
        book = build_book()
        text = render_book(assess(book))
        assert "8 bonded facilities" in text

    def test_it_counts_the_covered_and_the_uncovered(self) -> None:
        book = build_book()
        assessments = assess(book)
        covered = sum(
            1 for a in assessments if a.resolution is Resolution.COVERED
        )
        action = len(assessments) - covered
        text = render_book(assessments)
        assert f"{covered} of them are covered by their bond" in text
        assert f"{action} of them need something done about them" in text

    def test_the_worst_severity_is_among_the_facilities_needing_action(self) -> None:
        # BW-001 is covered and its severity says nothing about how
        # urgent the book is. The headline reports the worst thing the
        # business has to do.
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        action = [a for a in assessments if a.resolution is not Resolution.COVERED]
        worst = max(action, key=lambda a: a.risk_amount)
        assert f"the worst of them is {worst.severity.value}" in text

    def test_it_states_the_duty_at_stake_in_the_facilities_needing_action(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        action = [a for a in assessments if a.resolution is not Resolution.COVERED]
        expected = sum(a.duty_at_stake for a in action)
        assert f"{expected:,.2f} of that duty is behind" in text

    def test_it_states_the_uncovered_duty_and_the_unbonded_duty_separately(self) -> None:
        # A facility that never had a bond is not a bond that has
        # fallen short. The two totals answer different questions and
        # must not be added together.
        book = build_book()
        text = render_book(assess(book))
        assert "of duty is standing uncovered by a bond" in text
        assert "of duty is on facilities with no bond behind it at all" in text

    def test_it_states_the_wasted_bond_cost(self) -> None:
        book = build_book()
        text = render_book(assess(book))
        assert "a year is what the book pays for cover it does not need" in text


class TestTheAttentionList:
    """The facilities that need something done."""

    def test_it_lists_the_facilities_needing_action(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = section(render_book(assessments), "WHAT NEEDS ATTENTION", "WHAT TO DO")
        for assessment in assessments:
            if assessment.resolution is Resolution.COVERED:
                assert assessment.facility.facility_id not in text
            else:
                assert assessment.facility.facility_id in text

    def test_the_figure_beside_a_facility_is_the_money_at_risk(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = section(render_book(assessments), "WHAT NEEDS ATTENTION", "WHAT TO DO")
        for assessment in assessments:
            if assessment.resolution is Resolution.COVERED:
                continue
            expected = f"{assessment.risk_amount:,.2f}"
            assert expected in text

    def test_it_says_what_the_figures_are(self) -> None:
        book = build_book()
        text = render_book(assess(book))
        assert "the figures are the money at risk on each facility" in text

    def test_it_names_the_resolution(self) -> None:
        book = build_book()
        text = render_book(assess(book))
        assert "increase the bond" in text
        assert "top up the bond" in text
        assert "pay the duty" in text
        assert "renew the bond" in text


class TestWhatToDo:
    """The advice."""

    def test_a_short_bond_is_told_to_ask_the_surety_for_more(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "does not stand behind the whole duty on the stock" in text
        assert "Ask the surety for 480,000.00 more" in text

    def test_a_top_up_says_that_nothing_is_at_risk(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "stands behind the whole duty on the stock, so nothing is at risk" in text

    def test_an_expired_bond_is_told_that_it_expired(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "expired on 2026-03-15" in text

    def test_a_facility_with_no_bond_says_so(self) -> None:
        # A facility that never had a bond and one whose bond has
        # expired are both "pay the duty", but they are different
        # situations and the report has to tell them apart.
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "There is no bond in force on Dandenong" in text
        assert "The bond on Albion Street expired on 2026-03-15" in text

    def test_a_facility_that_never_had_a_bond_does_not_say_it_expired(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "The bond on Dandenong expired" not in text

    def test_a_renewal_of_an_oversized_bond_says_to_write_it_smaller(self) -> None:
        # The tool says the bond is too big, so it must not then say
        # to renew it at the same face.
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "write it at 14,300.00 rather than 300,000.00" in text

    def test_a_bond_that_is_short_and_due_for_renewal_says_to_do_both(self) -> None:
        book = Book(
            facilities=(
                make_facility(
                    "FTZ-009",
                    "Short And Expiring",
                    100_000.0,
                    50_000.0,
                    date(2026, 5, 20),
                ),
            ),
            policy=Policy(as_at=AS_AT),
        )
        text = render_book(assess(book))
        assert "renewing the bond as it stands would leave the stock" in text


class TestTheOverpaidList:
    """What the business is paying for bond it does not need."""

    def test_it_lists_the_facilities_with_an_excess(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "WHAT IS BEING OVERPAID FOR" in text
        assert "BW-001" in text

    def test_it_gives_the_wasted_money(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_book(assessments)
        assert "a year for nothing" in text

    def test_a_small_excess_is_not_worth_chasing(self) -> None:
        book = Book(
            facilities=(
                make_facility("DD-003", "Altona", 90_000.0, 105_000.0),
            ),
            policy=Policy(as_at=AS_AT),
        )
        text = render_book(assess(book))
        assert "worth knowing about rather than worth chasing the surety" in text


class TestTheFacilityBlock:
    """One facility's block."""

    def test_it_shows_the_bond_and_what_it_has_to_stand_at(self) -> None:
        book = build_book()
        assessments = assess(book)
        facility = next(
            a for a in assessments if a.facility.facility_id == "FTZ-002"
        )
        lines = render_facility(facility, book.policy)
        text = "\n".join(lines)
        assert "bond required   60,500.00" in text
        assert "duty uncovered  0.00" in text
        assert "cover shortfall 500.00" in text

    def test_it_says_none_for_a_facility_with_no_bond(self) -> None:
        book = build_book()
        assessments = assess(book)
        facility = next(
            a for a in assessments if a.facility.facility_id == "DD-006"
        )
        text = "\n".join(render_facility(facility, book.policy))
        assert "bond            none" in text

    def test_it_names_the_scheme_in_words(self) -> None:
        book = build_book()
        assessments = assess(book)
        facility = next(
            a for a in assessments if a.facility.facility_id == "FTZ-002"
        )
        text = "\n".join(render_facility(facility, book.policy))
        assert "scheme          foreign trade zone" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_the_sections(self) -> None:
        book = build_book()
        text = render_report(assess(book), book.policy)
        for heading in (
            "CUSTOMS BOND ADEQUACY",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT IS BEING OVERPAID FOR",
            "WHAT THE RESOLUTIONS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE FACILITIES",
        ):
            assert heading in text

    def test_it_explains_every_resolution(self) -> None:
        book = build_book()
        text = render_report(assess(book), book.policy)
        for resolution in Resolution:
            assert resolution.value in text

    def test_it_explains_every_severity(self) -> None:
        book = build_book()
        text = render_report(assess(book), book.policy)
        for severity in Severity:
            assert severity.value in text

    def test_every_facility_has_a_block(self) -> None:
        book = build_book()
        assessments = assess(book)
        text = render_facilities(assessments, book.policy)
        for assessment in assessments:
            assert f"  {assessment.facility.facility_id}" in text
