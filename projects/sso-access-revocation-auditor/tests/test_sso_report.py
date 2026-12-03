"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
a row labelled one way and told to do another, and a figure that is
not available on a row where it cannot be.
"""

from __future__ import annotations

from datetime import date

from sso import (
    AccessEvent,
    AccessEventKind,
    Account,
    Book,
    DeviceType,
    Employee,
    FindingKind,
    Leaver,
    Policy,
    PrivilegeLevel,
    SystemRole,
    TerminationType,
    Verdict,
    assess,
    render_book,
    render_report,
    render_row,
    render_rows,
    total_cost,
    total_exposure,
    total_incident_cost,
    total_personal_route_cost,
)

#: The day the report is done as at.
TODAY = date(2026, 11, 30)


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    defaults = {
        "revocation_sla_hours": 24,
        "payroll_cutoff_hours": 72,
        "privileged_exposure_cost": 40_000.0,
        "standard_exposure_cost": 6_000.0,
        "incident_response_cost": 25_000.0,
        "personal_route_cost": 1_500.0,
        "critical_value": 50_000.0,
        "high_value": 15_000.0,
        "medium_value": 5_000.0,
        "as_at": TODAY,
    }
    defaults.update(overrides)
    return Policy(**defaults)  # type: ignore[arg-type]


def make_employee(employee_id: str, is_contractor: bool = False) -> Employee:
    """An employee the tests can vary."""
    return Employee(
        employee_id=employee_id,
        name=f"Name {employee_id}",
        role="Analyst",
        department="Operations",
        is_contractor=is_contractor,
        system_role=SystemRole.STANDARD,
    )


def make_leaver(employee_id: str, last_working_day: date) -> Leaver:
    """A leaver the tests can vary."""
    return Leaver(
        employee_id=employee_id,
        last_working_day=last_working_day,
        termination_type=TerminationType.RESIGNATION,
    )


def make_account(
    account_id: str,
    employee_id: str | None,
    privilege_level: PrivilegeLevel = PrivilegeLevel.STANDARD,
    revoked_on: date | None = None,
    personal_contact_on_file: str | None = None,
    is_shared: bool = False,
) -> Account:
    """An account the tests can vary."""
    return Account(
        account_id=account_id,
        employee_id=employee_id,
        system="email",
        privilege_level=privilege_level,
        created_on=date(2024, 1, 1),
        revoked_on=revoked_on,
        mfa_method="app",
        device_type=DeviceType.CORPORATE,
        personal_contact_on_file=personal_contact_on_file,
        is_shared=is_shared,
    )


def build_book() -> Book:
    """A book with one of everything."""
    return Book(
        leavers=(
            make_leaver("EMP-0001", date(2026, 11, 1)),
            make_leaver("EMP-0002", date(2026, 11, 1)),
            make_leaver("EMP-0003", date(2026, 11, 1)),
            make_leaver("EMP-0004", date(2026, 11, 1)),
        ),
        employees=(
            make_employee("EMP-0001"),
            make_employee("EMP-0002"),
            make_employee("EMP-0003"),
            make_employee("EMP-0004"),
        ),
        accounts=(
            # Open, privileged, and used. The incident is on this one.
            make_account(
                "acc-1",
                "EMP-0001",
                privilege_level=PrivilegeLevel.PRIVILEGED,
            ),
            # Open, privileged, and not used. Still an exposure.
            make_account(
                "acc-1b",
                "EMP-0001",
                privilege_level=PrivilegeLevel.PRIVILEGED,
            ),
            # Open, standard, not used.
            make_account("acc-2", "EMP-0002"),
            # Closed late.
            make_account("acc-3", "EMP-0003", revoked_on=date(2026, 11, 9)),
            # Closed on time, but a personal email left on it.
            make_account(
                "acc-4",
                "EMP-0004",
                revoked_on=date(2026, 11, 1),
                personal_contact_on_file="someone@gmail.com",
            ),
            # A shared account with nobody's name on it.
            make_account("acc-shared", None, is_shared=True),
        ),
        events=(
            AccessEvent(
                account_id="acc-1",
                date=date(2026, 11, 3),
                kind=AccessEventKind.LOGIN,
                severity_weight=1.0,
            ),
        ),
        policy=policy(),
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_rows(self):
        rows = assess(build_book())
        text = render_book(rows)
        assert f"{len(rows)} rows on the book" in text

    def test_it_says_how_many_of_them_are_leavers(self):
        rows = assess(build_book())
        leavers = sum(1 for r in rows if r.leaver is not None)
        text = render_book(rows)
        assert f"{leavers} of them leavers" in text

    def test_it_counts_the_flagged_rows(self):
        rows = assess(build_book())
        flagged = sum(1 for r in rows if r.findings or r.had_incident)
        text = render_book(rows)
        assert f"{flagged} of them still have access they should not have" in text

    def test_it_counts_the_clean_rows(self):
        rows = assess(build_book())
        clean = sum(1 for r in rows if not r.findings and not r.had_incident)
        text = render_book(rows)
        assert f"{clean} of them are clean" in text

    def test_it_counts_the_incidents(self):
        rows = assess(build_book())
        text = render_book(rows)
        assert "1 of them used that access after they left" in text

    def test_the_totals_say_how_many_rows_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        rows = assess(build_book())
        flagged = sum(1 for r in rows if r.findings or r.had_incident)
        text = render_book(rows)
        assert f"the {flagged} flagged rows" in text

    def test_the_totals_reconcile_with_each_other(self):
        """The three figures and the total are the same money split
        three ways.
        """
        rows = assess(build_book())
        text = render_book(rows)
        for line in text.splitlines():
            if "is what" not in line:
                continue
            if "is what it costs to deal with" in line:
                continue
            if "is what the whole book costs" in line:
                assert f"{total_cost(rows):,.2f}" in line
        assert (
            total_exposure(rows)
            + total_incident_cost(rows)
            + total_personal_route_cost(rows)
        ) == total_cost(rows)

    def test_the_headline_total_is_the_sum_of_the_rows(self):
        """The reader can add the rows up and get the headline."""
        rows = assess(build_book())
        text = render_book(rows)
        assert f"{sum(r.amount_at_stake for r in rows):,.2f}" in text

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is critical" in text

    def test_it_lists_the_exceptions_it_found(self):
        text = render_book(assess(build_book()))
        assert "the exceptions on the book are:" in text

    def test_it_does_not_put_the_incident_money_in_the_exposure_total(self):
        """One incident, one set of money.

        The used account is worth the incident cost, so it must not
        also be in the still-open exposure figure. The figures are
        written out rather than worked out from the totals, because a
        test that reads the total back out of the code it is testing
        proves nothing.
        """
        rows = assess(build_book())
        text = render_book(rows)
        # The used privileged account is the incident. The other
        # privileged account, the standard account and the shared
        # account are the open exposure.
        assert "52,000.00 is what the still-open" in text
        assert "25,000.00 is what it costs to deal with the 1 incidents" in text
        assert "1,500.00 is what it costs to clear the personal reset routes" in text
        assert "78,500.00 is what the whole book costs" in text


class TestTheAttentionList:
    """The rows the reader should open."""

    def test_it_lists_the_flagged_rows(self):
        text = render_book(assess(build_book()))
        assert "EMP-0001" in text
        assert "EMP-0002" in text
        assert "EMP-0003" in text
        assert "EMP-0004" in text
        assert "acc-shared" in text

    def test_it_lists_the_shared_account_on_its_own_line(self):
        """A shared account is not a leaver, so it is not filed under
        one.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        shared_lines = [
            line for line in attention.splitlines() if "acc-shared" in line
        ]
        assert len(shared_lines) == 1
        assert shared_lines[0].strip().startswith("acc-shared")

    def test_the_figure_beside_a_row_is_the_money_at_stake(self):
        """One measure on every row.

        The number of accounts is not available on every row in the
        same way, and it is not the size of the problem either.
        """
        rows = assess(build_book())
        text = render_book(rows)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        for row in rows:
            if not row.findings and not row.had_incident:
                continue
            assert f"{row.amount_at_stake:,.2f}" in attention

    def test_it_says_what_to_do_about_each_row(self):
        text = render_book(assess(build_book()))
        assert "disable the account" in text
        assert "look into it" in text
        assert "clear the personal route" in text
        assert "give it an owner" in text

    def test_the_rows_are_in_the_worst_first(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("EMP-0001"),
            attention.index("EMP-0002"),
            attention.index("EMP-0003"),
        ]
        assert positions == sorted(positions)

    def test_it_marks_an_incident_on_the_line(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "incident" in attention


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 4

    def test_it_explains_the_payroll_cutoff(self):
        text = render_book(assess(build_book()))
        assert "payroll run" in text

    def test_it_explains_the_personal_route(self):
        text = render_book(assess(build_book()))
        assert "personal address the company cannot take away" in text

    def test_it_says_the_incident_is_not_only_an_exposure(self):
        text = render_book(assess(build_book()))
        assert "not only an exposure" in text

    def test_it_says_the_shared_account_is_a_different_problem(self):
        text = render_book(assess(build_book()))
        assert "ownership problem rather than a leaver problem" in text


class TestTheRowBlock:
    """One row's own block."""

    def _block(self, reference: str) -> list[str]:
        rows = assess(build_book())
        for row in rows:
            if row.reference == reference:
                return render_row(row, policy())
        raise AssertionError(f"no row {reference}")

    def test_it_shows_the_name_and_the_dates(self):
        block = self._block("EMP-0001")
        text = "\n".join(block)
        assert "Name EMP-0001" in text
        assert "2026-11-01" in text

    def test_it_shows_the_money_the_row_adds_up_to(self):
        rows = assess(build_book())
        block = self._block("EMP-0001")
        text = "\n".join(block)
        row = [r for r in rows if r.reference == "EMP-0001"][0]
        assert f"at stake        {row.amount_at_stake:,.2f}" in text

    def test_it_shows_the_three_money_lines_separately(self):
        """The reader can see where the money came from."""
        block = self._block("EMP-0001")
        text = "\n".join(block)
        assert "open exposure" in text
        assert "incident cost" in text
        assert "personal route" in text

    def test_a_clean_row_says_it_has_no_exceptions(self):
        leaver = make_leaver("EMP-0009", date(2026, 11, 1))
        the_book = Book(
            leavers=(leaver,),
            employees=(make_employee("EMP-0009"),),
            accounts=(
                make_account("acc-9", "EMP-0009", revoked_on=date(2026, 11, 1)),
            ),
            policy=policy(),
        )
        rows = assess(the_book)
        text = "\n".join(render_row(rows[0], policy()))
        assert "exception         none" in text
        assert "at stake        0.00" in text

    def test_it_says_what_to_do(self):
        block = self._block("EMP-0002")
        text = "\n".join(block)
        assert "verdict         disable the account" in text

    def test_it_lists_the_exceptions(self):
        block = self._block("EMP-0001")
        text = "\n".join(block)
        assert "exception         still_open" in text

    def test_the_shared_account_block_names_the_system(self):
        block = self._block("acc-shared")
        text = "\n".join(block)
        assert "system          email" in text
        assert "verdict         give it an owner" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), policy())
        for heading in (
            "SSO ACCESS REVOCATION AUDIT",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE EXCEPTIONS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE ROWS",
        ):
            assert heading in text

    def test_it_explains_every_exception_kind(self):
        text = render_report(assess(build_book()), policy())
        for kind in (
            "still_open",
            "late_revocation",
            "payroll_cutoff_breach",
            "personal_email_on_file",
            "orphan_shared_account",
            "contract_not_lapsed",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_row_gets_a_block(self):
        text = render_report(assess(build_book()), policy())
        for reference in ("EMP-0001", "EMP-0002", "EMP-0003", "EMP-0004"):
            assert reference in text

    def test_the_rows_section_is_headed(self):
        text = render_rows(assess(build_book()), policy())
        assert text.startswith("THE ROWS")

    def test_an_empty_book_does_not_crash(self):
        text = render_report(assess(Book(policy=policy())), policy())
        assert "0 rows on the book" in text
