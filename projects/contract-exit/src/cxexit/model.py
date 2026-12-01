"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about a contract* or a *fact about
what the business would do instead*. The judgements live in `engine.py`;
the reading lives in `report.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class Replacement(str, Enum):
    """What the business would do instead of the contract.

    The replacement is not a number. It is a KIND, and each kind has its
    own cost shape.
    """

    SUPPLIER = "supplier"
    """Another supplier's contract. Like for like, with its own lead time."""

    IN_HOUSE = "in_house"
    """The work comes inside. No notice period and no overlap, but a
    one-off cost to move it and a different ongoing cost."""

    STOP = "stop"
    """The work stops. The old contract still has to be terminated, so the
    penalty still applies, but there is nothing to take its place."""

    NONE = "none"
    """Nothing has been decided yet.

    The tool can still say what staying costs and what the penalty is,
    but it cannot finish the comparison, and it says so.
    """


class Outcome(str, Enum):
    """What to do about the contract."""

    LEAVE = "leave"
    """Leaving is the cheaper way round, and the way out is open."""

    STAY = "stay"
    """Staying is the cheaper way round."""

    CANNOT_LEAVE = "cannot_leave"
    """There is no way out before a date, whatever the money says."""

    NOT_ENOUGH_TO_SAY = "not_enough_to_say"
    """The numbers are not there to decide.

    Not a verdict of stay. A verdict of "the business has not said
    enough yet".
    """


@dataclass(frozen=True)
class Contract:
    """A contract the business might want to be out of."""

    #: Which supplier the contract is with.
    supplier_name: str

    #: What the contract is called.
    contract_name: str

    #: The date the contract started.
    start_date: date

    #: The date the contract's term ends, if it has a fixed end.
    #: `None` means it runs on until terminated.
    end_date: date | None = None

    #: What the contract costs a month.
    monthly_cost: float = 0.0

    #: The months of the term that have already been paid for.
    months_used: int = 0

    #: The money the contract costs to terminate early, as a number of
    #: months of the fee. `None` means the contract has no termination
    #: clause at all.
    penalty_months: float | None = None

    #: A fixed sum to terminate early, on top of the penalty months.
    #: `None` means there is no fixed sum.
    penalty_amount: float = 0.0

    #: The notice the contract requires before it can be terminated, in
    #: days. `None` means the contract says nothing about notice.
    notice_days: int | None = None

    #: Whether the contract can be terminated at all before its end date.
    can_terminate: bool = True

    def __post_init__(self) -> None:
        if self.monthly_cost < 0:
            raise ValueError("a contract cannot cost less than nothing")
        if self.months_used < 0:
            raise ValueError("a contract cannot have negative months used")
        if self.penalty_months is not None and self.penalty_months < 0:
            raise ValueError("a penalty cannot be negative")
        if self.penalty_amount < 0:
            raise ValueError("a penalty cannot be negative")
        if self.notice_days is not None and self.notice_days < 0:
            raise ValueError("a notice period cannot be negative")
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("a contract cannot end before it starts")
        if not self.can_terminate and self.penalty_months is None:
            # A contract that cannot be terminated has no penalty either:
            # there is nothing to pay to do the impossible.
            pass


@dataclass(frozen=True)
class Alternative:
    """What the business would do instead.

    The alternative is where the money is. A contract's exit penalty is
    usually the smallest number in the decision.
    """

    #: Which kind of replacement this is.
    replacement: Replacement = Replacement.NONE

    #: What the replacement costs a month. `None` means the business has
    #: not said, and the comparison cannot be finished.
    monthly_cost: float | None = None

    #: How long the replacement takes to stand up, in days. `None` means
    #: the business has not said.
    lead_time_days: int | None = None

    #: The one-off cost of moving to the replacement. `None` means there
    #: is none, or none has been said.
    migration_cost: float = 0.0

    #: A reason for leaving that is not about money -- a supplier that
    #: keeps missing service levels, a business that has outgrown the
    #: contract. The tool reports it as a reason and does not pretend to
    #: have costed it.
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.monthly_cost is not None and self.monthly_cost < 0:
            raise ValueError("a replacement cannot cost less than nothing")
        if self.lead_time_days is not None and self.lead_time_days < 0:
            raise ValueError("a lead time cannot be negative")
        if self.migration_cost < 0:
            raise ValueError("a migration cannot cost less than nothing")

    @property
    def knows_the_cost(self) -> bool:
        """Whether the business has said what the replacement costs.

        Without this the tool can say what staying costs and what the
        penalty is, but it cannot say which is cheaper, and it says so
        rather than guessing.

        Work that stops is the exception: stopping costs nothing to
        replace, because there is nothing to replace. So the cost is
        known to be zero, and the comparison can be finished.
        """
        if self.replacement is Replacement.STOP:
            return True
        return self.monthly_cost is not None

    @property
    def effective_monthly_cost(self) -> float:
        """What the replacement costs a month, for the arithmetic.

        Work that stops costs nothing, whether or not the business said
        so. Anything else uses the number it was given, and nothing
        when it gave none -- the verdict catches that case before any
        of this reaches the arithmetic.
        """
        if self.replacement is Replacement.STOP:
            return 0.0
        if self.monthly_cost is None:
            return 0.0
        return self.monthly_cost


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    contract.
    """

    #: The money by which the two ways must differ before the difference
    #: is worth acting on. A difference below this is not a difference.
    material_amount: float = 1_000.0

    #: The number of days' notice the business needs to run an exit
    #: properly. It can serve more than the contract asks for.
    exit_lead_days: int = 30

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if self.exit_lead_days < 0:
            raise ValueError("a lead time cannot be negative")


@dataclass(frozen=True)
class ExitOption:
    """One way of getting out of the contract, and what it costs.

    The contractual notice is a floor, not a target: the business may
    serve more notice than the contract asks for, to avoid paying two
    suppliers at once. So there is more than one option, and the tool
    shows them.
    """

    #: The name of this option.
    label: str

    #: The date the old contract stops, if notice were served today.
    exit_date: date

    #: The notice being served, in days. Zero for an option that is not
    #: a notice at all -- letting a contract run out serves no notice.
    notice_days: int

    #: The months of the old contract paid for after today, including
    #: the notice period. These are the months the business pays the old
    #: supplier for.
    months_paid_for: float

    #: The money paid to the old supplier for those months.
    old_supplier_cost: float

    #: The months of the replacement bought during the same period.
    overlap_months: float

    #: The money paid to the replacement for those months.
    replacement_cost: float

    #: The penalty for terminating early.
    penalty: float

    #: The one-off cost of moving.
    migration_cost: float

    #: The total cost of leaving this way.
    total_cost: float

    #: The total cost of staying for the rest of the term.
    stay_cost: float

    @property
    def difference(self) -> float:
        """What leaving costs more than staying, in the money.

        Negative means leaving is cheaper. Zero means the same. This is
        the number the whole exercise is about.
        """
        return self.total_cost - self.stay_cost

    @property
    def has_a_gap(self) -> bool:
        """Whether this option leaves the business without the service.

        A gap is when the old contract ends before the replacement is
        ready. It is worse than an overlap: an overlap costs money, a
        gap costs the service.
        """
        return self.overlap_months < 0


@dataclass(frozen=True)
class ExitVerdict:
    """What the tool worked out about one contract."""

    contract: Contract
    alternative: Alternative
    policy: Policy

    #: The verdict.
    outcome: Outcome

    #: The ways of leaving, cheapest first.
    options: tuple[ExitOption, ...]

    #: The cost of staying for the rest of the term. Always knowable.
    stay_cost: float

    #: The months of the term that are left.
    months_remaining: float

    #: The money already paid for the term. Sunk: gone either way, and
    #: not part of any comparison.
    sunk_cost: float

    #: The plain-language reason for the verdict.
    reason: str

    #: The earliest date the contract can be left, when it cannot be
    #: left now. `None` when it can.
    earliest_exit_date: date | None = None

    #: The days from today until the contract ends of its own accord.
    #: `None` when it has no fixed end. This is the waiting option:
    #: the business can leave by doing nothing at all, and the cost of
    #: that is the stay cost.
    days_until_expiry: int | None = None

    @property
    def can_wait_it_out(self) -> bool:
        """Whether the business could simply wait for the contract to end.

        Waiting is not a way out -- it is staying, and it costs the stay
        cost. It is worth saying because it is the fallback when every
        way of leaving early costs more than staying.
        """
        return self.days_until_expiry is not None

    @property
    def cheapest_option(self) -> ExitOption | None:
        """The cheapest way of leaving, when there is one."""
        return self.options[0] if self.options else None

    @property
    def best_difference(self) -> float | None:
        """What leaving costs more than staying, at the cheapest option."""
        if not self.options:
            return None
        return self.options[0].difference


@dataclass(frozen=True)
class Plan:
    """Every contract in the book, and what to do about them."""

    #: The verdicts, ranked by what is at stake.
    verdicts: tuple[ExitVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    #: The day the book was run.
    as_of: date

    @property
    def worth_leaving(self) -> tuple[ExitVerdict, ...]:
        """The contracts the tool says to get out of, best first."""
        return tuple(v for v in self.verdicts if v.outcome is Outcome.LEAVE)

    @property
    def stuck(self) -> tuple[ExitVerdict, ...]:
        """The contracts the business cannot get out of."""
        return tuple(v for v in self.verdicts if v.outcome is Outcome.CANNOT_LEAVE)

    @property
    def total_stay_cost(self) -> float:
        """What staying with every contract in the book costs."""
        return sum(v.stay_cost for v in self.verdicts)

    @property
    def total_saving(self) -> float:
        """What leaving every contract the tool says to leave would save.

        Only the contracts whose verdict is LEAVE. A contract the tool
        could not decide, or could not leave, has no saving to book, and
        counting its difference would put money in the total that the
        business was never told it could have.
        """
        return sum(
            -v.best_difference
            for v in self.verdicts
            if v.outcome is Outcome.LEAVE and v.best_difference is not None
        )
