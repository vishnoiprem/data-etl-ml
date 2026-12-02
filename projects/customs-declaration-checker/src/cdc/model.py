"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about a shipment*. The judgements
live in `engine.py`; the reading lives in `report.py`.

A customs declaration is a claim: "this shipment is worth this much,
it comes from this place, it is this kind of thing, so it owes this
much duty." Customs authorities check the claim against rules the
shipper is expected to know and frequently does not.

The vocabulary:

- a **declaration** is one shipment's entry: what it is, where it
  came from, what it was valued at, and what duty was paid on it;
- a **tariff line** is the classification of the goods -- an
  eight-digit code that carries a duty rate and, sometimes, extra
  measures;
- the **customs value** is what the goods are worth for duty
  purposes, and it is *not* always the invoice price;
- and the **duty paid** is what the declaration actually paid.

The distinction the whole tool turns on: a declaration that adds up
is not the same as a declaration that is **right**. A shipment can
be dutiable at 0% and be charged at 5% without anything failing to
add up, and that is where the money goes.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    """What to do about a declaration."""

    ACCEPT = "accept"
    """The declaration is correct: the right classification, the
    right value, and the right duty paid."""

    OVERPAID = "overpaid"
    """More duty was paid than the shipment owes. There is money to
    get back."""

    OVERPAID_SMALL = "overpaid_small"
    """More duty was paid than the shipment owes, but the difference
    is too small to claim."""

    UNDERPAID = "underpaid"
    """Less duty was paid than the shipment owes. There is no money
    back -- there is a liability, and it grows with every day the
    declaration is left unamended."""

    UNDERPAID_SMALL = "underpaid_small"
    """Less duty was paid than the shipment owes, but the difference
    is too small to be worth amending the declaration over."""

    MISCLASSIFIED = "misclassified"
    """The goods are classified under a tariff line that is not the
    one they belong under. Nothing about the arithmetic can be
    trusted until the classification is right."""

    PREFERENCE_WRONG = "preference_wrong"
    """The declaration claimed a preferential rate it does not
    qualify for. The whole difference is at risk, and the
    authority will ask for it."""

    VALUE_WRONG = "value_wrong"
    """The customs value is not the value the rules say it should
    be. The duty is wrong because the value it was charged on is
    wrong."""

    REVIEW = "review"
    """Nothing is wrong that the tool can name, but the declaration
    is worth a second look."""


class ValuationBasis(str, Enum):
    """How the customs value was worked out.

    Only the first of these is the invoice price, and it is the one
    the rules start from. The others are the exceptions, and each
    one has conditions attached.
    """

    TRANSACTION_VALUE = "transaction_value"
    """The price actually paid or payable for the goods, plus the
    additions the rules make and the deductions it allows."""

    COMPUTED_VALUE = "computed_value"
    """There is no transaction value -- the goods are not sold, or
    the sale is not between the right parties -- so the value is
    worked out from the build-up."""

    FALLBACK = "fallback"
    """Neither of the first two is available, so a further fallback
    is used. The authority does not get the benefit of the doubt."""

    UNKNOWN = "unknown"
    """Nobody has said how the value was worked out."""


class Preference(str, Enum):
    """The preferential treatment claimed, if any."""

    NONE = "none"
    """No preferential rate was claimed."""

    FTA = "fta"
    """A free trade agreement: the goods qualify for the agreement's
    preferential rate."""

    GSP = "gsp"
    """A generalised scheme of preferences: a developing country gets
    a reduced rate on its own account."""

    DVA = "dva"
    """A developing country agreement: a reduced rate that the
    exporting country must meet a threshold to keep."""

    UNKNOWN = "unknown"
    """A preference was claimed but nobody has said which."""


@dataclass(frozen=True)
class TariffLine:
    """One classification of goods, and what it costs to import."""

    #: The classification code.
    code: str

    #: What the line covers, for the reader.
    description: str

    #: The duty rate, as a share of the customs value.
    rate: float

    #: The preferential rate, when the line has one and the goods
    #: qualify for it. It is None when the line has no preference.
    preferential_rate: float | None = None

    #: Whether the line carries an additional measure -- an
    #: anti-dumping duty, a safeguard duty, or a statistical duty.
    #: These are charged on top of the ordinary rate and are not
    #: reduced by any preference.
    additional_measure: float = 0.0

    #: Whether the line is on the restricted list. A restricted line
    #: cannot be imported without a licence, whatever the rate.
    restricted: bool = False

    def __post_init__(self) -> None:
        if not 0.0 <= self.rate <= 1.0:
            raise ValueError("a duty rate must be between 0 and 1")
        if self.preferential_rate is not None:
            if not 0.0 <= self.preferential_rate <= 1.0:
                raise ValueError("a preferential rate must be between 0 and 1")
        if not 0.0 <= self.additional_measure <= 1.0:
            raise ValueError("an additional measure must be between 0 and 1")


