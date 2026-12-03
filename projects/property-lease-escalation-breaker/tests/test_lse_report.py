"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it
covers, two money totals about two different books that are printed
side by side, and a figure printed where it is not available.
"""

from __future__ import annotations

from datetime import date

from lse import (
    Book,
    ChargeKind,
    EscalationType,
    IndexPeriod,
    IndexReading,
    Invoice,
    Lease,
    Policy,
    Verdict,
    assess,
    render_book,
    render_lease,
    render_report,
)

AS_AT = date(2026, 6, 30)


def make_lease(lease_id: str, **overrides: object) -> Lease:
    """A lease the tests can vary."""
    terms: dict[str, object] = {
        "lease_id": lease_id,
        "landlord": "Testlandlord",
        "property": "Unit 1, Test Park",
        "start_date": date(2024, 1, 1),
        "end_date": date(2028, 12, 31),
        "base_rent": 120_000.0,
        "service_charge": 0.0,
        "rent_free_months": 0,
        "escalation_type": EscalationType.FIXED_PERCENT,
        "escalation_percent": 0.0,
        "escalation_amount": 0.0,
        "greater_of_floor": 0.0,
        "review_frequency_months": 12,
        "index_period": IndexPeriod.REVIEW_DATE,
        "index_source": "the published index",
        "is_sublease": False,
    }
    terms.update(overrides)
    return Lease(**terms)  # type: ignore[arg-type]


def make_invoice(
    lease_id: str,
    amount: float,
    lease_month: int = 1,
    charge_kind: ChargeKind = ChargeKind.BASE_RENT,
) -> Invoice:
    """An invoice the tests can vary."""
    return Invoice(
        lease_id=lease_id,
        period_start=date(2024, 1, 1),
        period_end=date(2024, 2, 1),
        amount=amount,
        charge_kind=charge_kind,
        lease_month=lease_month,
    )


def build_book() -> Book:
    """A book with one of everything."""
    leases = (
        make_lease("LS-RPT-0001"),
        make_lease(
            "LS-RPT-0002",
            base_rent=240_000.0,
            escalation_percent=0.03,
        ),
        make_lease(
            "LS-RPT-0003",
            start_date=date(2020, 1, 1),
            end_date=date(2025, 12, 31),
            base_rent=180_000.0,
            escalation_percent=0.05,
        ),
        make_lease("LS-RPT-0004", base_rent=96_000.0, escalation_percent=0.05),
        make_lease(
            "LS-RPT-0005",
            escalation_type=EscalationType.GREATER_OF,
            base_rent=120_000.0,
            greater_of_floor=110_000.0,
        ),
        make_lease(
            "LS-RPT-0006",
            base_rent=240_000.0,
            escalation_percent=0.03,
            is_sublease=True,
        ),
    )
    invoices = (
        make_invoice("LS-RPT-0001", 10_000.0),
        make_invoice("LS-RPT-0002", 21_100.0, lease_month=13),
        make_invoice("LS-RPT-0003", 10_000.0, lease_month=1),
        make_invoice("LS-RPT-0004", 6_900.0, lease_month=13),
        make_invoice("LS-RPT-0005", 10_500.0, lease_month=13),
        make_invoice("LS-RPT-0006", 21_100.0, lease_month=13),
    )
    index = (
        IndexReading(reading_date=date(2024, 1, 1), value=100.0),
        IndexReading(reading_date=date(2025, 1, 1), value=105.0),
    )
    policy = Policy(
        tolerance=0.01,
        critical_value=250_000.0,
        high_value=100_000.0,
        medium_value=25_000.0,
        as_at=AS_AT,
        sublease_claimable=False,
    )
    return Book(leases=leases, invoices=invoices, index_readings=index, policy=policy)


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_leases(self):
        assessments = assess(build_book())
        text = render_book(assessments)
        assert f"{len(assessments)} leases reviewed" in text

    def test_it_counts_the_leases_that_are_over_charged(self):
        assessments = assess(build_book())
        over = sum(
            1
            for a in assessments
            if a.verdict in (Verdict.DISPUTE, Verdict.DISPUTE_THE_HEAD_TENANT)
        )
        text = render_book(assessments)
        assert f"{over} of them are being over-charged" in text

    def test_it_counts_the_leases_that_are_under_charged(self):
        assessments = assess(build_book())
        under = sum(
            1 for a in assessments if a.verdict is Verdict.PLAN_FOR_SHORTFALL
        )
        text = render_book(assessments)
        assert f"{under} of them have a shortfall the business owes" in text

    def test_it_counts_the_ended_leases(self):
        assessments = assess(build_book())
        closed = sum(1 for a in assessments if a.verdict is Verdict.CLOSED)
        text = render_book(assessments)
        assert f"{closed} of them have ended" in text

    def test_it_says_how_many_leases_each_total_covers(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments = assess(build_book())
        over = sum(1 for a in assessments if a.overcharged > 0.0)
        under = sum(1 for a in assessments if a.undercharged > 0.0)
        text = render_book(assessments)
        word = "lease" if over == 1 else "leases"
        assert f"across the {over} {word} where it happened" in text
        word = "lease" if under == 1 else "leases"
        assert (
            f"across the {under} {word} where the landlord charged less "
            f"than the lease allows or has not billed the rent at all"
            in text
        )

    def test_the_two_totals_are_not_added_into_one(self):
        """They are two different books and the report keeps them apart.

        An over-charge is money the business can get back and an
        under-charge is money it owes. A reader who saw a single net
        figure would not know which way the money was running.
        """
        text = render_book(assess(build_book()))
        headline = text.split("WHAT NEEDS ATTENTION")[0]
        lines = [line for line in headline.splitlines() if " is what " in line]
        assert len(lines) == 2
        assert any("over-charged" in line for line in lines)
        assert any("owes" in line for line in lines)

    def test_the_totals_are_not_the_same_number(self):
        """The over-charge and the shortfall are different figures."""
        text = render_book(assess(build_book()))
        headline = text.split("WHAT NEEDS ATTENTION")[0]
        lines = [line for line in headline.splitlines() if " is what " in line]
        figures = [line.split(" is what ")[0].strip() for line in lines]
        assert figures[0] != figures[1]

    def test_the_over_charge_total_is_the_sum_of_the_over_charges(self):
        """The total says what it covers and nothing else.

        A net figure -- the over-charges less the shortfalls -- is a
        number that means nothing to the reader. It can even come out
        negative, which would say the landlord owes the business when
        the truth is the other way round.
        """
        assessments = assess(build_book())
        over = [a for a in assessments if a.overcharged > 0.0]
        expected = sum(a.overcharged for a in over)
        text = render_book(assessments)
        headline = text.split("WHAT NEEDS ATTENTION")[0]
        lines = [line for line in headline.splitlines() if " is what " in line]
        printed = lines[0].split(" is what ")[0].strip()
        assert printed == f"{expected:,.2f}"
        assert not printed.startswith("-")

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is" in text

    def test_it_lists_the_differences_it_found(self):
        text = render_book(assess(build_book()))
        assert "the differences on the book are:" in text


class TestTheAttentionList:
    """The leases the reader should open."""

    def test_it_lists_the_leases_with_a_difference(self):
        text = render_book(assess(build_book()))
        assert "LS-RPT-0002" in text
        assert "LS-RPT-0004" in text

    def test_it_does_not_list_the_clean_leases(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "LS-RPT-0001" not in attention

    def test_the_figure_beside_a_lease_is_the_money_at_stake(self):
        """One measure on every lease.

        The figure printed next to a lease is the money at stake on
        it, so a reader compares like with like.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "500.00" in attention
        assert "21,100.00" not in attention

    def test_it_says_what_to_do_about_each_lease(self):
        text = render_book(assess(build_book()))
        assert "claim it back" in text
        assert "plan for the shortfall" in text
        assert "of them have ended" in text

    def test_the_leases_are_in_the_worst_first(self):
        """The biggest money at stake comes first within one severity."""
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("LS-RPT-0004"),
            attention.index("LS-RPT-0002"),
        ]
        assert positions == sorted(positions)

    def test_a_sublease_is_not_said_to_be_claimed_back(self):
        """The tenant is not the head tenant and cannot claim back."""
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        for line in attention.splitlines():
            if "LS-RPT-0006" in line:
                assert "claim it back" not in line
                assert "head tenant" in line


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_says_how_many_months_the_difference_covers(self):
        """A difference that runs for years is worth more attention."""
        book = build_book()
        many = Book(
            leases=book.leases,
            invoices=book.invoices
            + tuple(
                make_invoice("LS-RPT-0002", 21_100.0, lease_month=month)
                for month in range(13, 25)
            ),
            index_readings=book.index_readings,
            policy=book.policy,
        )
        text = render_book(assess(many))
        assert "in 12 months of the term" in text

    def test_the_lease_block_says_how_many_months_the_difference_covers(self):
        """The block gives the count as a number of its own.

        The prose says how many months the difference covers, and the
        block says the same thing again as a figure the reader can
        scan down a column of.
        """
        book = build_book()
        many = Book(
            leases=book.leases,
            invoices=book.invoices
            + tuple(
                make_invoice("LS-RPT-0002", 21_100.0, lease_month=month)
                for month in range(13, 25)
            ),
            index_readings=book.index_readings,
            policy=book.policy,
        )
        assessments = assess(many)
        block = [
            render_lease(a, Policy(as_at=AS_AT))
            for a in assessments
            if a.lease.lease_id == "LS-RPT-0002"
        ][0]
        text = "\n".join(block)
        assert "months             12" in text

    def test_it_says_what_the_tenant_was_entitled_to_argue_for(self):
        """The lower figure on a greater-of lease.

        The landlord has charged the figure the lease makes payable, so
        there is no money to claim back, but the reader still has to
        be told what the lower figure was.
        """
        text = render_book(assess(build_book()))
        assert "The tenant was entitled to argue for" in text


