"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
an employee labelled one way and told to do another, and a figure that
is not available where it cannot be.
"""

from __future__ import annotations

from datetime import date

import pytest

from pay import (
    BankAccount,
    Book,
    Employee,
    EmployeeStatus,
    Payment,
    PaymentType,
    PayrollRun,
    Policy,
    RoleBand,
    Timesheet,
    assess,
    render_book,
    render_employee,
    render_employees,
    render_report,
)

RUN = PayrollRun(
    run_id="RUN-TEST",
    period="2025-11",
    pay_date=date(2025, 11, 28),
)


def make_employee(
    employee_id: str,
    name: str,
    role: str = "Analyst",
    account_last4: str = "1111",
    terminated_on: date | None = None,
    status: EmployeeStatus = EmployeeStatus.ACTIVE,
) -> Employee:
    """An employee the tests can vary."""
    return Employee(
        employee_id=employee_id,
        name=name,
        department="Operations",
        role=role,
        band="B2",
        hire_date=date(2020, 1, 6),
        terminated_on=terminated_on,
        status=status,
        pay_schedule="monthly",
        annual_salary=60_000.0,
        account_last4=account_last4,
    )


def make_payment(
    employee_id: str,
    gross_amount: float,
    account_last4: str = "1111",
    period: str = RUN.period,
    type: PaymentType = PaymentType.SALARY,
    has_timesheet: bool = True,
    hours_paid: float = 0.0,
) -> Payment:
    """A payment the tests can vary."""
    return Payment(
        run_id=RUN.run_id,
        employee_id=employee_id,
        period=period,
        gross_amount=gross_amount,
        net_amount=gross_amount * 0.76,
        account_last4=account_last4,
        has_timesheet=has_timesheet,
        hours_paid=hours_paid,
        type=type,
    )


def build_book() -> Book:
    """A book with one of everything."""
    ghost = make_employee(
        "EMP-RPT-0001",
        "Daniel Okafor",
        terminated_on=date(2025, 2, 14),
        status=EmployeeStatus.TERMINATED,
    )
    above = make_employee(
        "EMP-RPT-0002", "Julian Ashworth", role="Principal Engineer", account_last4="2222"
    )
    wrong = make_employee("EMP-RPT-0003", "Robert Kaminski", account_last4="3333")
    clean = make_employee("EMP-RPT-0004", "Priya Raman", account_last4="4444")
    return Book(
        run=RUN,
        employees=(ghost, above, wrong, clean),
        payments=(
            make_payment("EMP-RPT-0001", 4_333.33, account_last4="1111"),
            make_payment("EMP-RPT-0002", 13_333.33, account_last4="2222"),
            make_payment("EMP-RPT-0003", 6_000.00, account_last4="9999"),
            make_payment("EMP-RPT-0004", 5_000.00, account_last4="4444"),
        ),
        role_bands=(
            RoleBand(
                role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0
            ),
        ),
        policy=Policy(),
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_employees_on_the_run(self):
        assessments = assess(build_book())
        text = render_book(assessments)
        assert f"{len(assessments)} employees on the payroll run" in text

    def test_it_counts_the_employees_paid_after_they_left(self):
        assessments = assess(build_book())
        ghosts = sum(
            1
            for a in assessments
            if any(f.kind.value == "terminated_still_paid" for f in a.findings)
        )
        text = render_book(assessments)
        assert f"{ghosts} of them is paid after they left" in text

    def test_it_counts_the_clean_employees(self):
        assessments = assess(build_book())
        clean = sum(1 for a in assessments if a.is_clean)
        text = render_book(assessments)
        assert f"{clean} of them are clean" in text

    def test_the_recovery_total_says_how_many_employees_it_covers(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments = assess(build_book())
        count = sum(1 for a in assessments if a.recoverable_amount > 0.0)
        text = render_book(assessments)
        assert f"sort out the {count} employee" in text

    def test_the_query_total_says_how_many_employees_it_covers(self):
        assessments = assess(build_book())
        count = sum(1 for a in assessments if a.query_amount > 0.0)
        text = render_book(assessments)
        assert f"payments on the {count} employee come to" in text

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is medium" in text

    def test_it_lists_the_findings_it_found(self):
        text = render_book(assess(build_book()))
        assert "the findings on the book are:" in text

    def test_it_says_the_query_money_does_not_come_back(self):
        """A recovery and a query are different things, and the reader
        has to be able to see that on the face of the report.
        """
        text = render_book(assess(build_book()))
        assert "none of that money comes back" in text


class TestTheAttentionList:
    """The employees the reader should open."""

    def test_it_lists_the_employees_with_findings(self):
        text = render_book(assess(build_book()))
        assert "EMP-RPT-0001" in text
        assert "EMP-RPT-0002" in text

    def test_it_does_not_list_the_clean_employees(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "EMP-RPT-0004" not in attention

    def test_the_figure_beside_an_employee_is_the_money_at_stake(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "13,333.33" in attention
        assert "6,000.00" in attention

    def test_it_says_what_to_do_about_each_employee(self):
        text = render_book(assess(build_book()))
        assert "recover the money" in text
        assert "adjust the band" in text
        assert "confirm the account" in text

    def test_each_row_says_whether_its_money_can_come_back(self):
        """A reader must be able to tell the two kinds of money apart.

        A row that does not say leaves the reader to work it out from
        the finding names, and a reader who adds up the rows and gets a
        figure that is neither the recovery nor the query has been
        given a report they cannot rely on.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "recoverable" in attention
        assert "query only" in attention

    def test_the_rows_add_up_to_the_two_headline_totals(self):
        """The list reconciles with the figures at the top.

        The recoverable rows add to the recovery total and the query
        rows add to the query total. Nothing is counted twice and
        nothing is left out.
        """
        assessments = assess(build_book())
        text = render_book(assessments)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        recoverable_rows = 0.0
        query_rows = 0.0
        for line in attention.splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            amount = float(parts[1].replace(",", ""))
            if "  recoverable  " in line:
                recoverable_rows += amount
            elif "  query only  " in line:
                query_rows += amount
        assert recoverable_rows == pytest.approx(
            sum(a.recoverable_amount for a in assessments)
        )
        assert query_rows == pytest.approx(
            sum(a.query_amount for a in assessments)
        )

    def test_the_employees_are_in_the_worst_first(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("EMP-RPT-0002"),
            attention.index("EMP-RPT-0003"),
            attention.index("EMP-RPT-0001"),
        ]
        assert positions == sorted(positions)


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 3

    def test_it_explains_the_ghost(self):
        text = render_book(assess(build_book()))
        assert "still paying an employee who does not work here any more" in text

    def test_it_explains_the_wrong_account(self):
        text = render_book(assess(build_book()))
        assert "not this employee's" in text


