"""The inputs: the licences, the assignments, the directory, the usage.

A business buys software on seat licences. Every year the vendor quotes
the same number of seats the business bought last year, whether or not
the people are still there. The business then pays for seats nobody
uses, seats held by people who left months ago, and tools that do the
same job as another tool it already pays for.

This tool reads what the business has already got -- the licence
agreements, the assignment records, the identity directory and the
product usage logs -- and works out which licences to cut, ramp or
renegotiate at renewal, what each of those is worth, and when the
business has to decide.

Two measures matter and they are not the same measure. **Assignment**
tells you who could use a licence. **Usage** tells you who does. A seat
assigned to somebody who never logs in is still a seat the business is
paying for, and a seat that somebody uses every day but which nobody
recorded as assigned is a seat the business is about to lose at
renewal. Both are read here, and neither is used in place of the other.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Billing(str, Enum):
    """How the vendor bills for the licence."""

    #: One charge for the whole term, paid at the start of it.
    ANNUAL = "annual"

    #: A charge every month, on the same seats.
    MONTHLY = "monthly"


class FindingKind(str, Enum):
    """What is wrong with a licence.

    These are not all the same. A seat held by somebody who has left is
    a mistake that can be undone this afternoon. A licence nobody opens
    is a decision to be made at renewal. Two tools doing the same job is
    a question for a human, not a rule.
    """

    #: A seat is assigned to somebody who has left the business.
    SEAT_HELD_BY_LEAVER = "seat_held_by_leaver"

    #: A seat is assigned to somebody who is here, but who never used
    #: the licence in the period measured.
    SEAT_ASSIGNED_BUT_UNUSED = "seat_assigned_but_unused"

    #: Nobody uses the licence at all.
    NO_ACTIVE_USERS = "no_active_users"

    #: Two licences cover the same job and both are still in use.
    POSSIBLE_DUPLICATE = "possible_duplicate"

    #: The licence is used on a peak rather than on a normal month, and
    #: the business is billed on the peak.
    PEAK_BILLED = "peak_billed"


class Verdict(str, Enum):
    """What the business should do about a licence.

    The tool does not decide to cancel anything. It says what the
    options are worth and which one is worth most, and leaves the
    decision with the business.
    """

    #: Renew it as it is. Nothing is wrong with it.
    RENEW = "renew"

    #: Renew it, but on fewer seats than last year.
    CUT = "cut"

    #: Renew it on fewer seats, and take them down over a period rather
    #: than all at once, where the vendor will allow it.
    RAMP = "ramp"

    #: Go back to the vendor and try to get a better price for what is
    #: really being used.
    RENEGOTIATE = "renegotiate"

    #: Leave it alone for now. It is not up for renewal yet.
    NOT_YET = "not_yet"


class Severity(str, Enum):
    """How much a licence is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Contract:
    """The agreement a licence is bought under.

    Some of the terms live here rather than on the licence, because
    they belong to the agreement: the notice period the vendor requires
    before the term can be ended, and the discount for committing early.
    """

    #: The business's own reference for the agreement.
    contract_id: str

    #: How many days before the term ends the business has to tell the
    #: vendor it is not renewing. ``None`` where the contract says
    #: nothing about notice, which means there is no deadline to miss.
    renewal_notice_days: int | None = None

    #: The discount the vendor offers for committing to the next term
    #: early, as a fraction. ``None`` where the contract offers no
    #: discount at all.
    early_commitment_discount: float | None = None

    #: How many days before the term ends the commitment has to be
    #: made for the discount to apply. ``None`` where the contract
    #: offers no discount.
    early_commitment_days: int | None = None

    #: Whether the vendor will let the seat count come down over a
    #: period rather than all at once.
    offers_ramp: bool = False

    #: The name of the job the licence does. Two licences with the same
    #: job and the same department are the ones the tool points at as
    #: possible duplicates.
    job_function: str = ""

    #: The department the licence belongs to.
    department: str = ""


