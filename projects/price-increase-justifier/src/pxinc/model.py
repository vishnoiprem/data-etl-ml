"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about the business* or a *fact about
a supplier's notice*. The judgements live in `engine.py`; the reading
lives in `report.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Reference(str, Enum):
    """Which yardstick a price is being measured against.

    A price increase has to be measured against something, and the
    something the buyer actually signed up to is not the same as the
    something that is fair.
    """

    CONTRACT = "contract"
    """The cap in the contract. What the buyer is *entitled* to pay.

    This is the enforceable reference. If the ask is above it, the buyer
    is being asked for more than the contract says.
    """

    BENCHMARK = "benchmark"
    """What the market charges for the same thing.

    This is the arguable reference. It is what "fair" means when nobody
    has agreed in advance what fair is.
    """

    NONE = "none"
    """Neither. There is no yardstick, and the tool cannot say what is fair.

    This is a real answer, not a failure. Most of the spend a business
    buys has no market price, and a tool that needs one to work works on
    a fifth of the book.
    """


class Outcome(str, Enum):
    """What to do about an increase.

    The names are what the reader would say out loud.
    """

    ACCEPT = "accept"
    """The ask is at or below the reference. There is nothing to argue about."""

    PUSH = "push"
    """The ask is above the reference. There is money on the line to argue about."""

    CHALLENGE = "challenge"
    """The ask is above the reference AND the notice was not served properly.

    The supplier gave less notice than the contract requires. That is a
    separate argument from the price, and it is worth more than the
    price argument.
    """

    NO_REFERENCE = "no_reference"
    """The tool cannot say what is fair, because nothing was told to it.

    Not a verdict of accept. A verdict of "not enough to say".
    """

    TOO_LATE = "too_late"
    """The date for deciding has passed.

    The money may still be negotiable, but it can no longer be *prevented*,
    and the tool has to say which of those it is talking about.
    """


@dataclass(frozen=True)
class Line:
    """One item in the supplier's notice.

    A notice covers a *basket*: a licence, a support retainer, hosting,
    professional services. Each has its own price and its own increase,
    and the money is not spread evenly between them.
    """

    #: What the line is called. Used in the report.
    line_name: str

    #: What the line costs today, for the period the increase applies to.
    current_price: float

    #: The increase the supplier has asked for, as a percentage.
    #: 9.0 means "nine percent more than the current price".
    requested_increase_pct: float

    #: The cap in the contract for this line, as a percentage.
    #: `None` means the contract does not cap this line.
    contract_cap_pct: float | None = None

    #: What the market charges for the same thing, as an increase over the
    #: same period. `None` means there is no market price for this line.
    benchmark_increase_pct: float | None = None

    def __post_init__(self) -> None:
        if self.current_price < 0:
            raise ValueError("a line cannot cost less than nothing")
        if self.requested_increase_pct < -100:
            raise ValueError("an increase cannot be below -100%")
        for name, value in (
            ("the contract cap", self.contract_cap_pct),
            ("the benchmark", self.benchmark_increase_pct),
        ):
            if value is not None and value < -100:
                raise ValueError(f"{name} cannot be below -100%")


@dataclass(frozen=True)
class Notice:
    """A supplier's notice of a price increase.

    One notice covers a basket of lines from one supplier.
    """

    #: Which supplier sent the notice.
    supplier_name: str

    #: The lines the notice covers.
    lines: tuple[Line, ...]

    #: The date the increased prices start to apply.
    effective_date: date

    #: How many days' notice the supplier gave.
    notice_days: int

    #: The date the notice was received.
    received_date: date

    #: What the business has budgeted for this spend in the period the
    #: increase applies to. `None` means the business has not said, and
    #: then no budget comparison is made.
    budgeted_spend: float | None = None

    def __post_init__(self) -> None:
        if not self.lines:
            raise ValueError("a notice must cover at least one line")
        if self.notice_days < 0:
            raise ValueError("a notice cannot have negative notice")
        if self.received_date > self.effective_date:
            raise ValueError("a notice cannot take effect before it was received")
        if self.budgeted_spend is not None and self.budgeted_spend < 0:
            raise ValueError("a budget cannot be less than nothing")

    @property
    def current_total(self) -> float:
        """What the basket costs today."""
        return sum(line.current_price for line in self.lines)

    @property
    def requested_total(self) -> float:
        """What the basket costs if the notice is accepted in full."""
        return sum(
            line.current_price * (1.0 + line.requested_increase_pct / 100.0)
            for line in self.lines
        )

    @property
    def overspend_vs_budget(self) -> float | None:
        """The overspend against the budget if the notice is accepted.

        The budget belongs to the *notice*, because a notice is one spend
        from one supplier and the buyer's plan has one line for it. The
        budget is compared once, in total, so it cannot be counted twice
        because the notice happens to cover several items.
        """
        if self.budgeted_spend is None:
            return None
        return self.requested_total - self.budgeted_spend


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    supplier's notice.
    """

    #: How many days the business needs to decide and act on an increase.
    #: The action deadline is the effective date less this.
    decision_lead_days: int = 30

    #: The minimum notice the contract requires of the supplier for a
    #: price change, in days. `None` means the contracts do not say.
    contract_min_notice_days: int | None = None

    #: The money above which an increase is worth a real negotiation,
    #: in the currency of the prices.
    material_amount: float = 500.0

    def __post_init__(self) -> None:
        if self.decision_lead_days < 0:
            raise ValueError("a decision cannot take negative days")
        if self.contract_min_notice_days is not None and self.contract_min_notice_days < 0:
            raise ValueError("a notice period cannot be negative")
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")


@dataclass(frozen=True)
class LineVerdict:
    """What the tool worked out about one line of the notice."""

    line: Line

    #: The price if the notice is accepted.
    requested_price: float

    #: The price the contract entitles the buyer to pay. `None` when the
    #: contract does not cap this line.
    entitled_price: float | None

    #: The price the market says is fair. `None` when there is no market
    #: price for this line.
    fair_price: float | None

    #: The yardstick this line was measured against.
    reference: Reference

    #: The increase the yardstick allows, as a percentage. `None` when
    #: there is no yardstick.
    reference_pct: float | None

    #: The money above what the buyer owes. `None` when there is no
    #: yardstick to measure against.
    #: This is the *enforceable* gap when the reference is the contract.
    excess_over_reference: float | None

    #: The money above what the contract caps the increase at. `None`
    #: when the contract does not cap this line.
    #:
    #: This exists independently of the reference. When the market is the
    #: lower yardstick the reference is the market, but the contract's
    #: cap is still a promise the supplier has broken, and the buyer is
    #: entitled to say so.
    excess_over_contract: float | None

    #: The money above what is fair. `None` when there is no benchmark.
    excess_over_benchmark: float | None

    #: The money the increase adds, whatever the reference says.
    increase_amount: float

    #: The money the buyer is owed over and above the reference on this
    #: line. This is the line's share of the negotiation.
    money_at_stake: float

    def __post_init__(self) -> None:
        if self.reference is Reference.NONE and self.excess_over_reference is not None:
            raise ValueError("a line with no reference has no excess over one")
        if self.reference is Reference.CONTRACT and self.entitled_price is None:
            raise ValueError("a line measured against the contract has an entitled price")


@dataclass(frozen=True)
class NoticeVerdict:
    """What the tool worked out about one supplier's notice."""

    notice: Notice

    #: The verdict on the notice as a whole.
    outcome: Outcome

    #: The per-line verdicts, ranked by the money at stake on the line.
    lines: tuple[LineVerdict, ...]

    #: The total money the increase adds.
    increase_amount: float

    #: The total money above what the buyer owes, where the contract
    #: caps at least one line. `None` when no line of the notice is
    #: capped -- which does NOT mean the contract is silent, it means
    #: the cap is above the ask or the line was measured against the
    #: market instead.
    enforceable_excess: float | None

    #: The total money above what the reference allows. This is the
    #: money the negotiation is actually about, and it is the lower of
    #: the enforceable and arguable gaps when both exist.
    disputed_excess: float

    #: The total money above what is fair, where a benchmark exists.
    #: `None` when no line of the notice has a benchmark.
    arguable_excess: float | None

    #: The date by which the business must decide. `None` when the date
    #: has passed.
    decision_deadline: date | None

    #: Whether the supplier gave less notice than the contract requires.
    notice_was_short: bool

    #: The overspend against the budget, where the business has said what
    #: the budget is.
    overspend_vs_budget: float | None

    #: The plain-language reason for the verdict.
    reason: str

    def __post_init__(self) -> None:
        if self.outcome is Outcome.NO_REFERENCE and self.enforceable_excess is not None:
            raise ValueError("a notice with no reference has no enforceable excess")


@dataclass(frozen=True)
class Plan:
    """Every notice in the book, and what to do about them."""

    #: The verdicts, ranked by what is at stake.
    verdicts: tuple[NoticeVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    #: The day the book was run.
    as_of: date

    @property
    def worth_raising(self) -> tuple[NoticeVerdict, ...]:
        """The notices worth a negotiation, most valuable first.

        A notice that needs no argument is not on the list, and neither
        is one the tool cannot judge. What is on the list is what the
        business would be foolish to let go of.
        """
        return tuple(
            v
            for v in self.verdicts
            if v.outcome in (Outcome.PUSH, Outcome.CHALLENGE, Outcome.TOO_LATE)
        )

    @property
    def total_increase(self) -> float:
        """The total money every notice in the book adds."""
        return sum(v.increase_amount for v in self.verdicts)

    @property
    def total_enforceable_excess(self) -> float:
        """The total money above what the buyer owes, where that is known."""
        return sum(v.enforceable_excess for v in self.verdicts if v.enforceable_excess is not None)

    @property
    def total_overspend(self) -> float:
        """The total overspend against the budgets, where budgets are known."""
        return sum(
            v.overspend_vs_budget for v in self.verdicts if v.overspend_vs_budget is not None
        )

    @property
    def counts(self) -> dict[Outcome, int]:
        """How many notices fell into each verdict."""
        counts = {outcome: 0 for outcome in Outcome}
        for verdict in self.verdicts:
            counts[verdict.outcome] += 1
        return counts
