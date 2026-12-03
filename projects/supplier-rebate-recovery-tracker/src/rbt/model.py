"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about the business* or a *fact
about its spending*. The judgements live in `engine.py`; the reading
lives in `report.py`.

The vocabulary matters here more than in most tools, because the whole
subject is a distinction that businesses routinely blur:

- a **rebate** is money the supplier owes the business back;
- a **tier** is the band of spending that earns a rate;
- **qualifying spend** is the spend that counts towards the tier, which
  is often not all of the spend;
- the **claim** is what the business asks for, and there is usually a
  **deadline**;
- and **recoverable** means it can still be claimed: earned, unclaimed,
  and before the deadline.

A rebate that is earned but past its deadline is not recoverable. It is
money the business has already lost, and a tool that reports it as
recoverable is a tool that will have the business chasing something
that cannot be chased.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Tier(str, Enum):
    """What the business has earned with a supplier.

    The tiers are listed from the bottom up, because that is the order
    a business climbs them in.
    """

    NONE = "none"
    """The business has not reached any tier. There is no rebate and
    nothing to claim."""

    REACHED = "reached"
    """The business has reached a tier and earned a rebate."""

    CLOSER = "closer"
    """The business has not reached a tier, but is close enough to one
    that chasing it is worth doing."""

    LAPSED = "lapsed"
    """The business reached a tier and earned a rebate, and the window
    to claim it has closed."""


class Verdict(str, Enum):
    """What to do about the rebate."""

    CLAIM = "claim"
    """There is money the business is owed and has not claimed, it can
    still be claimed, and it is worth the email."""

    MINOR = "minor"
    """There is money the business is owed and can still claim, but it
    is too small to be worth the email.

    This is not the same as MONITOR. MONITOR means there is nothing to
    do; this means there is something to do and it is not worth doing
    on its own. The business may still want to know it is owed money,
    and it may still be worth claiming in bulk with other claims, so
    the tool reports it rather than dropping it.
    """

    RENEGOTIATE = "renegotiate"
    """The window has closed, so the money is gone, but the same thing
    will happen again next period unless the agreement changes."""

    CHASE = "chase"
    """The business is close enough to a tier that spending a little
    more is worth more than the rebate is worth."""

    MONITOR = "monitor"
    """Nothing to do: no tier is in reach and nothing is owed."""


@dataclass(frozen=True)
class Band:
    """One tier of the agreement.

    A band says: spend this much, and get this much back.
    """

    #: The spending that has to be reached for this band to apply.
    threshold: float

    #: The share of the qualifying spend that comes back as a rebate.
    rate: float

    #: What the band is called, for the reader.
    name: str = ""

    def __post_init__(self) -> None:
        if self.threshold < 0:
            raise ValueError("a threshold cannot be negative")
        if not 0.0 <= self.rate <= 1.0:
            raise ValueError("a rebate rate must be between 0 and 1")


@dataclass(frozen=True)
class Agreement:
    """What the supplier promised.

    The agreement is the promise. The spend is what the business did
    against it. Whether the promise was kept, and whether the money is
    still available, is the engine's judgement.
    """

    #: Who the supplier is.
    supplier: str

    #: The tiers, in ascending order of threshold.
    bands: tuple[Band, ...]

    #: The share of the spend that counts towards the tier and towards
    #: the rebate. The rest is spend the supplier does not pay a
    #: rebate on -- freight, tooling, one-off charges -- and it must
    #: not be counted, because counting it would inflate both the tier
    #: and the rebate.
    qualifying_share: float = 1.0

    #: How long the business has to claim a rebate after the period
    #: ends, in days. Zero means the claim window has already closed.
    claim_window_days: int = 90

    def __post_init__(self) -> None:
        if not 0.0 <= self.qualifying_share <= 1.0:
            raise ValueError("a qualifying share must be between 0 and 1")
        if self.claim_window_days < 0:
            raise ValueError("a claim window cannot be negative")

    @property
    def best_band(self) -> Band | None:
        """The highest band, which is the one worth reaching for."""
        if not self.bands:
            return None
        return max(self.bands, key=lambda b: b.threshold)


