"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.

Nothing here reads the clock. Every date is written out, so that a
test does not break the day after it was written.
"""

from __future__ import annotations

from datetime import date

import pytest

from lse import (
    Book,
    ChargeKind,
    DifferenceKind,
    EscalationType,
    IndexPeriod,
    IndexReading,
    Invoice,
    Lease,
    Policy,
    Severity,
    Verdict,
    assess,
    assess_lease,
    difference_counts,
    overcharged_count,
    total_overcharged,
    total_undercharged,
    undercharged_count,
    worst_severity,
)

#: The date every test in this file is a review as at.
AS_AT = date(2026, 6, 30)


def make_lease(**overrides: object) -> Lease:
    """A lease the tests can vary."""
    terms: dict[str, object] = {
        "lease_id": "LS-TEST-0001",
        "landlord": "Testlandlord",
        "property": "Unit 1, Test Park",
        "start_date": date(2024, 1, 1),
        "end_date": date(2028, 12, 31),
        "base_rent":120_000.0,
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
    lease_id: str = "LS-TEST-0001",
    amount: float = 10_000.0,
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


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    terms: dict[str, object] = {
        "tolerance": 0.01,
        "critical_value": 250_000.0,
        "high_value": 100_000.0,
        "medium_value": 25_000.0,
        "as_at": AS_AT,
        "sublease_claimable": False,
    }
    terms.update(overrides)
    return Policy(**terms)  # type: ignore[arg-type]


def readings(*pairs: tuple[date, float]) -> tuple[IndexReading, ...]:
    """Index readings the tests can vary."""
    return tuple(IndexReading(reading_date=when, value=value) for when, value in pairs)


class TestTheEscalationSchedule:
    """When the rent goes up, and by how much."""

    def test_the_rent_does_not_go_up_in_the_first_year(self):
        lease = make_lease(escalation_percent=0.05)
        assessment = assess_lease(
            lease, (make_invoice(amount=10_000.0, lease_month=1),), (), policy()
        )
        assert assessment.findings == ()

    def test_the_rent_goes_up_by_the_percentage_after_the_first_review(self):
        """Twelve months in, the rent is five per cent higher."""
        lease = make_lease(escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_a_fixed_amount_lease_steps_by_that_amount(self):
        """Not by a percentage of the amount."""
        lease = make_lease(
            escalation_type=EscalationType.FIXED_AMOUNT, escalation_amount=6_000.0
        )
        # 120,000 a year is 10,000 a month; 6,000 a year is 500 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_a_fixed_amount_lease_is_not_a_percentage(self):
        """The same fixture, invoiced at four per cent instead.

        Four per cent of 120,000 is 4,800 a year and the lease steps
        by 6,000, so the invoice is 400 a month too low.
        """
        lease = make_lease(
            escalation_type=EscalationType.FIXED_AMOUNT, escalation_amount=6_000.0
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_400.0, lease_month=13),),
            (),
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].kind is DifferenceKind.UNDER_CHARGED

    def test_the_escalation_compounds_year_on_year(self):
        """Two steps of five per cent is ten and a quarter per cent."""
        lease = make_lease(escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=11_025.0, lease_month=25),),
            (),
            policy(),
        )
        assert assessment.findings == ()


class TestTheRentFreePeriod:
    """The most important rule in the tool."""

    def test_the_first_escalation_falls_after_the_free_period(self):
        """Not one review period after the start of the term.

        A lease with three free months from the first of January runs
        its first review on the first of April the following year.
        That is month sixteen of the term, and month sixteen is the
        first month that carries the escalated rent.
        """
        lease = make_lease(
            rent_free_months=3,
            escalation_percent=0.05,
            base_rent=120_000.0,
        )
        # Month thirteen is January, month sixteen is April.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=16),),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_the_rent_is_not_escalated_during_the_free_period(self):
        """A step applied from the start of the term.

        This is the defect the rule exists to stop. Counting the
        escalations from the start of the term puts a step in at month
        thirteen, when the lease's first review is not until month
        sixteen.
        """
        lease = make_lease(rent_free_months=3, escalation_percent=0.05)
        # The landlord has escalated at month thirteen. The lease does
        # not, so the invoice is 500 a month too high.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            (),
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].kind is DifferenceKind.OVER_CHARGED
        assert assessment.findings[0].amount == pytest.approx(500.0)

    def test_the_second_escalation_falls_two_years_after_the_free_period(self):
        """The step after that is twelve months on from the first.

        The first review is on the first of April 2025, which is month
        sixteen, and the second is twelve months on from it, in month
        twenty-eight. A schedule that counted the escalations by years
        elapsed since the start of the term would bring the second step
        forward to month twenty-four, four months early, and the rent
        would be too high for four months of the term.
        """
        lease = make_lease(rent_free_months=3, escalation_percent=0.05)
        # Month twenty-eight is April of the second year.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=11_025.00, lease_month=28),),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_the_second_escalation_does_not_come_a_year_early(self):
        """The step before the second review is still one step.

        Month twenty-four is inside the first review period, so the
        rent carries one step of five per cent and not two. A schedule
        that counted the escalations by years elapsed since the start of
        the term would count two here, and the invoice would look
        525 a month too low.
        """
        lease = make_lease(rent_free_months=3, escalation_percent=0.05)
        # One step of five per cent on 120,000 a year is 10,500 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.00, lease_month=24),),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_the_free_months_are_not_charged(self):
        """The rent is free for the first three months."""
        lease = make_lease(rent_free_months=3)
        assessment = assess_lease(
            lease,
            (
                make_invoice(amount=0.0, lease_month=1),
                make_invoice(amount=0.0, lease_month=2),
                make_invoice(amount=0.0, lease_month=3),
            ),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_the_free_period_is_given_once(self):
        """A free month that has been invoiced at full rent.

        The rent-free period is a concession on the rent. A schedule
        that discounts the rent for the free period and also starts
        the escalations from the discounted base has counted the
        concession twice, and the landlord will not pay the free
        months back.
        """
        lease = make_lease(rent_free_months=3, escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (
                make_invoice(amount=10_000.0, lease_month=1),
                make_invoice(amount=10_000.0, lease_month=13),
            ),
            (),
            policy(),
        )
        kinds = [finding.kind for finding in assessment.findings]
        assert DifferenceKind.SCHEDULE_FAULT in kinds


class TestTheIndex:
    """Which index reading the lease asks for."""

    def _cpi_lease(self, **overrides: object) -> Lease:
        return make_lease(
            escalation_type=EscalationType.CPI,
            base_rent=120_000.0,
            **overrides,
        )

    def test_the_reading_on_the_review_date_is_used(self):
        """The lease asks for the reading published on the review date."""
        lease = self._cpi_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
            (date(2025, 2, 1), 108.0),
        )
        # 105 on the base of 100 is five per cent: 10,500 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            index,
            policy(),
        )
        assert assessment.findings == ()

    def test_the_base_reading_is_taken_at_the_start_of_the_term(self):
        """The rent-free period does not move the base the rent was set on.

        The lease starts on the first of January 2024 with three free
        months, and the index reads 100 on the first of January and 110
        on the first of April. The starting rent was fixed on the index
        as it stood at the **start of the term**, so the base is 100.
        The free period is a concession on the rent; it does not reset
        the index.

        A base taken at the end of the free period would be 110, and
        the review reading of 121 would then give a multiplier of 1.1
        instead of 1.21, and the rent would come out 100 a month too
        low.
        """
        lease = self._cpi_lease(rent_free_months=3)
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2024, 4, 1), 110.0),
            (date(2025, 4, 1), 121.0),
        )
        # 121 on the base of 100 is a fifth more: 12,100 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=12_100.0, lease_month=16),),
            index,
            policy(),
        )
        assert assessment.findings == ()

    def test_the_latest_reading_is_not_used_when_the_lease_names_the_review_date(
        self,
    ):
        """The reading a month later is a different number.

        The lease asks for the reading published on the review date.
        Taking the most recent reading instead gives a different rent
        for every month of the year it was wrongly taken from.
        """
        lease = self._cpi_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
            (date(2025, 2, 1), 108.0),
        )
        # 108 on the base of 100 would be 10,800 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_800.0, lease_month=13),),
            index,
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].kind is DifferenceKind.OVER_CHARGED
        assert assessment.findings[0].amount == pytest.approx(300.0)

    def test_the_average_of_the_prior_year_is_used_when_the_lease_asks_for_it(
        self,
    ):
        """A lease that names the average gets the average.

        The twelve months up to the review on the first of January
        2025 hold two readings, 102 and 108, so the average is 105 and
        the rent is five per cent higher.
        """
        lease = self._cpi_lease(index_period=IndexPeriod.PRIOR_YEAR_AVERAGE)
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2024, 7, 1), 102.0),
            (date(2025, 1, 1), 108.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            index,
            policy(),
        )
        assert assessment.findings == ()

    def test_the_reading_on_the_review_date_is_not_used_for_an_average_lease(
        self,
    ):
        """The same fixture with the reading on the review date.

        The reading published on the review date is 108, and taking it
        for a lease that asks for the average gives 10,800 rather than
        10,500.
        """
        lease = self._cpi_lease(index_period=IndexPeriod.PRIOR_YEAR_AVERAGE)
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2024, 7, 1), 102.0),
            (date(2025, 1, 1), 108.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_800.0, lease_month=13),),
            index,
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].amount == pytest.approx(300.0)

    def test_the_latest_available_reading_is_used_when_the_lease_asks_for_it(
        self,
    ):
        """A lease that names the latest reading gets the latest one.

        There is no reading published on the review date itself, so a
        lease that asked for the reading on the review date could not
        be worked out at all. This one takes the most recent reading
        published before it, which is 103.
        """
        lease = self._cpi_lease(index_period=IndexPeriod.LATEST_AVAILABLE)
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2024, 12, 1), 103.0),
        )
        # The latest reading on or before the review is 103, so the
        # rent is three per cent higher: 10,300 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_300.0, lease_month=13),),
            index,
            policy(),
        )
        assert assessment.findings == ()

    def test_the_reading_on_the_review_date_is_not_used_for_a_latest_available_lease(
        self,
    ):
        """The same fixture with a reading published after the review.

        A reading published after the review date is not available at
        the review, and taking it moves every month of the year it was
        wrongly taken from.
        """
        lease = self._cpi_lease(index_period=IndexPeriod.LATEST_AVAILABLE)
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2024, 12, 1), 103.0),
            (date(2025, 3, 1), 108.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_800.0, lease_month=13),),
            index,
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].amount == pytest.approx(500.0)

    def test_a_missing_reading_is_a_fault_in_the_schedule(self):
        """The rent cannot be worked out at all without the reading."""
        lease = self._cpi_lease()
        index = readings((date(2024, 1, 1), 100.0))
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            index,
            policy(),
        )
        kinds = [finding.kind for finding in assessment.findings]
        assert DifferenceKind.SCHEDULE_FAULT in kinds
        assert assessment.verdict is Verdict.CORRECT_THE_SCHEDULE

    def test_no_readings_at_all_is_a_fault_in_the_schedule(self):
        lease = self._cpi_lease()
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            (),
            policy(),
        )
        kinds = [finding.kind for finding in assessment.findings]
        assert DifferenceKind.SCHEDULE_FAULT in kinds

    def test_a_reading_for_a_review_that_nothing_has_been_paid_on_is_not_a_fault(
        self,
    ):
        """A review three years out is not a problem today.

        The lease runs to 2028 and only the first year has been
        invoiced, so the reading for the third review is missing but
        nothing has been paid on it and it is not the business's
        problem yet.

        The reading that is missing is the one for the review on the
        first of January 2026, which governs months twenty-five to
        thirty-six. The invoice is for month one, which falls in the
        first review period, so nothing has been paid on the review
        that has no reading.
        """
        lease = self._cpi_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_000.0, lease_month=1),),
            index,
            policy(),
        )
        kinds = [finding.kind for finding in assessment.findings]
        assert DifferenceKind.SCHEDULE_FAULT not in kinds

    def test_a_missing_reading_on_a_review_that_has_been_paid_on_is_a_fault(
        self,
    ):
        """The same lease once the money has moved.

        The invoice is now for month twenty-five, which is the first
        month the review on the first of January 2026 governs. The
        reading for that review is still missing, so the rent for that
        year cannot be worked out from the lease and the schedule is
        wrong.
        """
        lease = self._cpi_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=25),),
            index,
            policy(),
        )
        kinds = [finding.kind for finding in assessment.findings]
        assert DifferenceKind.SCHEDULE_FAULT in kinds


class TestTheGreaterOf:
    """A lease that offers the tenant a choice."""

    def _greater_of_lease(self) -> Lease:
        return make_lease(
            escalation_type=EscalationType.GREATER_OF,
            base_rent=120_000.0,
            greater_of_floor=110_000.0,
        )

    def test_the_greater_figure_is_what_is_payable(self):
        """The index is above the floor, so the index is payable."""
        lease = self._greater_of_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            index,
            policy(),
        )
        assert not any(
            finding.kind is DifferenceKind.OVER_CHARGED
            for finding in assessment.findings
        )

    def test_the_lower_figure_is_reported_so_that_it_can_be_argued(self):
        """The tenant was entitled to argue for the floor.

        The money is not wrong: the lease says the greater is payable
        and the landlord has charged the greater. But the reader has to
        be told what the lower figure was, because that is what the
        tenant would argue for if the review were disputed.
        """
        lease = self._greater_of_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            index,
            policy(),
        )
        chosen = [
            finding
            for finding in assessment.findings
            if finding.kind is DifferenceKind.GREATER_OF_CHOSEN
        ]
        assert len(chosen) == 1
        # 110,000 a year is 9,166.67 a month.
        assert chosen[0].alternative_amount == pytest.approx(9_166.67, abs=0.01)

    def test_the_floor_is_payable_when_it_is_the_greater(self):
        """Where the floor is above the index, the floor is payable."""
        lease = make_lease(
            escalation_type=EscalationType.GREATER_OF,
            base_rent=120_000.0,
            greater_of_floor=130_000.0,
        )
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
        )
        # 130,000 a year is 10,833.33 a month.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_833.33, lease_month=13),),
            index,
            policy(),
        )
        assert assessment.findings == ()

    def test_the_floor_is_not_compared_with_a_monthly_rent(self):
        """A yearly floor against a monthly rent is a nonsense answer.

        The floor in the lease is an annual figure. Comparing it with
        a monthly rent makes it look twelve times too big, and the
        lease comes out with a shortfall of hundreds of thousands.

        The fixture is a lease at its **second** review, because that
        is where the two readings of the floor come apart. A schedule
        that multiplied the floor by the number of escalations so far
        would double it at the second review, and the lease would come
        out with a shortfall of 1,833 a month.
        """
        lease = make_lease(
            escalation_type=EscalationType.GREATER_OF,
            base_rent=120_000.0,
            greater_of_floor=110_000.0,
        )
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
            (date(2026, 1, 1), 110.0),
        )
        # At the second review the index gives 132,000 a year, which is
        # 11,000 a month, and the floor gives 9,166.67 a month. The
        # index is the greater and is payable.
        assessment = assess_lease(
            lease,
            (make_invoice(amount=11_000.0, lease_month=25),),
            index,
            policy(),
        )
        assert assessment.overcharged == 0.0
        assert assessment.undercharged == 0.0

    def test_the_greater_of_finding_carries_no_money(self):
        """There is nothing to claim back on a greater-of lease."""
        lease = self._greater_of_lease()
        index = readings(
            (date(2024, 1, 1), 100.0),
            (date(2025, 1, 1), 105.0),
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            index,
            policy(),
        )
        assert assessment.amount_at_stake == 0.0


class TestTheServiceCharge:
    """The service charge is a different thing from the rent."""

    def test_the_service_charge_is_not_escalated(self):
        """A service charge that moves with the rent is not the lease.

        The lease fixes the service charge at 24,000 a year and
        escalates the base rent by three per cent. The service charge
        does not move.
        """
        lease = make_lease(
            service_charge=24_000.0, escalation_percent=0.03
        )
        assessment = assess_lease(
            lease,
            (
                make_invoice(amount=10_000.0, lease_month=1),
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_an_inflated_service_charge_is_an_over_charge(self):
        lease = make_lease(
            service_charge=24_000.0, escalation_percent=0.03
        )
        assessment = assess_lease(
            lease,
            (
                make_invoice(amount=10_000.0, lease_month=1),
                make_invoice(
                    amount=2_100.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].kind is DifferenceKind.OVER_CHARGED
        assert assessment.overcharged == pytest.approx(100.0)

    def test_the_service_charge_is_not_checked_against_the_escalated_rent(self):
        """The escalation does not reach the service charge.

        The lease fixes the service charge at 24,000 a year, which is
        2,000 a month, and escalates the base rent by three per cent.
        The service charge is invoiced in month thirteen, which is
        after the first review. If the service charge were checked
        against the escalated figure the lease would allow 2,060 a
        month from that point, and the landlord's 2,000 would look
        like a 60 a month under-charge.

        The base rent for month thirteen is 10,300 a month, so the
        invoice for it is correct and the lease is otherwise clean.
        """
        lease = make_lease(
            service_charge=24_000.0, escalation_percent=0.03
        )
        assessment = assess_lease(
            lease,
            (
                make_invoice(amount=10_300.0, lease_month=13),
                make_invoice(
                    amount=2_000.0,
                    lease_month=13,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert assessment.undercharged == 0.0
        assert assessment.overcharged == 0.0


class TestTheMonthTheLandlordHasNotBilled:
    """A month with an invoice, but no base rent on it.

    The landlord invoices the service charge every month and the rent
    in arrears, or bills one month late, or simply has not got round
    to a month. The month carries an invoice, so the tool sees the
    month -- but the invoice is not for the rent.

    Reading the rent for such a month as zero would tell the tenant it
    owes rent it was never invoiced for. That is money the tenant will
    owe, so the figure is not wrong; but the words are, because the
    landlord has not charged less than the lease allows -- it has not
    charged at all. So the two are kept apart: an under-charge is a
    charge the tenant received and it was too small, and a not-billed
    month is a charge the tenant has not received yet.
    """

    def _lease(self, **overrides: object) -> Lease:
        """A lease with a service charge that is billed correctly.

        120,000 a year of base rent is 10,000 a month and the service
        charge is fixed at 24,000 a year, which is 2,000 a month. The
        figures are easy to read, and the service charge invoice in
        each test is the right one -- so the only thing the tool has to
        find is the base rent that was never billed.
        """
        return make_lease(
            base_rent=120_000.0,
            service_charge=24_000.0,
            escalation_percent=0.0,
            **overrides,
        )

    def test_a_month_with_only_a_service_charge_is_not_an_under_charge(self):
        """The tenant is not told it owes rent it was never invoiced for.

        This is the defect. The month carried a service charge
        invoice, so the tool looked at the month, found no base rent on
        it, read that as a base rent of zero, and reported a 10,000
        shortfall -- as though the landlord had invoiced the rent and
        under-charged on it.
        """
        assessment = assess_lease(
            self._lease(),
            (
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert not any(
            finding.kind is DifferenceKind.UNDER_CHARGED
            for finding in assessment.findings
        )

    def test_the_reason_says_the_landlord_has_not_billed_it(self):
        """The words have to match what happened.

        A finding that says the landlord charged less than the lease
        allows about a month it never charged for would send the
        tenant to the landlord with a dispute the landlord would
        rightly refuse.
        """
        assessment = assess_lease(
            self._lease(),
            (
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert len(assessment.findings) == 1
        finding = assessment.findings[0]
        assert finding.kind is DifferenceKind.NOT_BILLED
        assert "has not billed the base rent" in finding.reason_text
        assert "not an under-charge" in finding.reason_text

    def test_the_money_is_still_counted_as_a_shortfall(self):
        """The tenant will owe it, so it is on the books.

        The money is real -- the landlord will ask for it -- so it
        belongs in the shortfall. What has changed is the wording, not
        the arithmetic.
        """
        assessment = assess_lease(
            self._lease(),
            (
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert assessment.undercharged == pytest.approx(10_000.0)

    def test_a_short_billed_month_is_still_an_under_charge(self):
        """The rule must not swallow the case it was meant to catch.

        A month where the base rent WAS invoiced, and the invoice was
        for less than the lease allows, is an under-charge. That is
        what the tenant put up with, and it is what the report has to
        say.
        """
        assessment = assess_lease(
            self._lease(),
            (make_invoice(amount=8_000.0, lease_month=1),),
            (),
            policy(),
        )
        assert len(assessment.findings) == 1
        finding = assessment.findings[0]
        assert finding.kind is DifferenceKind.UNDER_CHARGED
        assert finding.amount == pytest.approx(2_000.0)

    def test_a_month_with_both_is_not_billed_nothing(self):
        """A month with a base rent invoice on it is not a not-billed month."""
        assessment = assess_lease(
            self._lease(),
            (
                make_invoice(amount=10_000.0, lease_month=1),
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert not any(
            finding.kind is DifferenceKind.NOT_BILLED
            for finding in assessment.findings
        )

    def test_a_rent_free_month_is_not_a_not_billed_month(self):
        """Nothing is due in a rent-free month, so nothing is missed.

        The lease says the rent is free for the first three months. A
        service charge invoice in one of those months is normal, and
        there is no rent for the landlord to have billed.
        """
        lease = self._lease(rent_free_months=3)
        assessment = assess_lease(
            lease,
            (
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert assessment.findings == ()

    def test_the_verdict_is_to_plan_for_the_shortfall(self):
        """The remedy is the same: put the money in the plan."""
        assessment = assess_lease(
            self._lease(),
            (
                make_invoice(
                    amount=2_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert assessment.verdict is Verdict.PLAN_FOR_SHORTFALL


class TestTheEndedLease:
    """A lease that has run out."""

    def _ended_lease(self) -> Lease:
        return make_lease(
            start_date=date(2020, 1, 1),
            end_date=date(2025, 12, 31),
            escalation_percent=0.05,
        )

    def test_an_ended_lease_is_closed(self):
        assessment = assess_lease(
            self._ended_lease(),
            (make_invoice(amount=10_000.0, lease_month=1),),
            (),
            policy(),
        )
        assert assessment.verdict is Verdict.CLOSED
        assert assessment.ended is True

    def test_an_escalation_after_the_end_date_is_not_exposure(self):
        """Nothing is invoiced after the end date.

        The lease ended on the last day of 2025 and the review is done
        as at the thirtieth of June 2026. An escalation that would have
        applied after the end date is not money the business owes,
        because no rent is due after the end date.

        The invoice is deliberately too low. The lease steps up by five
        per cent a year and the rent in the first year of the term is
        10,000 a month, so the landlord has under-charged by 500 a
        month. On a lease that has run out there is nothing to ask
        that for: the landlord has no review left to raise it at.
        """
        assessment = assess_lease(
            self._ended_lease(),
            (make_invoice(amount=9_500.0, lease_month=1),),
            (),
            policy(),
        )
        assert assessment.amount_at_stake == 0.0
        assert assessment.undercharged == 0.0

    def test_an_ended_lease_carries_no_money(self):
        """A lease that has run out carries nothing in either direction.

        An over-charge on a lease that has run out is not money the
        business can get back, because there is nothing left to pay it
        against, and a shortfall is not money the business owes,
        because the landlord has no review left to ask for it at.
        Either would be a figure on the book that no reader could act
        on.
        """
        assessment = assess_lease(
            self._ended_lease(),
            (
                make_invoice(amount=11_000.0, lease_month=1),
                make_invoice(
                    amount=9_000.0,
                    lease_month=1,
                    charge_kind=ChargeKind.SERVICE_CHARGE,
                ),
            ),
            (),
            policy(),
        )
        assert assessment.overcharged == 0.0
        assert assessment.undercharged == 0.0
        assert assessment.amount_at_stake == 0.0
        assert assessment.verdict is Verdict.CLOSED

    def test_a_month_beyond_the_end_date_is_not_compared(self):
        """An invoice for a month that has not happened.

        The lease ran from January 2020 to December 2025, which is
        seventy-two months of term, and the landlord has sent an
        invoice for the seventy-third. There is no rent due for it.

        The invoice is for 11,000 a month, which is a thousand more
        than the lease allows in the first year. On a month that has
        not happened it is not an over-charge, because no rent is due
        for it at all.
        """
        assessment = assess_lease(
            self._ended_lease(),
            (make_invoice(amount=11_000.0, lease_month=73),),
            (),
            policy(),
        )
        assert assessment.findings == ()
        assert assessment.overcharged == 0.0

    def test_a_month_beyond_the_end_date_of_a_live_lease_is_not_compared(self):
        """The same on a lease that has not ended.

        A lease that ends on the thirtieth of June 2026 and runs to
        the review as at of the same day is still running. The lease
        runs for twelve months, from July 2025 to June 2026, and the
        landlord has sent an invoice for month thirteen, which is
        after the end of the term and before the review has even been
        done.

        The invoice is for 11,000 a month, a thousand more than the
        lease allows. It is not an over-charge, because no rent is due
        for a month that has not happened.
        """
        lease = make_lease(
            start_date=date(2025, 7, 1),
            end_date=date(2026, 6, 30),
            base_rent=120_000.0,
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=11_000.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.findings == ()
        assert assessment.overcharged == 0.0

    def test_the_last_month_of_the_term_is_still_a_month_of_rent(self):
        """The term runs for twelve months and the last one counts.

        A lease from the first of July 2025 to the thirtieth of June
        2026 runs for twelve months. Month twelve is June 2026, and
        the business pays rent for it.

        The invoice for that month is a thousand more than the lease
        allows, so a schedule that treated the last month of the term
        as a month that had not happened would find nothing.

        A schedule that counted the months that had **elapsed** rather
        than the months in the term would call the last month of
        every lease a month that had not happened, and would let the
        last invoice on every lease go unchecked.
        """
        lease = make_lease(
            start_date=date(2025, 7, 1),
            end_date=date(2026, 6, 30),
            base_rent=120_000.0,
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=11_000.0, lease_month=12),),
            (),
            policy(),
        )
        assert len(assessment.findings) == 1
        assert assessment.overcharged == pytest.approx(1_000.0)

    def test_a_lease_that_has_not_ended_is_not_closed(self):
        lease = make_lease(start_date=date(2020, 1, 1), end_date=date(2028, 12, 31))
        assessment = assess_lease(
            lease, (make_invoice(amount=10_000.0, lease_month=1),), (), policy()
        )
        assert assessment.ended is False
        assert assessment.verdict is not Verdict.CLOSED


class TestTheReviewDate:
    """A review that has not happened yet."""

    def test_a_review_that_has_not_arrived_is_not_overdue(self):
        """The lease starts after the date the review is done as at."""
        lease = make_lease(start_date=date(2026, 10, 1))
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_000.0, lease_month=1),),
            (),
            policy(),
        )
        assert assessment.review_due is False
        assert assessment.verdict is Verdict.WAIT_FOR_REVIEW

    def test_a_review_that_has_arrived_is_overdue(self):
        lease = make_lease(start_date=date(2024, 1, 1))
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_000.0, lease_month=1),),
            (),
            policy(),
        )
        assert assessment.review_due is True

    def test_the_review_date_comes_from_the_policy_not_the_clock(self):
        """The same book, reviewed on two different days.

        The date the review is done as at comes from the policy, so
        the answer does not change tomorrow.
        """
        lease = make_lease(start_date=date(2026, 3, 1))
        early = assess_lease(
            lease,
            (make_invoice(amount=6_000.0, lease_month=1),),
            (),
            policy(as_at=date(2026, 6, 30)),
        )
        late = assess_lease(
            lease,
            (make_invoice(amount=6_000.0, lease_month=1),),
            (),
            policy(as_at=date(2027, 6, 30)),
        )
        assert early.review_due is False
        assert late.review_due is True


class TestTheTolerance:
    """The difference that is not worth a dispute."""

    def test_a_difference_inside_the_tolerance_is_not_an_error(self):
        lease = make_lease(escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_000.50, lease_month=1),),
            (),
            policy(tolerance=1.00),
        )
        assert assessment.findings == ()

    def test_a_difference_outside_the_tolerance_is_an_error(self):
        lease = make_lease(escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_005.00, lease_month=1),),
            (),
            policy(tolerance=1.00),
        )
        assert len(assessment.findings) == 1

    def test_a_clean_lease_has_nothing_wrong_with_it(self):
        lease = make_lease(escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_000.0, lease_month=1),),
            (),
            policy(),
        )
        assert assessment.findings == ()
        assert assessment.verdict is Verdict.ACCEPT
        assert assessment.severity is Severity.NONE
        assert assessment.amount_at_stake == 0.0


class TestTheSeverity:
    """How much a lease is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_not_the_rate(self):
        """A big lease with a small difference is still worth opening.

        The escalation rate is the same three per cent on a lease worth
        two hundred and forty thousand and on one worth twelve
        thousand, so a band cut on the rate says the same thing about
        every lease on the book. Here the rate is three per cent and
        the money at stake is 500, which is above the medium band.
        """
        big = make_lease(base_rent=240_000.0, escalation_percent=0.03)
        assessment = assess_lease(
            big,
            (make_invoice(amount=20_100.0, lease_month=13),),
            (),
            policy(medium_value=500.0),
        )
        assert assessment.amount_at_stake == pytest.approx(500.0)
        assert assessment.severity is Severity.MEDIUM

    def test_a_large_amount_at_stake_is_critical(self):
        lease = make_lease(base_rent=240_000.0, escalation_percent=0.03)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=60_000.0, lease_month=13),),
            (),
            policy(critical_value=25_000.0),
        )
        assert assessment.severity is Severity.CRITICAL

    def test_a_small_amount_at_stake_is_low(self):
        lease = make_lease()
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_100.0, lease_month=1),),
            (),
            policy(),
        )
        assert assessment.severity is Severity.LOW

    def test_a_clean_lease_has_no_severity(self):
        lease = make_lease()
        assessment = assess_lease(
            lease, (make_invoice(amount=10_000.0, lease_month=1),), (), policy()
        )
        assert assessment.severity is Severity.NONE


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        clean = make_lease(lease_id="LS-TEST-0002")
        over = make_lease(
            lease_id="LS-TEST-0003", base_rent=240_000.0, escalation_percent=0.03
        )
        under = make_lease(
            lease_id="LS-TEST-0004", base_rent=96_000.0, escalation_percent=0.05
        )
        return assess(
            Book(
                leases=(clean, over, under),
                invoices=(
                    make_invoice("LS-TEST-0002", amount=10_000.0, lease_month=1),
                    make_invoice("LS-TEST-0003", amount=21_100.0, lease_month=13),
                    make_invoice("LS-TEST-0004", amount=7_900.0, lease_month=13),
                ),
                policy=policy(),
            )
        )

    def test_the_two_totals_are_about_different_books(self):
        """They are never added together.

        An over-charge is money the business can get back and an
        under-charge is money it owes. A reader who compared them
        would be comparing money owed with money owed the other way.
        """
        assessments = self._book()
        assert total_overcharged(assessments) == pytest.approx(500.0)
        assert total_undercharged(assessments) == pytest.approx(500.0)

    def test_the_over_charge_total_does_not_include_the_shortfall(self):
        assessments = self._book()
        over = [
            a for a in assessments if a.overcharged > 0.0
        ]
        assert len(over) == 1
        assert total_overcharged(assessments) == pytest.approx(
            sum(a.overcharged for a in over)
        )

    def test_the_shortfall_total_does_not_include_the_over_charge(self):
        assessments = self._book()
        under = [
            a for a in assessments if a.undercharged > 0.0
        ]
        assert len(under) == 1
        assert total_undercharged(assessments) == pytest.approx(
            sum(a.undercharged for a in under)
        )

    def test_a_clean_lease_is_in_neither_total(self):
        assessments = self._book()
        clean = [a for a in assessments if not a.findings]
        assert len(clean) == 1
        assert total_overcharged(assessments) == pytest.approx(500.0)
        assert total_undercharged(assessments) == pytest.approx(500.0)

    def test_the_totals_say_how_many_leases_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments = self._book()
        assert overcharged_count(assessments) == 1
        assert undercharged_count(assessments) == 1


