"""The judgement: what an anti-dumping order will cost, and what is
still exposed.

The arithmetic here has to be right in a particular way, because the
business will check it against a customs bill:

- the **base** is stated every time. A rate is a rate on the declared
  value or on the authority's value, and the two are different bases
  with different numbers on them;
- the **cap** splits the shipment. The units under the cap get the
  low rate and the units over it get the full rate, so the duty on a
  shipment is not one rate times one quantity;
- the **deposit already paid** reduces what is owed, and the report
  says what is left rather than what the total was; and
- a **de minimis** shipment is not dutiable at all, and a tool that
  charges duty on it is inventing a cost.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    Exposure,
    Order,
    Policy,
    Severity,
    Shipment,
    Status,
)

#: How close two amounts have to be before they are the same. Money is
#: not a measurement, so a difference of a hundredth of a cent did not
#: happen.
MONEY_EPSILON = 1e-9


def _split_by_cap(shipment: Shipment) -> tuple[float, float]:
    """The units under the cap and the units over it.

    The cap is a quantity for the whole period, not for the
    shipment. Whatever earlier shipments used comes off it first, so
    the shipment that crosses the cap carries the whole difference
    rather than a share of it.
    """
    order = shipment.order
    if order.cap_quantity <= 0:
        # No cap: every unit is under it.
        return shipment.quantity, 0.0

    room = order.cap_quantity - shipment.cap_used_before
    if room <= 0:
        return 0.0, shipment.quantity
    if shipment.quantity <= room:
        return shipment.quantity, 0.0
    return room, shipment.quantity - room


def _duty_on(
    quantity: float,
    unit_value: float,
    rate: float,
) -> float:
    """The duty on a quantity at a rate, on a base value."""
    return quantity * unit_value * rate


def _status_for(
    shipment: Shipment,
    policy: Policy,
    declared_value: float,
    authority_value: float,
    covered: float,
    final_duty: float,
    shortfall: float,
    repricing_ratio: float,
) -> Status:
    """Where the shipment stands."""
    order = shipment.order

    if repricing_ratio >= policy.credibility_threshold:
        # The authority has worked out a value so far above the
        # declared one that the shipment cannot be let through on the
        # declaration. This is not a duty calculation; it is a
        # decision about the paperwork.
        return Status.REPRICING

    if final_duty <= MONEY_EPSILON:
        # No duty is due, so there is nothing outstanding.
        return Status.CLEAR

    # The cover is everything put up against the duty: the cash
    # deposit collected on this shipment and anything already paid.
    # Measuring it against the cash deposit alone would say the
    # business is exposed when it has already covered most of the
    # assessment.
    cover = covered / final_duty if final_duty > 0 else 0.0
    if cover < policy.cover_threshold:
        # The deposit will not cover the assessment. The business is
        # exposed to a bill it has not paid.
        return Status.EXPOSURE

    if repricing_ratio > policy.repricing_threshold:
        # The deposit is enough, but the base is wrong, so the duty is
        # going to be assessed on a bigger number.
        return Status.UNDER_DEPOSITED

    return Status.CLEAR


def _severity_for(status: Status, shortfall: float, repricing_ratio: float) -> Severity:
    """How much it matters."""
    if status is Status.REPRICING:
        return Severity.CRITICAL
    if status is Status.EXPOSURE:
        return Severity.CRITICAL if shortfall > 0 else Severity.HIGH
    if status is Status.UNDER_DEPOSITED:
        return Severity.HIGH
    return Severity.NONE


def _reason_for(
    shipment: Shipment,
    policy: Policy,
    status: Status,
    declared_value: float,
    authority_value: float,
    covered: float,
    final_duty: float,
    shortfall: float,
    units_under_cap: float,
    units_over_cap: float,
    repricing_ratio: float,
) -> str:
    """Why it is what it is, in a sentence."""
    order = shipment.order

    if units_over_cap > 0:
        cap_note = (
            f" {units_under_cap:,.0f} units are under the cap of"
            f" {order.cap_quantity:,.0f} and {units_over_cap:,.0f} are over it,"
            f" so the two are charged at different rates"
        )
    else:
        cap_note = ""

    if status is Status.REPRICING:
        return (
            f"the authority has valued the goods at {authority_value:,.2f} against"
            f" a declared {declared_value:,.2f}, which is {repricing_ratio:.2f} times"
            f" the declaration, so the declaration cannot be used"
        )

    if status is Status.EXPOSURE:
        return (
            f"the {covered:,.2f} put up against the final duty of"
            f" {final_duty:,.2f} does not cover it, so {shortfall:,.2f} is still"
            f" owed.{cap_note}"
        )

    if status is Status.UNDER_DEPOSITED:
        return (
            f"the {covered:,.2f} put up against the duty of {final_duty:,.2f}"
            f" leaves {shortfall:,.2f} still owed, and the authority has valued"
            f" the goods at {authority_value:,.2f} against a declared"
            f" {declared_value:,.2f}, which is {repricing_ratio:.2f} times"
            f" the declaration, so the duty will be assessed on the larger base"
        )

    if final_duty <= MONEY_EPSILON:
        return (
            f"no duty is due on this shipment -- the goods are outside the"
            f" measure, or below the de minimis value"
        )

    return (
        f"the {covered:,.2f} put up against the final duty of {final_duty:,.2f}"
        f" covers it in full.{cap_note}"
    )


def _action_for(
    status: Status,
    shortfall: float,
    repricing_ratio: float,
    policy: Policy,
) -> str:
    """What to do about it."""
    if status is Status.REPRICING:
        return (
            "do not ship on this declaration -- get the exporter's price"
            " records and the authority's valuation reconciled before the"
            " goods move, because the authority will not accept the"
            " declaration"
        )

    if status is Status.EXPOSURE:
        return (
            f"set aside {shortfall:,.2f} for the part of the assessment the"
            f" deposit does not reach, and ask the exporter to confirm the"
            f" price basis before the next shipment"
        )

    if status is Status.UNDER_DEPOSITED:
        return (
            f"set aside {shortfall:,.2f} for the part of the duty the deposit"
            f" does not reach, and check the declared value against the"
            f" authority's before the next shipment, because the duty is"
            f" assessed on the larger number"
        )

    return "nothing to do"


def _exposure_for(shipment: Shipment, policy: Policy) -> Exposure:
    """Work out what one shipment is exposed to."""
    order = shipment.order

    units_under_cap, units_over_cap = _split_by_cap(shipment)

    declared_value = shipment.quantity * shipment.declared_unit_value

    # The authority's value only applies if the authority has said.
    # If it has not, the declared value is the only base there is.
    if order.authority_unit_value > 0:
        authority_value = shipment.quantity * order.authority_unit_value
    else:
        authority_value = declared_value

    repricing_ratio = 1.0
    if declared_value > MONEY_EPSILON:
        repricing_ratio = authority_value / declared_value

    # The cash deposit is collected on the declared value: that is what
    # the business has declared and what it has paid on.
    cash_deposit = _duty_on(
        shipment.quantity, shipment.declared_unit_value, order.cash_deposit_rate
    )

    # The final duty is assessed on the authority's value, and the two
    # halves of the shipment get their own rates. A capped measure
    # charges the low rate up to the cap and the full rate over it, so
    # charging both halves at the full rate would double the duty on
    # the units that are still inside the cap.
    # The rate that applies to the units under the cap only exists
    # when there is a cap. An order with no cap is charged at the full
    # rate on everything, so charging it at the under-cap rate would
    # assess no duty at all.
    if order.cap_quantity > 0:
        rate_under = order.under_cap_rate
    else:
        rate_under = order.final_rate

    # The duty is a rate on a base. When the authority has said what
    # the goods are worth, that is the base. When it has not, the
    # declaration is the only base there is, and duty is still due.
    # Using the authority's unit value when the authority has not
    # stated one assesses no duty at all.
    base_unit_value = (
        order.authority_unit_value
        if order.authority_unit_value > 0
        else shipment.declared_unit_value
    )

    duty_under_cap = _duty_on(units_under_cap, base_unit_value, rate_under)
    duty_over_cap = _duty_on(units_over_cap, base_unit_value, order.final_rate)
    final_duty = duty_under_cap + duty_over_cap

    # What is still owed is the final duty less everything already put
    # up against it. The business hands over a cash deposit when the
    # goods cross the border and may have paid more on an earlier
    # shipment, so the amount covered is the deposit collected on this
    # shipment plus what has been paid, not the deposit paid alone.
    covered = shipment.deposit_paid + cash_deposit
    shortfall = max(0.0, final_duty - covered)

    cover = covered / final_duty if final_duty > MONEY_EPSILON else 0.0

    # A shipment below the de minimis value is not dutiable at all.
    if declared_value < policy.de_minimis_value:
        final_duty = 0.0
        shortfall = 0.0
        cash_deposit = 0.0
        cover = 0.0

    status = _status_for(
        shipment,
        policy,
        declared_value,
        authority_value,
        covered,
        final_duty,
        shortfall,
        repricing_ratio,
    )
    severity = _severity_for(status, shortfall, repricing_ratio)

    return Exposure(
        shipment=shipment,
        status=status,
        severity=severity,
        declared_value=declared_value,
        authority_value=authority_value,
        cash_deposit=cash_deposit,
        final_duty=final_duty,
        shortfall=shortfall,
        units_under_cap=units_under_cap,
        units_over_cap=units_over_cap,
        cover=cover,
        covered=covered,
        duty_under_cap=duty_under_cap,
        duty_over_cap=duty_over_cap,
        repricing_ratio=repricing_ratio,
        reason_text=_reason_for(
            shipment,
            policy,
            status,
            declared_value,
            authority_value,
            covered,
            final_duty,
            shortfall,
            units_under_cap,
            units_over_cap,
            repricing_ratio,
        ),
        action_text=_action_for(status, shortfall, repricing_ratio, policy),
    )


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
        """What is owed on top of the deposits, over the whole book.

        Every shipment is measured in the same currency, so unlike a
        quota there is nothing to keep apart here.
        """
        return sum(e.shortfall for e in self.exposures)


def assess(
    shipments: tuple[Shipment, ...],
    policy: Policy | None = None,
) -> Book:
    """Work out what every shipment is exposed to."""
    policy = policy or Policy()

    exposures = [_exposure_for(shipment, policy) for shipment in shipments]

    # The worst first. The reader works down the list.
    severity_order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    exposures.sort(
        key=lambda e: (severity_order[e.severity], -e.shortfall, e.order.order_id)
    )

    return Book(exposures=tuple(exposures), policy=policy)