@dataclass(frozen=True)
class Period:
    """One period of spending with a supplier."""

    #: Which period this is, for the reader.
    label: str

    #: What the business spent with the supplier in this period.
    spend: float

    #: How many days are left to claim the rebate for this period. A
    #: negative number means the window closed that many days ago.
    days_to_claim: int

    def __post_init__(self) -> None:
        if self.spend < 0:
            raise ValueError("spend cannot be negative")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    supplier's price list.
    """

    #: The money by which a claim must be worth before it is worth
    #: chasing. A rebate below this is not worth an email.
    material_amount: float = 1_000.0

    #: The share of the rebate the business believes it will actually
    #: collect. Suppliers pay late, pay less than they owe, and refuse
    #: without a fight. A tool that assumes the whole rebate lands is a
    #  tool that overstates.
    collection_rate: float = 0.9

    #: The share of a rebate that is worth spending more money to reach.
    #: If the business is close to a tier, spending a little more on
    #: qualifying spend to reach it is worth it when the rebate that
    #: unlocks is worth more than the extra spend.
    chase_rate: float = 0.8

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if not 0.0 <= self.collection_rate <= 1.0:
            raise ValueError("a collection rate must be between 0 and 1")
        if not 0.0 <= self.chase_rate <= 1.0:
            raise ValueError("a chase rate must be between 0 and 1")


@dataclass(frozen=True)
class PeriodVerdict:
    """What the tool worked out about one period."""

    period: Period
    agreement: Agreement
    policy: Policy

    #: The spend that counts towards the tier and towards the rebate.
    qualifying_spend: float

    #: The band the qualifying spend reached, or None if it reached
    #: none.
    reached_band: Band | None

    #: The rebate the business earned, whether or not it can claim it.
    earned: float

    #: The rebate that can still be claimed: earned, unclaimed, and
    #: before the deadline. Zero when there is no such rebate.
    recoverable: float

    #: Whether the window to claim is still open.
    claimable: bool

    #: Whether the rebate has already been claimed.
    already_claimed: bool

    #: The tier: what the business has earned.
    tier: Tier

    #: What the business would have to spend to reach the next band,
    #: and what that would be worth. None when there is no next band.
    chase_spend: float | None

    #: What reaching the next band would be worth.
    chase_worth: float | None

    #: The plain-language reason for the verdict.
    reason_text: str

    @property
    def verdict(self) -> Verdict:
        """What to do about this period.

        A rebate the business will not bother to claim is not a claim.
        The material amount is what the business says a claim has to be
        worth before it is worth the email, and a claim below it is
        reported as not worth making -- otherwise the tool tells the
        reader to claim fifty-seven pounds on the same page as it tells
        them that fifty-seven pounds is not worth claiming.
        """
        if self.recoverable >= self.policy.material_amount:
            return Verdict.CLAIM
        if self.tier is Tier.LAPSED:
            return Verdict.RENEGOTIATE
        # The chase is checked before the small claim, because a chase
        # is worth more than the small claim it would sit alongside.
        # Checking the small claim first would hide the chase entirely
        # on a period that happened to have both.
        if self.chase_worth is not None and self.chase_worth > 0:
            return Verdict.CHASE
        if self.recoverable > 0:
            return Verdict.MINOR
        return Verdict.MONITOR


@dataclass(frozen=True)
class Book:
    """Every period with every supplier, and what to do about them."""

    #: The verdicts, biggest recoverable amount first.
    verdicts: tuple[PeriodVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_recoverable(self) -> float:
        """What the business can still claim, across every period."""
        return sum(v.recoverable for v in self.verdicts)

    @property
    def total_earned(self) -> float:
        """What the business earned, claimed or not."""
        return sum(v.earned for v in self.verdicts)

    @property
    def total_lapsed(self) -> float:
        """What the business earned and then let go of.

        This is only the money lost to a **closed window**. The money
        the business does not expect to collect on a claim that is
        still open is not lost -- it is the collection rate, and it is
        counted separately. Adding the two together and calling the
        sum "let go of" would blame the deadline for money the
        supplier simply paid late, or paid less than they owed.
        """
        return sum(v.earned for v in self.verdicts if v.tier is Tier.LAPSED)

    @property
    def total_uncollected(self) -> float:
        """What the business expects not to collect on **open** claims.

        The collection rate is the business's own view of how much of
        a rebate it will really be paid. The difference between what
        was earned and what will be collected is this number, and it
        is not a loss -- it is the price of the business being
        realistic about suppliers.

        This does **not** include the money lost to a closed window.
        A lapsed rebate was earned and never recoverable, so the whole
        of it is in `total_lapsed`, and counting it here as well would
        put the same money in two totals and let the reader add them
        together and get a loss twice over.
        """
        return sum(
            v.earned - v.recoverable
            for v in self.verdicts
            if v.tier is not Tier.LAPSED
        )

    @property
    def worth_claiming(self) -> tuple[PeriodVerdict, ...]:
        """The periods the tool says to claim."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.CLAIM)

    @property
    def worth_claiming_total(self) -> float:
        """What the periods worth claiming would bring in.

        This is **not** the same as `total_recoverable`. The recoverable
        total includes claims that are too small to be worth chasing,
        and a headline that introduces the list of claims worth making
        has to quote the list.
        """
        return sum(v.recoverable for v in self.worth_claiming)
