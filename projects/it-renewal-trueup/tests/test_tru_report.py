"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
a licence labelled one way and told to do another, and a figure that is
not available on a licence where it cannot be.
"""

from __future__ import annotations

from datetime import date

from tru import (
    Assignment,
    Billing,
    Book,
    Contract,
    License,
    Person,
    Policy,
    Usage,
    Verdict,
    assess,
    render_book,
    render_license,
    render_licenses,
    render_report,
)

#: The day the tests are written as at.
AS_AT = date(2026, 6, 1)


def make_contract(
    contract_id: str = "CT-RPT-0001",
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
    license_id: str,
    licensed_seats: int = 10,
    unit_price: float = 100.0,
    contract_id: str = "CT-RPT-0001",
    term_start: date = date(2025, 7, 1),
    term_end: date = date(2026, 6, 30),
    product: str = "TestProduct",
) -> License:
    """A licence the tests can vary."""
    return License(
        license_id=license_id,
        vendor="TestVendor",
        product=product,
        contract_id=contract_id,
        licensed_seats=licensed_seats,
        unit_price=unit_price,
        term_start=term_start,
        term_end=term_end,
        billing=Billing.ANNUAL,
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    base = {"as_at": AS_AT, "renewal_window_days": 90}
    base.update(overrides)
    return Policy(**base)  # type: ignore[arg-type]


def build_book() -> Book:
    """A book with one of everything."""
    licenses = (
        make_license("LIC-RPT-0001", licensed_seats=10, contract_id="CT-RPT-0001"),
        # Over-provisioned and up for renewal.
        make_license("LIC-RPT-0002", licensed_seats=10, contract_id="CT-RPT-0002"),
        # Nobody uses it at all.
        make_license("LIC-RPT-0003", licensed_seats=10, contract_id="CT-RPT-0003"),
        # Not up for renewal yet.
        make_license(
            "LIC-RPT-0004",
            contract_id="CT-RPT-0004",
            term_start=date(2025, 12, 1),
            term_end=date(2026, 11, 30),
        ),
    )
    assignments = (
        Assignment(
            license_id="LIC-RPT-0001",
            holder="P-001",
            seats=10,
            assigned_on=date(2025, 7, 1),
        ),
        Assignment(
            license_id="LIC-RPT-0002",
            holder="P-001",
            seats=10,
            assigned_on=date(2025, 7, 1),
        ),
        Assignment(
            license_id="LIC-RPT-0003",
            holder="P-001",
            seats=10,
            assigned_on=date(2025, 7, 1),
        ),
        Assignment(
            license_id="LIC-RPT-0004",
            holder="P-001",
            seats=10,
            assigned_on=date(2025, 12, 1),
        ),
        # A seat held by somebody who has left, on the over-provisioned
        # licence.
        Assignment(
            license_id="LIC-RPT-0002",
            holder="P-002",
            seats=1,
            assigned_on=date(2025, 7, 1),
        ),
    )
    people = (
        Person(person_id="P-001", department="Support"),
        Person(
            person_id="P-002",
            department="Support",
            left_the_company_on=date(2025, 11, 14),
        ),
    )
    usage = (
        Usage(license_id="LIC-RPT-0001", period="2025-11", active_seats=10),
        Usage(license_id="LIC-RPT-0002", period="2025-11", active_seats=4),
        Usage(license_id="LIC-RPT-0003", period="2025-11", active_seats=0),
        Usage(license_id="LIC-RPT-0004", period="2025-11", active_seats=4),
    )
    contracts = (
        make_contract("CT-RPT-0001", job_function="forms"),
        make_contract(
            "CT-RPT-0002", renewal_notice_days=60, job_function="ticketing"
        ),
        make_contract(
            "CT-RPT-0003",
            renewal_notice_days=None,
            job_function="project planning",
        ),
        make_contract("CT-RPT-0004", job_function="expenses"),
    )
    return Book(
        licenses=licenses,
        assignments=assignments,
        people=people,
        usage=usage,
        contracts=contracts,
        policy=policy(),
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_licences(self):
        assessments = assess(build_book())
        text = render_book(assessments, policy())
        assert f"{len(assessments)} licences on the book" in text

    def test_it_counts_the_licences_up_for_renewal(self):
        assessments = assess(build_book())
        due = sum(1 for a in assessments if a.up_for_renewal)
        text = render_book(assessments, policy())
        assert f"{due} of them are up for renewal now" in text

    def test_it_counts_the_licences_that_are_not_a_decision_yet(self):
        assessments = assess(build_book())
        later = sum(
            1 for a in assessments if a.verdict is Verdict.NOT_YET
        )
        text = render_book(assessments, policy())
        assert f"{later} of them are not a decision yet" in text

    def test_the_totals_say_how_many_licences_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.

        The saving covers the licences up for renewal and the term
        cost covers the whole book, so each has to say which it is
        about.
        """
        assessments = assess(build_book())
        due = sum(1 for a in assessments if a.up_for_renewal)
        text = render_book(assessments, policy())
        assert f"the {due} licences up for renewal" in text
        assert f"all {len(assessments)} licences cost" in text

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()), policy())
        assert "the worst of them is" in text

    def test_it_lists_what_was_found(self):
        text = render_book(assess(build_book()), policy())
        assert "what was found on them is:" in text

    def test_it_says_when_the_business_has_to_decide(self):
        """Missing the notice deadline is what turns a decision into
        another year of paying for it, so the date is on the front
        page.
        """
        text = render_book(assess(build_book()), policy())
        assert "the notice deadline on" in text

    def test_the_headline_saving_reconciles_with_the_rows(self):
        """The reader can add up the rows and get the headline.

        A headline that does not agree with the list under it is
        telling the reader two different things.
        """
        assessments = assess(build_book())
        text = render_book(assessments, policy())
        expected = sum(
            a.amount_at_stake
            for a in assessments
            if a.up_for_renewal and a.amount_at_stake > 0.0
        )
        assert f"{expected:,.2f} is what the business would save" in text