@dataclass(frozen=True)
class Origin:
    """Where the goods came from, and what that means for the duty."""

    #: The country the goods were produced in.
    country: str

    #: Whether the goods qualify for the preferential rate of the
    #: agreement they are claiming.
    qualifies: bool = False

    def __post_init__(self) -> None:
        if not self.country:
            raise ValueError("a country cannot be empty")


@dataclass(frozen=True)
class Valuation:
    """What the goods are worth for duty purposes."""

    #: How the value was worked out.
    basis: ValuationBasis

    #: The customs value the declaration used.
    customs_value: float

    #: What the rules say the customs value should be. It is None
    #: when the tool cannot work it out, which is itself worth
    #: knowing.
    correct_value: float | None = None

    def __post_init__(self) -> None:
        if self.customs_value < 0:
            raise ValueError("a customs value cannot be negative")
        if self.correct_value is not None and self.correct_value < 0:
            raise ValueError("a customs value cannot be negative")


@dataclass(frozen=True)
class Declaration:
    """One shipment's customs entry."""

    #: A reference, for the reader.
    reference: str

    #: What was shipped, for the reader.
    description: str

    #: The tariff line the goods were declared under.
    declared_line: TariffLine

    #: Where the goods came from.
    origin: Origin

    #: What the goods are worth for duty purposes.
    valuation: Valuation

    #: The duty that was actually paid.
    duty_paid: float = 0.0

    #: The preferential treatment claimed.
    preference: Preference = Preference.NONE

    #: The tariff line the goods actually belong under. It is None
    #: when nobody has checked.
    correct_line: TariffLine | None = None

    def __post_init__(self) -> None:
        if self.duty_paid < 0:
            raise ValueError("duty cannot be negative")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    tariff schedule.
    """

    #: The money by which an over-payment must be worth before it is
    #: worth reclaiming.
    material_amount: float = 500.0

    #: The share of a wrongly-paid duty the business expects to get
    #: back. A refund is a negotiation with an authority, not a
    #: phone call to a supplier.
    recovery_rate: float = 0.50

    #: The smallest difference between a declared value and the
    #: correct one, as a share of the value, that is worth a
    #: question. Below it, the two are close enough that the
    #: difference is noise.
    value_tolerance: float = 0.05

    #: The share of a declaration above which the authority's
    #: attention is worth avoiding.
    risk_threshold: float = 0.20

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("a recovery rate must be between 0 and 1")
        if not 0.0 <= self.value_tolerance <= 1.0:
            raise ValueError("a value tolerance must be between 0 and 1")
        if not 0.0 <= self.risk_threshold <= 1.0:
            raise ValueError("a risk threshold must be between 0 and 1")


@dataclass(frozen=True)
class DeclarationVerdict:
    """What the tool worked out about one declaration."""

    declaration: Declaration
    policy: Policy

    #: The tariff line the goods belong under, once the tool has
    #: worked it out.
    correct_line: TariffLine | None

    #: The customs value the rules say should have been used.
    correct_value: float | None

    #: The duty the declaration should have paid.
    duty_owed: float

    #: The difference between the duty paid and the duty owed.
    #: Positive means too much was paid.
    difference: float

    #: The money the business expects to get back if it claims.
    recoverable: float

    #: Whether the declaration claimed a preference it does not
    #: qualify for.
    preference_invalid: bool

    #: Whether the declaration is on a restricted line without the
    #: authority to ship it.
    restricted: bool

    #: Why this declaration is what it is, in a sentence.
    reason_text: str

    #: What the business is exposed to if the authority assesses
    #: this declaration properly.
    #:
    #: For a declaration that is underpaid, or that was classified
    #: wrongly, or whose value is wrong, the difference between what
    #: was paid and what should have been paid is what the
    #: authority can ask for. For a declaration that was classified
    #: wrongly under a *higher* rate, the duty is what it should
    #: have been -- so the difference is what the business is
    #: already owed.
    exposure: float = 0.0

    @property
    def verdict(self) -> Verdict:
        """What to do about this declaration.

        The order here is the order the finding comes in. A
        misclassification comes first, because until the goods are in
        the right line nothing else can be worked out. A preference
        that is not qualified for comes next, because the whole
        difference is at stake. Then the value, and then the money.
        """
        if self.declaration.valuation.basis is ValuationBasis.UNKNOWN:
            return Verdict.REVIEW
        if self.restricted:
            return Verdict.MISCLASSIFIED
        if self.correct_line is not None and (
            self.correct_line.code != self.declaration.declared_line.code
        ):
            return Verdict.MISCLASSIFIED
        if self.preference_invalid:
            return Verdict.PREFERENCE_WRONG
        if self.correct_value is not None:
            gap = abs(self.correct_value - self.declaration.valuation.customs_value)
            if gap > 0:
                limit = self.declaration.valuation.customs_value * (
                    self.policy.value_tolerance
                )
                if gap > limit:
                    return Verdict.VALUE_WRONG
        if self.difference > 0:
            if self.recoverable >= self.policy.material_amount:
                return Verdict.OVERPAID
            return Verdict.OVERPAID_SMALL
        if self.difference < 0:
            if abs(self.difference) >= self.policy.material_amount:
                return Verdict.UNDERPAID
            return Verdict.UNDERPAID_SMALL
        return Verdict.ACCEPT


@dataclass(frozen=True)
class Book:
    """Every declaration, and what to do about them."""

    #: The verdicts, biggest claim first.
    verdicts: tuple[DeclarationVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_billed(self) -> float:
        """What was paid in duty, across every declaration."""
        return sum(v.declaration.duty_paid for v in self.verdicts)

    @property
    def total_owed(self) -> float:
        """What should have been paid, across every declaration."""
        return sum(v.duty_owed for v in self.verdicts)

    @property
    def total_overpaid(self) -> float:
        """What was paid above what was owed.

        This is the gross figure. It is not what the business will
        get back.
        """
        return sum(v.difference for v in self.verdicts if v.difference > 0)

    @property
    def total_underpaid(self) -> float:
        """What was paid below what was owed.

        This is money the business owes. It is not a saving, and it
        grows while the declaration is left unamended.
        """
        return sum(abs(v.difference) for v in self.verdicts if v.difference < 0)

    @property
    def total_recoverable(self) -> float:
        """What the business expects to get back from claiming.

        This is a share of the over-payment on the declarations worth
        claiming, and only those.
        """
        return sum(v.recoverable for v in self.worth_claiming)

    @property
    def total_claimed(self) -> float:
        """What the over-payments on the declarations worth claiming
        add up to.

        This is the figure the expected-back money is a share of.
        Adding the two to each other would double-count.
        """
        return sum(v.difference for v in self.worth_claiming if v.difference > 0)

    @property
    def total_misclassified(self) -> float:
        """What was paid on the declarations that were classified
        wrongly."""
        return sum(
            v.declaration.duty_paid
            for v in self.verdicts
            if v.verdict is Verdict.MISCLASSIFIED
        )

    @property
    def total_preference_at_risk(self) -> float:
        """What is at risk on the declarations that claimed a
        preference they do not qualify for.

        This is the duty the authority will assess on them, which is
        the money that is at risk of being asked for. It is not
        money that can be claimed back, and it is not the duty that
        was paid: a declaration that claimed a preference it does
        not qualify for usually paid *less* than it owed, so the
        money at risk is the money it should have paid and did not.
        """
        return sum(
            v.exposure
            for v in self.verdicts
            if v.preference_invalid
        )

    @property
    def worth_claiming(self) -> tuple[DeclarationVerdict, ...]:
        """The declarations the tool says to claim on.

        A declaration whose goods were classified wrongly is **not**
        in here, and neither is one whose preference was invalid.
        Both of those are things to settle with the authority
        rather than things to get money back on.
        """
        return tuple(v for v in self.verdicts if v.verdict is Verdict.OVERPAID)

    @property
    def claimed_references(self) -> tuple[str, ...]:
        """The references of the declarations worth claiming.

        The headline and the list have to cover the same
        declarations, so the headline names them and the list
        shows them.
        """
        return tuple(v.declaration.reference for v in self.worth_claiming)

    @property
    def total_exposure(self) -> float:
        """What the business is exposed to on the declarations it
        should settle.

        This is the money the authority can ask for if it assesses
        the declarations properly: the duty difference on the ones
        that were underpaid, and the duty it would assess on the
        ones whose classification or value is wrong.
        """
        return sum(v.exposure for v in self.worth_amending)

    @property
    def overpaid_elsewhere(self) -> float:
        """The over-payment that is not on a declaration worth
        claiming.

        This is the over-payment on the declarations the tool says
        to amend instead -- a misclassification, or a value that is
        wrong -- and on the over-payments too small to claim over.
        It is money the business has overpaid, but it is not money a
        claim will get back.
        """
        claimed = {v.declaration.reference for v in self.worth_claiming}
        return sum(
            v.difference
            for v in self.verdicts
            if v.difference > 0 and v.declaration.reference not in claimed
        )

    @property
    def worth_amending(self) -> tuple[DeclarationVerdict, ...]:
        """The declarations the tool says to amend before the
        authority finds them.

        A preference that is not qualified for is in here: the
        authority will ask for the difference, and the business would
        rather settle it than be found out.
        """
        return tuple(
            v
            for v in self.verdicts
            if v.verdict
            in (
                Verdict.UNDERPAID,
                Verdict.MISCLASSIFIED,
                Verdict.VALUE_WRONG,
                Verdict.PREFERENCE_WRONG,
            )
        )