@dataclass(frozen=True, slots=True)
class License:
    """One software licence the business pays for."""

    #: The business's own reference for the licence.
    license_id: str

    #: Who the vendor is.
    vendor: str

    #: What the product is called.
    product: str

    #: The agreement the licence is bought under.
    contract_id: str

    #: How many seats the business is licensed for.
    licensed_seats: int

    #: What one seat costs for the whole term.
    unit_price: float

    #: When the current term started.
    term_start: date

    #: When the current term ends.
    term_end: date

    #: Whether the vendor bills for the whole term at once or monthly.
    billing: Billing = Billing.ANNUAL

    #: Whether the licence renews by itself if nobody says otherwise.
    auto_renews: bool = True

    #: The shortest term the vendor will sell, where the contract says.
    minimum_term_months: int | None = None

    #: Whether this licence is bought on a true-up basis, where the
    #: business is billed for the seats it actually uses rather than
    #: for the seats it holds.
    #:
    #: This changes what the tool can say about the money, and it is
    #: worth being precise about why. On a licence billed for the seats
    #: it holds, an idle seat is money the business pays for and gets
    #: nothing for, so cutting it at the renewal saves real money. On a
    #: true-up licence the vendor bills for the seats that were actually
    #: used, so an idle seat is not billed for in the first place and
    #: there is nothing to save by giving it up. Claiming a saving there
    #: would put a number on the page that no invoice will ever reduce.
    #:
    #: The tool therefore reads a true-up licence on a **usage** basis:
    #: the money is what the seats in use cost, and the waste is what
    #: the seats in use waste. The reader can tell which basis was used
    #: because the report says so on the licence's own block.
    is_true_up: bool = False


@dataclass(frozen=True, slots=True)
class Person:
    """One person in the business's directory."""

    #: The business's own reference for the person.
    person_id: str

    #: The department the person is in.
    department: str

    #: The date the person left the business, where they have. ``None``
    #: for somebody who is still here.
    left_the_company_on: date | None = None

    #: Whether the person is still here. A person with no leaving date
    #: is still here, whatever their status field says.
    status: str = "active"


@dataclass(frozen=True, slots=True)
class Assignment:
    """A licence given to a person or to a team.

    An assignment says who could use the licence. It does not say
    whether they do.
    """

    #: The licence the seats are on.
    license_id: str

    #: Who the seats are held by. A person id or a team name.
    holder: str

    #: How many seats are held.
    seats: int = 1

    #: When the seats were assigned.
    assigned_on: date | None = None

    #: When the seats were given back, where they have been. ``None``
    #: for seats that are still held.
    released_on: date | None = None

    #: Whether the holder is a team rather than a person. A team has
    #: no leaving date, because a team does not leave.
    is_team: bool = False


@dataclass(frozen=True, slots=True)
class Usage:
    """What the product logs say about a period.

    The usage log is the evidence of what is really used. A licence
    with no usage record at all is not a licence nobody uses; it is a
    licence nobody has measured, and the tool says so rather than
    guessing.
    """

    #: The licence the usage is for.
    license_id: str

    #: The period the usage covers.
    period: str

    #: How many seats were actually active in the period.
    active_seats: int

    #: How many logins or calls were recorded.
    events: int = 0

    #: Whether this period was a peak rather than a normal one.
    is_peak: bool = False


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the vendor
    sets, and they are the numbers the report is written against.
    """

    #: The share of active seats below which a licence counts as
    #: underused.
    underuse_ratio: float = 0.5

    #: The share of active seats above which a licence is being billed
    #: on a peak rather than on a normal month.
    peak_ratio: float = 0.9

    #: The value bands the severity is cut at.
    critical_value: float = 100_000.0
    high_value: float = 50_000.0
    medium_value: float = 20_000.0

    #: The date the renewal decision is made as at.
    as_at: date | None = None

    #: How many days ahead of the term ending the business treats a
    #: licence as one it has to decide about now.
    renewal_window_days: int = 90

    #: How many days before a deadline the tool starts calling it
    #: close.
    notice_window_days: int = 30


@dataclass(frozen=True, slots=True)
class Book:
    """Everything the tool was given to work on."""

    licenses: tuple[License, ...]
    assignments: tuple[Assignment, ...]
    people: tuple[Person, ...]
    usage: tuple[Usage, ...]
    contracts: tuple[Contract, ...]
    policy: Policy = field(default_factory=Policy)

    def contract_for(self, contract_id: str) -> Contract | None:
        """The agreement with this id, where the book has one."""
        for contract in self.contracts:
            if contract.contract_id == contract_id:
                return contract
        return None

    def person_for(self, person_id: str) -> Person | None:
        """The person with this id, where the directory has one."""
        for person in self.people:
            if person.person_id == person_id:
                return person
        return None


class BillingBasis(str, Enum):
    """What the vendor bills this licence on.

    Two kinds of licence look the same on an invoice and are not the
    same thing to the business. A licence billed on **seats** costs
    money whether or not anybody uses it, so an idle seat is money the
    business is wasting and giving it up at the renewal saves real
    money. A licence billed on **usage** only costs money for the seats
    that were actually used, so an idle seat is never billed for and
    there is nothing to save by giving it up.

    The report has to say which one a licence is, because the money
    beside it means different things on each. Reading a usage-billed
    licence as though it were billed on seats would put a saving on the
    page that no invoice will ever reduce.
    """

    #: The business pays for every seat it holds, used or not.
    SEATS = "seats"

    #: The business pays for the seats that were actually used.
    USAGE = "usage"


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing wrong with a licence."""

    kind: FindingKind

    #: Why the tool thinks this, in a sentence a reader can check.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: How many seats the finding is about.
    seats: int = 0

    #: What the money is worth, where the finding has a money figure.
    #: ``None`` where the finding is a flag rather than a cost.
    amount: float | None = None