class TestTheAttentionList:
    """The licences the reader should open."""

    def test_it_lists_the_licences_with_findings(self):
        text = render_book(assess(build_book()), policy())
        assert "LIC-RPT-0002" in text
        assert "LIC-RPT-0003" in text

    def test_it_does_not_list_a_clean_licence(self):
        text = render_book(assess(build_book()), policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "LIC-RPT-0001" not in attention

    def test_the_figure_beside_a_licence_is_the_money_at_stake(self):
        assessments = assess(build_book())
        text = render_book(assessments, policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        expected = max(
            a.amount_at_stake
            for a in assessments
            if a.up_for_renewal and a.amount_at_stake > 0.0
        )
        assert f"{expected:,.2f}" in attention

    def test_it_says_what_to_do_about_each_licence(self):
        text = render_book(assess(build_book()), policy())
        assert "cut it" in text
        assert "renew it as it is" not in text.split("WHAT NEEDS ATTENTION")[1]

    def test_the_licences_are_in_the_worst_first(self):
        text = render_book(assess(build_book()), policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("LIC-RPT-0003"),
            attention.index("LIC-RPT-0002"),
        ]
        assert positions == sorted(positions)


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()), policy())
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_explains_the_leaver_seats(self):
        text = render_book(assess(build_book()), policy())
        assert "who have left" in text


class TestTheLicenceBlock:
    """One licence's own block."""

    def _block(self, license_id: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.license.license_id == license_id:
                return render_license(assessment, policy())
        raise AssertionError(f"no licence {license_id}")

    def test_it_shows_the_seats_and_the_term(self):
        block = self._block("LIC-RPT-0001")
        text = "\n".join(block)
        assert "seats licensed   10" in text
        assert "2026-06-30" in text

    def test_it_says_what_to_do(self):
        block = self._block("LIC-RPT-0002")
        text = "\n".join(block)
        assert "verdict          cut it" in text

    def test_a_licence_with_no_notice_period_says_so(self):
        """There is no deadline to print, so the tool says there is
        none.

        Printing a made-up date, or nothing at all, would leave the
        reader thinking the date was not checked.
        """
        block = self._block("LIC-RPT-0003")
        text = "\n".join(block)
        assert "no notice period on this contract" in text

    def test_a_licence_with_a_notice_period_prints_the_date(self):
        block = self._block("LIC-RPT-0002")
        text = "\n".join(block)
        assert "decide by        2026-05-01" in text

    def test_a_missed_deadline_is_said_to_be_missed(self):
        assessments = assess(build_book())
        block = "\n".join(render_license(assessments[1], policy()))
        assert "already missed" in block

    def test_a_licence_not_up_for_renewal_says_so(self):
        """Its over-provisioning is still worth knowing, but the money
        is not a saving the business can take today.
        """
        block = self._block("LIC-RPT-0004")
        text = "\n".join(block)
        assert "saving if cut    not a decision yet" in text

    def test_a_licence_with_no_ramp_says_there_is_no_ramp_figure(self):
        """There is no such number, so the tool does not print one."""
        block = self._block("LIC-RPT-0001")
        text = "\n".join(block)
        assert "the vendor does not offer a ramp" in text

    def test_a_licence_with_no_discount_says_there_is_no_discount(self):
        """A discount that is not in the contract is money that does
        not exist.
        """
        block = self._block("LIC-RPT-0001")
        text = "\n".join(block)
        assert "the contract offers no discount" in text

    def test_a_clean_licence_says_it_has_no_findings(self):
        block = self._block("LIC-RPT-0001")
        text = "\n".join(block)
        assert "finding             none" in text

    def test_a_licence_with_findings_lists_them(self):
        block = self._block("LIC-RPT-0002")
        text = "\n".join(block)
        assert "finding             seat_assigned_but_unused" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), policy())
        for heading in (
            "IT RENEWAL TRUE-UP",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE FINDINGS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE LICENCES",
        ):
            assert heading in text

    def test_it_explains_every_finding_kind(self):
        text = render_report(assess(build_book()), policy())
        for kind in (
            "seat_held_by_leaver",
            "seat_assigned_but_unused",
            "no_active_users",
            "possible_duplicate",
            "peak_billed",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_licence_gets_a_block(self):
        text = render_report(assess(build_book()), policy())
        for number in (
            "LIC-RPT-0001",
            "LIC-RPT-0002",
            "LIC-RPT-0003",
            "LIC-RPT-0004",
        ):
            assert number in text

    def test_an_empty_book_does_not_crash(self):
        text = render_report(
            assess(
                Book(
                    licenses=(),
                    assignments=(),
                    people=(),
                    usage=(),
                    contracts=(),
                    policy=policy(),
                )
            ),
            policy(),
        )
        assert "0 licences on the book" in text

    def test_the_licences_section_is_its_own_block(self):
        text = render_licenses(assess(build_book()), policy())
        assert text.startswith("THE LICENCES")
