"""The inputs: the leases, the rent actually invoiced, and what the business knows.

A business leases office or warehouse space. The lease says the rent
goes up on a schedule -- a fixed percentage each year, a fixed step
amount, in line with an inflation index, or on a "greater of X or the
index" review. The landlord raises the rent. The tenant's finance team
pays what is invoiced.

Over a multi-year lease the two drift apart, and they drift apart in
more than one direction. Sometimes the landlord applies an escalation
the lease does not permit, and the tenant has been overpaying for
years. Sometimes the landlord misses an escalation it was entitled to,
and the tenant will be caught out at the next review. Sometimes the
schedule itself is wrong -- an index read for the wrong period, a
rent-free period dated wrongly -- and no amount of money fixes that,
because the whole schedule is built on it.

This package works out what the rent should be for each period, what
was actually invoiced, where the two disagree, and which direction the
disagreement runs in. The direction matters: an over-charge is money
the business can get back, and an under-charge is money it owes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class EscalationType(str, Enum):
    """How the rent goes up under the lease.

    The four are not variations on one thing. Two of them are
    arithmetic the landlord does, one of them is arithmetic the
    business has to look up, and one of them is a choice between two
    figures.
    """

    #: The rent goes up by a fixed percentage each year.
    FIXED_PERCENT = "fixed_percent"

    #: The rent goes up by a fixed amount each year.
    FIXED_AMOUNT = "fixed_amount"

    #: The rent goes up in line with an inflation index.
    CPI = "cpi"

    #: The rent goes up by the greater of a fixed figure and the index.
    GREATER_OF = "greater_of"


class IndexPeriod(str, Enum):
    """Which index reading the lease asks for.

    This is worth being fussy about. A lease that says "the index for
    the review date" and a lease that says "the average index for the
    twelve months before the review" are asking for different numbers,
    and using the wrong one moves every year of the schedule.
    """

    #: The reading published on the review date itself.
    REVIEW_DATE = "review_date"

    #: The average of the readings over the year before the review.
    PRIOR_YEAR_AVERAGE = "prior_year_average"

    #: The most recent reading published on or before the review date.
    LATEST_AVAILABLE = "latest_available"


class ChargeKind(str, Enum):
    """What a rent invoice covers.

    Base rent and service charge are two different things under almost
    every lease, and the escalation clauses nearly always apply to base
    rent only. Adding them together is the single most common way a
    rent spreadsheet gets the wrong answer.
    """

    #: The rent for the space itself.
    BASE_RENT = "base_rent"

    #: The service charge -- rates, cleaning, maintenance and the like.
    SERVICE_CHARGE = "service_charge"


class DifferenceKind(str, Enum):
    """What is wrong between the lease and the invoices.

    The directions are kept apart on purpose. Money the landlord has
    taken that it was not entitled to is recoverable; money it has not
    taken that it was entitled to is owed and is a risk at the next
    review; and a schedule that is built wrongly is neither, and is
    the most serious of the three because everything else on the lease
    rests on it.
    """

    #: The landlord has charged more than the lease allows.
    OVER_CHARGED = "over_charged"

    #: The landlord has charged less than the lease allows.
    UNDER_CHARGED = "under_charged"

    #: The landlord has not billed the base rent for a month at all.
    #:
    #: This is a different thing from an under-charge and it is kept
    #: apart because the two call for different words. An under-charge
    #: is money the landlord has invoiced and has billed too little of.
    #: A month that was never billed is money the landlord has simply
    #: not asked for yet, and it will ask for it later. Saying the
    #: landlord "charged less than the lease allows" about a month it
    #: never charged for would be wrong in both halves: it did not
    #: charge less, and there was nothing to charge less.
    #:
    #: The money is real -- the tenant will owe it -- so it counts
    #: towards the shortfall, but it is a shortfall the tenant has not
    #: been invoiced for yet, and the reason says so.
    NOT_BILLED = "not_billed"

    #: The schedule itself is wrong, whatever the money.
    SCHEDULE_FAULT = "schedule_fault"

    #: The lease offered the tenant a choice between two figures and
    #: the landlord took the greater one. The money is not wrong -- the
    #: lease says the greater is payable -- but the tenant was
    #: entitled to argue for the lower one, and the report has to say
    #: what that was. A finding with no money on it.
    GREATER_OF_CHOSEN = "greater_of_chosen"


class Verdict(str, Enum):
    """What the business should do about a lease."""

    #: Nothing is wrong. Carry on paying what is invoiced.
    ACCEPT = "accept"

    #: The landlord has over-charged. Put it to the landlord and claim
    #: the money back.
    DISPUTE = "dispute"

    #: The landlord has under-charged. Accept the invoice, but plan for
    #: the shortfall before the lease ends.
    PLAN_FOR_SHORTFALL = "plan_for_shortfall"

    #: The schedule is wrong. Get the schedule corrected in writing
    #: before any more money changes hands.
    CORRECT_THE_SCHEDULE = "correct_the_schedule"

    #: The review date has not arrived yet. There is nothing to do
    #: until it does.
    WAIT_FOR_REVIEW = "wait_for_review"

    #: The lease has ended. Nothing further will be invoiced.
    CLOSED = "closed"

    #: The landlord has over-charged on a sub-lease. The tenant is not
    #: the head tenant and cannot claim against the head lease, so the
    #: over-charge has to be taken up with the head tenant rather than
    #: claimed back.
    DISPUTE_THE_HEAD_TENANT = "dispute_the_head_tenant"

    #: The lease offered a choice between two figures and the
    #: landlord took the greater one. There is no money to claim
    #: back, but the index reading should be agreed in writing before
    #: the next review.
    AGREE_THE_READING = "agree_the_reading"


class Severity(str, Enum):
    """How much a lease is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Lease:
    """One lease.

    The terms are what the rent should be worked out from. Nothing here
    is a figure that has been paid; it is what the lease says.
    """

    #: The business's own reference for the lease.
    lease_id: str

    #: Who the landlord is.
    landlord: str

    #: What the space is, for the reader's benefit.
    property: str

    #: The date the lease starts. This is the date the rent-free
    #: period is measured from, which is why it matters so much.
    start_date: date

    #: The date the lease ends. Escalations that would have applied
    #: after this date are not exposure, because no rent is due after
    #: it.
    end_date: date

    #: The base rent at the start of the lease, per year.
    base_rent: float

    #: The service charge per year. It is not escalated unless the
    #: lease says so.
    service_charge: float = 0.0

    #: How many months at the start of the lease are rent free.
    rent_free_months: int = 0

    #: How the rent goes up.
    escalation_type: EscalationType = EscalationType.FIXED_PERCENT

    #: The percentage, where the lease escalates by a percentage.
    escalation_percent: float = 0.0

    #: The step amount, where the lease escalates by a fixed amount.
    escalation_amount: float = 0.0

    #: The fixed figure in a "greater of X or the index" review.
    greater_of_floor: float = 0.0

    #: How often the rent is reviewed, in months. A lease that reviews
    #: every year has this at twelve.
    review_frequency_months: int = 12

    #: Which index reading the lease asks for, where it indexes.
    index_period: IndexPeriod = IndexPeriod.REVIEW_DATE

    #: Where the index comes from, for the reader's benefit.
    index_source: str = ""

    #: Whether the lease is a sub-lease. A sub-lease is dealt with
    #: differently: the tenant is not the head tenant and cannot
    #: usually claim against the head lease.
    is_sublease: bool = False