class TestTheVerdict:
    """What the business should do."""

    def test_an_over_charge_is_disputed(self):
        lease = make_lease(base_rent=240_000.0)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=20_500.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.verdict is Verdict.DISPUTE

    def test_a_shortfall_is_planned_for(self):
        lease = make_lease(base_rent=96_000.0, escalation_percent=0.05)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=8_300.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.verdict is Verdict.PLAN_FOR_SHORTFALL

    def test_a_sublease_over_charge_goes_to_the_head_tenant(self):
        """The tenant is not the head tenant and cannot claim back."""
        lease = make_lease(base_rent=240_000.0, is_sublease=True)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=20_500.0, lease_month=13),),
            (),
            policy(sublease_claimable=False),
        )
        assert assessment.verdict is Verdict.DISPUTE_THE_HEAD_TENANT

    def test_the_policy_can_make_a_sublease_claimable(self):
        """The setting has to do something, or it is a lie."""
        lease = make_lease(base_rent=240_000.0, is_sublease=True)
        assessment = assess_lease(
            lease,
            (make_invoice(amount=20_500.0, lease_month=13),),
            (),
            policy(sublease_claimable=True),
        )
        assert assessment.verdict is Verdict.DISPUTE

    def test_a_schedule_fault_comes_before_the_money(self):
        """The schedule is the more serious problem.

        A lease whose schedule is wrong has every month's rent wrong
        for a reason, and the money on it is a consequence. The
        schedule is what has to be put right.
        """
        lease = make_lease(
            escalation_type=EscalationType.CPI,
            base_rent=120_000.0,
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=10_500.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.verdict is Verdict.CORRECT_THE_SCHEDULE

    def test_an_ended_lease_is_closed_whatever_else_is_true_of_it(self):
        """Nothing can be done about a lease that has run out."""
        lease = make_lease(
            start_date=date(2020, 1, 1),
            end_date=date(2025, 12, 31),
            base_rent=240_000.0,
        )
        assessment = assess_lease(
            lease,
            (make_invoice(amount=20_500.0, lease_month=13),),
            (),
            policy(),
        )
        assert assessment.verdict is Verdict.CLOSED


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        assessments = assess(
            Book(
                leases=(
                    make_lease(
                        lease_id="LS-TEST-0005",
                        base_rent=240_000.0,
                        escalation_percent=0.03,
                    ),
                    make_lease(lease_id="LS-TEST-0006", base_rent=48_000.0),
                ),
                invoices=(
                    make_invoice("LS-TEST-0005", amount=60_000.0, lease_month=13),
                    make_invoice("LS-TEST-0006", amount=4_100.0, lease_month=1),
                ),
                policy=policy(critical_value=25_000.0),
            )
        )
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_difference_counts_tell_the_reader_what_was_found(self):
        assessments = assess(
            Book(
                leases=(make_lease(base_rent=240_000.0),),
                invoices=(make_invoice(amount=20_500.0, lease_month=13),),
                policy=policy(),
            )
        )
        counts = difference_counts(assessments)
        assert counts[DifferenceKind.OVER_CHARGED] == 1