class TestTheEmployeeBlock:
    """One employee's own block."""

    def _block(self, employee_id: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.employee.employee_id == employee_id:
                return render_employee(assessment, Policy())
        raise AssertionError(f"no employee {employee_id}")

    def test_it_shows_the_name_and_the_role(self):
        block = self._block("EMP-RPT-0002")
        text = "\n".join(block)
        assert "Julian Ashworth" in text
        assert "Principal Engineer" in text

    def test_it_shows_the_recovery_money(self):
        block = self._block("EMP-RPT-0001")
        text = "\n".join(block)
        assert "recoverable      4,333.33" in text

    def test_it_says_when_there_is_nothing_to_recover(self):
        """A figure printed where nothing is owed back is a figure the
        reader will try to act on.
        """
        block = self._block("EMP-RPT-0004")
        text = "\n".join(block)
        assert "recoverable      nothing to recover" in text

    def test_it_shows_the_query_money_separately(self):
        block = self._block("EMP-RPT-0002")
        text = "\n".join(block)
        assert "worth querying   13,333.33" in text

    def test_it_says_the_treatment_of_the_money(self):
        """The reader has to be able to tell a recovery from a query."""
        block = self._block("EMP-RPT-0002")
        text = "\n".join(block)
        assert "a query only, this money does not come back" in text

    def test_a_clean_employee_has_no_finding(self):
        block = self._block("EMP-RPT-0004")
        text = "\n".join(block)
        assert "finding            none" in text

    def test_a_dirty_employee_lists_its_findings(self):
        block = self._block("EMP-RPT-0001")
        text = "\n".join(block)
        assert "finding            terminated_still_paid" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), Policy())
        for heading in (
            "PAYROLL GHOST EMPLOYEE EXPOSURE",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE FINDINGS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE EMPLOYEES",
        ):
            assert heading in text

    def test_it_explains_every_finding_kind(self):
        text = render_report(assess(build_book()), Policy())
        for kind in (
            "terminated_still_paid",
            "duplicate_account",
            "wrong_account",
            "no_timesheet",
            "above_band",
            "hours_jump",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), Policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_employee_gets_a_block(self):
        text = render_report(assess(build_book()), Policy())
        for employee_id in (
            "EMP-RPT-0001",
            "EMP-RPT-0002",
            "EMP-RPT-0003",
            "EMP-RPT-0004",
        ):
            assert employee_id in text

    def test_an_empty_book_does_not_crash(self):
        text = render_report(assess(Book(run=RUN, payments=(), employees=())), Policy())
        assert "0 employees on the payroll run" in text


class TestTheDemoBook:
    """The book the demo carries."""

    def test_the_demo_book_has_the_cases_the_tool_exists_for(self):
        """The demo has to show the tool working, not just running."""
        import importlib.util
        from pathlib import Path

        path = (
            Path(__file__).resolve().parent.parent / "scripts" / "run_demo.py"
        )
        spec = importlib.util.spec_from_file_location("pay_demo", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        book = module.build_book()
        assessments = assess(book)
        kinds = {
            finding.kind.value
            for assessment in assessments
            for finding in assessment.findings
        }
        for kind in (
            "terminated_still_paid",
            "duplicate_account",
            "wrong_account",
            "no_timesheet",
            "above_band",
        ):
            assert kind in kinds

    def test_the_demo_does_not_flag_the_legitimate_cases(self):
        """A final payment, a leave, and a joint account are not ghosts.

        These are the cases where a tool that is too eager is worse
        than no tool at all, and the demo book is where they are
        proved.
        """
        import importlib.util
        from pathlib import Path

        path = (
            Path(__file__).resolve().parent.parent / "scripts" / "run_demo.py"
        )
        spec = importlib.util.spec_from_file_location("pay_demo", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        book = module.build_book()
        assessments = assess(book)
        by_id = {a.employee.employee_id: a for a in assessments}

        # The leaver with a legitimate final payment.
        assert by_id["EMP-1078"].findings == ()
        # The employee on a long-running leave.
        assert by_id["EMP-1188"].findings == ()
        # The couple on a joint account, paid in different periods.
        assert by_id["EMP-1150"].findings == ()
        assert by_id["EMP-1151"].findings == ()
        # The mother and daughter on a known shared account.
        assert by_id["EMP-1345"].findings == ()
        assert by_id["EMP-1346"].findings == ()