@dataclass(frozen=True, slots=True)
class IndexReading:
    """One published reading of the inflation index.

    The date on the reading is the date the index was published for,
    and it is what decides which reading a lease that asks for a
    particular period is entitled to.
    """

    #: The date the reading is for.
    reading_date: date

    #: The index value.
    value: float


@dataclass(frozen=True, slots=True)
class Invoice:
    """One rent invoice the landlord has sent.

    This is what was actually paid, not what should have been paid.
    """

    #: The lease the invoice is on.
    lease_id: str

    #: The first day of the period the invoice covers.
    period_start: date

    #: The first day after the period the invoice covers.
    period_end: date

    #: The amount invoiced.
    amount: float

    #: What the invoice covers.
    charge_kind: ChargeKind = ChargeKind.BASE_RENT

    #: The month of the lease the invoice falls in, counted from the
    #: first month of the term. The first month of the term is month
    #: one.
    lease_month: int = 1


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the lease
    sets, and they are the numbers the report is written against.
    """

    #: The tolerance on a difference before it is treated as an error.
    #: Landlords and agents round, and a difference of a few pounds is
    #: not a dispute.
    tolerance: float = 0.01

    #: The value bands the severity is cut at.
    critical_value: float = 250_000.0
    high_value: float = 100_000.0
    medium_value: float = 25_000.0

    #: The date the review is done as at. A lease whose review date has
    #: not arrived by this date is not late.
    as_at: date | None = None

    #: Whether a sub-lease is treated as the business would treat a
    #: head lease. Where this is off, a sub-lease's over-charges are
    #: reported but not claimed back.
    sublease_claimable: bool = False


@dataclass(frozen=True, slots=True)
class Book:
    """The leases, the invoices, the index and the policy."""

    leases: tuple[Lease, ...]
    invoices: tuple[Invoice, ...]
    index_readings: tuple[IndexReading, ...] = ()
    policy: Policy = field(default_factory=Policy)


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing wrong between the lease and the invoices."""

    kind: DifferenceKind

    #: The money at stake, where there is money. Zero for a schedule
    #: fault, because a schedule fault is not itself a figure.
    amount: float

    #: Why the finding is what it is.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: The month of the lease the finding falls in, where it falls in
    #: one month.
    lease_month: int | None = None

    #: How many months of the term the finding covers. A finding that
    #: covers a lot of months is worth more attention than one that
    #: covers a single month, and the report says how many.
    months_affected: int = 1

    #: The figure the tenant was entitled to argue for, where the lease
    #: offered a choice. This is the lower figure on a "greater of"
    #: review, and it is what makes the difference arguable at all.
    alternative_amount: float | None = None


@dataclass(frozen=True, slots=True)
class LeaseAssessment:
    """What the tool worked out about one lease."""

    lease: Lease

    #: The findings on this lease, in the order they were found.
    findings: tuple[Finding, ...]

    #: What the business should do about this lease.
    verdict: Verdict

    #: How much the landlord has taken that the lease did not allow.
    overcharged: float

    #: How much the landlord has not taken that the lease allowed.
    undercharged: float

    #: What the business should weigh this lease by. The money that is
    #: in trouble: the over-charge that can be claimed back and the
    #: shortfall that is owed.
    amount_at_stake: float

    #: How much a lease is worth worrying about.
    severity: Severity

    #: Whether the lease has ended.
    ended: bool

    #: Whether the review date has passed.
    review_due: bool

    # There is deliberately no net figure here. A lease can over-charge
    # on one month and under-charge on another and net out to nearly
    # nothing while both are still real, and a single number on the
    # lease would hide that. The two directions are kept apart all the
    # way to the reader.