@dataclass(frozen=True, slots=True)
class LicenseAssessment:
    """What the tool worked out about one licence."""

    license: License

    #: The findings on this licence. A licence with nothing wrong with
    #: it has none.
    findings: tuple[Finding, ...]

    #: What the business should do about this licence.
    verdict: Verdict

    #: The seats the business is licensed for.
    licensed_seats: int

    #: The seats that are assigned to somebody who is still here.
    held_by_current_staff: int

    #: The seats that are assigned to somebody who has left.
    held_by_leavers: int

    #: The seats the product logs say were actually used.
    active_seats: int

    #: The money this licence costs for the whole term.
    term_cost: float

    #: The money the business would save by cutting to the seats it
    #: really needs.
    saving_from_cut: float

    #: The money the business would save by ramping down over a period
    #: rather than all at once. ``None`` where the vendor does not offer
    #: a ramp, because there is then no such figure.
    saving_from_ramp: float | None = None

    #: The money the early commitment discount would save on the seats
    #: the business keeps. ``None`` where the contract offers no
    #: discount, because there is then no such money.
    saving_from_discount: float | None = None

    #: The date the business has to tell the vendor it is not renewing.
    #: ``None`` where the contract sets no notice period.
    notice_deadline: date | None = None

    #: The number of days between the review date and the notice
    #: deadline. Negative where the deadline has already gone by, which
    #: is the case the business most needs to hear about. ``None``
    #: where there is no deadline.
    days_to_deadline: int | None = None

    #: Whether the licence is up for renewal as at the policy's date.
    up_for_renewal: bool = False

    #: What the tool is worth worrying about.
    severity: Severity = Severity.NONE

    #: What the vendor bills this licence on. ``SEATS`` for an ordinary
    #: licence, ``USAGE`` for a true-up one. The report prints it so a
    #: reader can tell a licence billed for what it holds from one
    #: billed for what it uses, because the money beside each means a
    #: different thing.
    billed_on: BillingBasis = BillingBasis.SEATS

    @property
    def amount_at_stake(self) -> float:
        """What the reader should weigh this licence by.

        This is the money the business would save if it did the thing
        the tool recommends -- cut the licence, or ramp it down, or
        renegotiate it. It is not the licence's whole cost, because a
        licence that is used well is not money in trouble.

        It is worth being explicit about why this is not the licence's
        term cost. The term cost is what the business pays; the saving
        is what it gets back. A reader who wants to know what a licence
        costs has that in the licence's own block. The reader who wants
        to know what to do about it has this.
        """
        return max(
            self.saving_from_cut,
            self.saving_from_ramp or 0.0,
        )

    @property
    def seat_gap(self) -> int:
        """How many seats are paid for and not used.

        A seat held by somebody who has left is a seat the business is
        paying for and cannot use. A seat held by somebody who is here
        but who never logged in is a seat the business is paying for
        and does not need. Both are gaps, and both are counted.
        """
        return max(0, self.licensed_seats - self.active_seats)