class TestTheLeaseBlock:
    """One lease's own block."""

    def _block(self, lease_id: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.lease.lease_id == lease_id:
                return render_lease(assessment, Policy(as_at=AS_AT))
        raise AssertionError(f"no lease {lease_id}")

    def test_it_shows_the_lease_and_the_money(self):
        block = self._block("LS-RPT-0002")
        text = "\n".join(block)
        assert "240,000.00" in text
        assert "2024-01-01" in text

    def test_it_shows_the_over_charge_and_the_shortfall_separately(self):
        """They are two different figures and they are not netted off."""
        block = self._block("LS-RPT-0002")
        text = "\n".join(block)
        assert "over-charged    500.00" in text
        assert "shortfall       0.00" in text

    def test_the_block_gives_a_figure_for_each_direction(self):
        """A block with one net figure is not a block.

        The block has to give the reader the over-charge and the
        shortfall as two figures, because a reader who is going to
        claim one back and plan for the other cannot do either with a
        single number.
        """
        block = self._block("LS-RPT-0002")
        text = "\n".join(block)
        figures = [
            line.split()[-1]
            for line in text.splitlines()
            if line.startswith("    over-charged") or line.startswith("    shortfall")
        ]
        assert len(figures) == 2
        assert figures[0] == "500.00"
        assert figures[1] == "0.00"

    def test_it_says_what_to_do(self):
        block = self._block("LS-RPT-0002")
        text = "\n".join(block)
        assert "verdict         claim it back" in text

    def test_a_clean_lease_says_it_has_no_differences(self):
        block = self._block("LS-RPT-0001")
        text = "\n".join(block)
        assert "difference         none" in text
        assert "at stake        0.00" in text

    def test_an_ended_lease_says_it_has_ended(self):
        block = self._block("LS-RPT-0003")
        text = "\n".join(block)
        assert "verdict         the lease has ended" in text

    def test_a_lease_with_a_difference_lists_it(self):
        block = self._block("LS-RPT-0002")
        text = "\n".join(block)
        assert "difference         over_charged" in text
        assert "months             1" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for heading in (
            "PROPERTY LEASE ESCALATION BREAKER",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE DIFFERENCES MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE LEASES",
        ):
            assert heading in text

    def test_it_explains_every_kind_of_difference(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for kind in (
            "over_charged",
            "under_charged",
            "schedule_fault",
            "greater_of_chosen",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_lease_gets_a_block(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for lease_id in (
            "LS-RPT-0001",
            "LS-RPT-0002",
            "LS-RPT-0003",
            "LS-RPT-0004",
            "LS-RPT-0005",
            "LS-RPT-0006",
        ):
            assert lease_id in text

    def test_an_empty_book_does_not_crash(self):
        text = render_report(
            assess(Book(leases=(), invoices=(), policy=Policy(as_at=AS_AT))),
            Policy(as_at=AS_AT),
        )
        assert "0 leases reviewed" in text
