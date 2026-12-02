"""The judgement: what a customs valuation will cost, and what is still
exposed.

The arithmetic here has to survive being checked against a customs
bill, because the difference between two customs values is not a
dispute -- it is money the business has to find:

- the **customs value** is the declared price plus the adjustments the
  authority adds, and it is the base the duty is charged on;
- the **fair value** is what the authority substitutes when it will
  not accept the declared price, and the duty on it is the real
  liability;
- a **related-party** price is not taken on trust, so where the
  business has not supported it, the shipment is exposed even before
  anyone has revalued anything; and
- where there was **no sale to value**, the value has to be rebuilt
  backwards from the resale price, and a business that has not told
  the tool that price cannot be valued at all.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    METHOD_ORDER,
    Exposure,
    Method,
    Policy,
    Severity,
    Status,
    Valuation,
)

#: How close two amounts have to be before they are the same. Money is
#: not a measurement, so a difference of a hundredth of a cent did not
#: happen.
MONEY_EPSILON = 1e-9


def _method_for(valuation: Valuation, policy: Policy) -> Method:
    """Which method the authority would use.

    The order is fixed by the rules, not chosen by the business. The
    authority works down it and takes the first one that is available
    and acceptable.
    """
    if valuation.declared_unit_price > 0 and valuation.quantity > 0:
        # There is a sale to value.
        if valuation.related_party and policy.related_party_scrutiny:
            # A related-party price is only the transaction value if
            # it has been supported. Where it has not, the authority
            # moves down the list.
            if valuation.fair_unit_value > 0:
                # The business knows what an unrelated buyer would
                # pay, so there is something to test the price
                # against.
                return Method.TRANSACTION_VALUE
            if valuation.resale_unit_price > 0:
                return Method.DEDUCTIVE
            return Method.FALLBACK
        return Method.TRANSACTION_VALUE

    # There is no sale to value. The value has to be rebuilt.
    if valuation.resale_unit_price > 0:
        return Method.DEDUCTIVE
    if valuation.fair_unit_value > 0:
        return Method.SIMILAR
    return Method.FALLBACK


def _deductive_value(valuation: Valuation) -> float:
    """The fair value worked backwards from the resale price.

    The business charges its own customers a price. Take the margin
    off it and what is left is what the goods would have fetched from
    an unrelated buyer. This is the **whole shipment's** value, not a
    unit value, because the margin is on the whole of what the
    business sells.
    """
    net = valuation.resale_unit_price * (1.0 - valuation.resale_margin)
    return net * valuation.quantity


def _exposure_for(valuation: Valuation, policy: Policy) -> Exposure:
    """Work out what one shipment is exposed to."""
    declared_value = valuation.declared_value
    adjustments = valuation.adjustment_total

    # The customs value is the declared price plus what the authority
    # adds to it. The adjustments are additions, so they raise the
    # base and the duty with it.
    customs_value = declared_value + adjustments

    duty_at_declared = customs_value * valuation.duty_rate

    method = _method_for(valuation, policy)

    # The fair value is what the authority substitutes. Where there is
    # no sale to value, it is rebuilt from the resale price; where
    # there is, it is the price an unrelated buyer would have paid.
    if method is Method.DEDUCTIVE and valuation.declared_unit_price <= 0:
        fair_value = _deductive_value(valuation)
    elif (
        valuation.related_party
        and policy.related_party_scrutiny
        and valuation.fair_unit_value > 0
    ):
        # Only a related-party price can be revalued. Where the buyer
        # and the seller are unrelated, the price is what an unrelated
        # buyer paid, and the customs value is that price.
        fair_value = valuation.fair_unit_value * valuation.quantity
    else:
        fair_value = customs_value

    duty_at_fair = fair_value * valuation.duty_rate

    # The ratio of the authority's value to the customs value. When
    # there is no customs value to compare against -- because there
    # was no sale to value -- there is no ratio, and the reader is
    # told so by the status rather than by a number of one.
    revaluation_ratio = 1.0
    if customs_value > MONEY_EPSILON:
        revaluation_ratio = fair_value / customs_value

    # What is owed on top of the duty already paid. The duty paid was
    # collected on the declared price, so the extra is the difference
    # between the two duties.
    shortfall = max(0.0, duty_at_fair - valuation.duty_paid)

    cover = 0.0
    liability = max(duty_at_fair, duty_at_declared)
    if liability > MONEY_EPSILON:
        cover = valuation.duty_paid / liability

    status = _status_for(
        valuation, policy, method, revaluation_ratio, cover, shortfall
    )
    severity = _severity_for(status, shortfall, revaluation_ratio, cover, policy)

    return Exposure(
        valuation=valuation,
        status=status,
        severity=severity,
        method=method,
        declared_value=declared_value,
        adjustments=adjustments,
        customs_value=customs_value,
        fair_value=fair_value,
        duty_at_declared=duty_at_declared,
        duty_at_fair=duty_at_fair,
        shortfall=shortfall,
        cover=cover,
        revaluation_ratio=revaluation_ratio,
        reason_text=_reason_for(
            valuation,
            policy,
            status,
            method,
            declared_value,
            adjustments,
            customs_value,
            fair_value,
            duty_at_declared,
            duty_at_fair,
            shortfall,
            revaluation_ratio,
        ),
        action_text=_action_for(status, method, shortfall, revaluation_ratio, policy),
    )


def _status_for(
    valuation: Valuation,
    policy: Policy,
    method: Method,
    revaluation_ratio: float,
    cover: float,
    shortfall: float,
) -> Status:
    """Where the shipment stands."""
    if revaluation_ratio >= policy.credibility_threshold:
        # The authority has valued the goods so far above the declared
        # price that the declaration cannot be used at all.
        return Status.REVALUED

    if valuation.declared_unit_price <= 0:
        # There was no sale to value. The customs value has to be
        # rebuilt, and whatever the authority rebuilds it to is the
        # base the duty is charged on. A shipment with no declared
        # price is not a shipment with no duty.
        return Status.RECONSTRUCTED

    if not (valuation.related_party and policy.related_party_scrutiny):
        # The buyer and the seller are unrelated. The price is the
        # price an unrelated buyer paid, which is what the customs
        # value is. The authority has no basis to revalue it, so a
        # fair value that happens to be on file changes nothing.
        if shortfall > 0:
            # The valuation is accepted, but the duty on it has not
            # been paid. That is money owed whatever the valuation
            # says, and it cannot be filed as nothing to do.
            #
            # The cover threshold does not decide this. It decides how
            # serious a shortfall is, not whether there is one. A
            # business that owes 4,000.00 on a 10,000.00 bill has
            # something to do, whatever proportion of the bill the
            # money already paid reaches.
            return Status.UNDER_PAID
        return Status.CLEAR

    if valuation.related_party and policy.related_party_scrutiny:
        if method in (Method.DEDUCTIVE, Method.FALLBACK):
            # There was a sale, but the authority will not take the
            # related-party price from it, and there is nothing to
            # rebuild it from either. The price has not been tested.
            return Status.UNSUPPORTED

    if revaluation_ratio > policy.revaluation_threshold:
        # The authority will revalue the goods and the duty goes up.
        return Status.REVALUED

    return Status.CLEAR


def _severity_for(
    status: Status,
    shortfall: float,
    revaluation_ratio: float,
    cover: float,
    policy: Policy,
) -> Severity:
    """How much it matters.

    Two things decide it. The first is what kind of problem it is:
    a declaration the authority will not accept is a different kind of
    problem from a bill that is larger than expected. The second is
    how much of the liability the money already paid reaches, which
    is what the cover threshold is for. A revaluation that has already
    been paid for is not worth acting on.
    """
    if status is Status.REVALUED:
        if revaluation_ratio >= policy.credibility_threshold:
            # The declared price cannot be used at all. The paperwork
            # has to be sorted out before the goods move.
            return Severity.CRITICAL
        if cover < policy.cover_threshold:
            # The money already paid does not reach enough of the
            # liability. The business is exposed to a bill it has not
            # budgeted for.
            return Severity.CRITICAL
        return Severity.HIGH if shortfall > 0 else Severity.MEDIUM

    if status is Status.UNSUPPORTED:
        # The price cannot be used. Whether the money has been set
        # aside or not, the shipment has to be dealt with.
        return Severity.HIGH

    if status is Status.RECONSTRUCTED:
        # The value has to be rebuilt, and whatever it is rebuilt to
        # is the base the duty is charged on. A large exposure here
        # matters.
        if cover < policy.cover_threshold and shortfall > 0:
            return Severity.HIGH
        return Severity.MEDIUM

    if status is Status.UNDER_PAID:
        # The valuation is fine. The bill has not been met, and the
        # business is about to be presented with one.
        return Severity.CRITICAL

    return Severity.NONE


def _reason_for(
    valuation: Valuation,
    policy: Policy,
    status: Status,
    method: Method,
    declared_value: float,
    adjustments: float,
    customs_value: float,
    fair_value: float,
    duty_at_declared: float,
    duty_at_fair: float,
    shortfall: float,
    revaluation_ratio: float,
) -> str:
    """Why it is what it is, in a sentence."""
    if status is Status.UNSUPPORTED:
        return (
            f"the seller and the buyer are related and the {declared_value:,.2f}"
            f" declared price has not been supported, so the authority will not"
            f" accept it and there is nothing to value the shipment from"
        )

    if status is Status.RECONSTRUCTED:
        return (
            f"there was no sale to value, so the customs value has to be rebuilt"
            f" from the resale price and the margin, and it comes to"
            f" {fair_value:,.2f}, which carries {duty_at_fair:,.2f} of duty and"
            f" leaves {shortfall:,.2f} still owed"
        )

    if status is Status.REVALUED:
        if revaluation_ratio >= policy.credibility_threshold:
            return (
                f"the authority has valued the goods at {fair_value:,.2f}"
                f" against a customs value of {customs_value:,.2f}, which is"
                f" {revaluation_ratio:.2f} times it, so the declared price cannot"
                f" be used"
            )
        return (
            f"the authority will value the goods at {fair_value:,.2f} against a"
            f" customs value of {customs_value:,.2f}, which is"
            f" {revaluation_ratio:.2f} times it, so the duty rises to"
            f" {duty_at_fair:,.2f} and {shortfall:,.2f} is still owed"
        )

    if status is Status.UNDER_PAID:
        return (
            f"the {declared_value:,.2f} declared price is the customs value and"
            f" the {duty_at_declared:,.2f} duty on it has not been paid, so"
            f" {shortfall:,.2f} is still owed"
        )

    # Nothing is owed. The duty already paid reaches the whole of the
    # duty on the customs value, and the reader is told so in the
    # words the report uses for it: the duty already paid. It is not
    # a deposit -- there is no deposit in a customs valuation, and
    # calling it one tells the reader the money is held somewhere and
    # will come back.
    if adjustments > 0:
        return (
            f"the {declared_value:,.2f} declared price plus the {adjustments:,.2f}"
            f" the authority adds to it makes a customs value of"
            f" {customs_value:,.2f}, and the {valuation.duty_paid:,.2f} of duty"
            f" already paid covers the {duty_at_declared:,.2f} duty on it"
        )

    return (
        f"the {declared_value:,.2f} declared price is the customs value and the"
        f" {valuation.duty_paid:,.2f} of duty already paid covers the"
        f" {duty_at_declared:,.2f} duty on it"
    )


def _action_for(
    status: Status,
    method: Method,
    shortfall: float,
    revaluation_ratio: float,
    policy: Policy,
) -> str:
    """What to do about it."""
    if status is Status.UNSUPPORTED:
        return (
            "put together the transfer-pricing file for this shipment -- the"
            " contract, the transfer-pricing study and the evidence that the"
            " price is the price an unrelated buyer would have paid -- because"
            " the authority will not accept the price without it"
        )

    if status is Status.RECONSTRUCTED:
        return (
            "put the resale price and the margin on file for this shipment,"
            " because the authority has to rebuild the value from them"
        )

    if status is Status.REVALUED:
        return (
            f"set aside {shortfall:,.2f} for the difference between the duty"
            f" paid and the duty the authority will assess, and check the"
            f" declared price against the authority's before the next shipment"
        )

    if status is Status.UNDER_PAID:
        return (
            f"set aside {shortfall:,.2f} for the duty on the customs value that"
            f" has not been paid"
        )

    return "nothing to do"


@dataclass(frozen=True)
class Book:
    """Every shipment, worked out."""

    #: The shipments.
    exposures: tuple[Exposure, ...] = ()

    #: The policy they were worked out under.
    policy: Policy = field(default_factory=Policy)

    @property
    def problems(self) -> tuple[Exposure, ...]:
        """The exposures that are worth telling someone about."""
        return tuple(
            e for e in self.exposures if e.severity not in (Severity.NONE, Severity.LOW)
        )

    @property
    def worst_severity(self) -> Severity:
        """The worst severity in the book."""
        order = {
            Severity.CRITICAL: 0,
            Severity.HIGH: 1,
            Severity.MEDIUM: 2,
            Severity.LOW: 3,
            Severity.NONE: 4,
        }
        if not self.exposures:
            return Severity.NONE
        return min(self.exposures, key=lambda e: order[e.severity]).severity

    @property
    def total_shortfall(self) -> float:
        """What is owed on top of the duties already paid."""
        return sum(e.shortfall for e in self.exposures)


def assess(
    valuations: tuple[Valuation, ...],
    policy: Policy | None = None,
) -> Book:
    """Work out what every shipment is exposed to."""
    policy = policy or Policy()

    exposures = [_exposure_for(valuation, policy) for valuation in valuations]

    severity_order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    exposures.sort(
        key=lambda e: (severity_order[e.severity], -e.shortfall, e.valuation.valuation_id)
    )

    return Book(exposures=tuple(exposures), policy=policy)
