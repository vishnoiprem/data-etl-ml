"""The inputs and the policy.

A container sits somewhere it was not supposed to sit for longer than
it should have, and someone is being charged for it. This module holds
what the tool is told: the container, the charge, the contract, and the
rules the business runs on.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class ContainerType(str, Enum):
    """The kind of container, which sets the free time and the rate."""

    DRY_20 = "dry_20"
    DRY_40 = "dry_40"
    REEFER_20 = "reefer_20"
    REEFER_40 = "reefer_40"
    TANK_20 = "tank_20"
    OPEN_TOP_40 = "open_top_40"


class ChargeKind(str, Enum):
    """Which charge it is.

    Demurrage is the port's charge for the container sitting in the
    terminal. Detention is the carrier's charge for the container being
    outside the port with the customer. They are different charges on
    different days, and a bill that charges both for the same day is
    wrong.
    """

    DEMURRAGE = "demurrage"
    DETENTION = "detention"


class Party(str, Enum):
    """Who the charge is for the account of."""

    SHIPPER = "shipper"
    CONSIGNEE = "consignee"
    CARRIER = "carrier"


class Resolution(str, Enum):
    """What has to be done about the charge."""

    NOTHING_TO_DO = "nothing_to_do"
    PAY_IT = "pay_it"
    CONTEST_IT = "contest_it"
    GET_THE_CONTAINER_OUT = "get_the_container_out"
    RENEGOTIATE = "renegotiate"
    DO_NOT_PAY = "do_not_pay"


class Severity(str, Enum):
    """The band, cut on the money at stake."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class TariffBand:
    """One step of an escalating tariff.

    Charges do not run at one rate. The first days are cheap, then the
    rate steps up, and the last days are punishing. The bands are
    counted in days *inside* the band, not from the start, so a band
    that starts at day five applies to days five, six, seven and so on.
    """

    #: The first day this band covers, counted from the first chargeable
    #: day. Day one is the first day after the free time.
    from_day: int

    #: The charge for one day in this band.
    per_day: float


@dataclass(frozen=True, slots=True)
class Tariff:
    """The charges one container type attracts at one place."""

    #: The kind of charge this tariff is for.
    kind: ChargeKind

    #: The container type it applies to.
    container_type: ContainerType

    #: The days allowed before anything is charged.
    free_days: int

    #: The escalating steps of the tariff.
    bands: tuple[TariffBand, ...]

    #: The most the charge can reach. A cap is what stops a container
    #: that has been abandoned from running up an unbounded bill.
    #: None means there is no cap.
    cap: float | None = None


@dataclass(frozen=True, slots=True)
class Container:
    """One container and where it is.

    The container is what the charges are about: how long it has been
    out, whether it has been picked up, and whether it is still sitting
    somewhere it should not be.
    """

    #: The container's own reference.
    reference: str

    #: The container type.
    container_type: ContainerType

    #: The day the container came out of the port, or None while it is
    #: still inside.
    released_on: date | None

    #: The day the container was picked up, or None while it is still
    #: in the terminal.
    picked_up_on: date | None

    #: The day the container went back in. Only set once it has been
    #: returned.
    returned_on: date | None

    #: The party the charge is for the account of.
    liable_party: Party

    #: A note about the container.
    note: str = ""

    @property
    def is_returned(self) -> bool:
        """Whether the container has gone back."""
        return self.returned_on is not None


@dataclass(frozen=True, slots=True)
class TariffTable:
    """Every tariff the business is charged under."""

    #: The tariffs, keyed by the kind of charge and the container type.
    tariffs: dict[tuple[ChargeKind, ContainerType], Tariff]

    def for_charge(
        self,
        kind: ChargeKind,
        container_type: ContainerType,
    ) -> Tariff | None:
        """The tariff for one charge and container type.

        None means there is no tariff, so the charge cannot arise.
        """
        return self.tariffs.get((kind, container_type))

    def has_any(self, kind: ChargeKind, container_type: ContainerType) -> bool:
        """Whether the business is charged this kind of charge at all."""
        return (kind, container_type) in self.tariffs


@dataclass(frozen=True, slots=True)
class Policy:
    """The rules the business runs on."""

    #: The day the book is read as at.
    as_at: date

    #: The days allowed after the notice to retrieve before the charges
    #: can be charged back to the other party. A bill that runs on
    #: beyond this is chargeable to whoever was given the notice.
    charge_back_days: int

    #: The money at which a charge is worth contesting rather than
    #: paying.
    contest_threshold: float

    #: The money at which a charge has to be worked this week.
    critical_value: float

    #: The money at which a charge has to be worked this month.
    high_value: float

    #: The money at which a charge is worth noting.
    medium_value: float

    #: The cost of contesting one charge.
    contest_cost: float


@dataclass(frozen=True, slots=True)
class Charge:
    """One line on a bill."""

    #: The container the charge is about.
    container: Container

    #: Which charge it is.
    kind: ChargeKind

    #: The first day the charge runs from.
    from_day: date

    #: The last day the charge runs to.
    to_day: date

    #: The days the carrier bills for. This is what the carrier says,
    #: and it is the thing worth checking.
    billed_days: int

    #: The amount the carrier has billed.
    billed_amount: float

    #: The note on the bill line.
    note: str = ""


@dataclass(frozen=True, slots=True)
class ChargeAssessment:
    """What one line on the bill is really worth."""

    #: The charge as billed.
    charge: Charge

    #: The tariff it was read against.
    tariff: Tariff

    #: The policy the book was read against.
    policy: Policy

    #: The days that are actually chargeable, after the free time.
    chargeable_days: int

    #: The days the carrier billed for.
    billed_days: int

    #: The days the tariff allows. This is the same as
    #: ``chargeable_days``: what the carrier should have billed for.
    #: It is kept as its own name because the two questions -- how many
    #: days, and how much money -- have separate answers, and a bill can
    #: get one right and the other wrong.
    correct_days: int

    #: What the charge should be, at the tariff.
    correct_amount: float

    #: The amount the carrier has billed.
    billed_amount: float

    #: The difference: positive means the carrier has billed too much.
    overcharge: float

    #: Whether the carrier has billed days that are not chargeable at
    #: all.
    wrong_days_billed: bool

    #: Whether the charge has passed the point where it can still be
    #: charged back to the other party.
    charge_back_expired: bool

    #: Whether the amount is worth contesting.
    worth_contesting: bool

    #: Whether the container is still out, so the charge is still
    #: running.
    still_running: bool

    #: What the next day of the charge will cost. Zero for a charge
    #: that has stopped, because a stopped charge has no next day.
    next_day_cost: float

    #: What another seven days of the charge would cost if the
    #: container stayed where it is. This is the exposure, and it is
    #: more than seven times the next day's rate because the tariff
    #: escalates: a container left for a week does not cost seven days
    #: at the first rate, it costs one day at the first rate and six at
    #: the next.
    weekly_exposure: float

    #: The money the running charge is costing. This is what it has
    #: cost so far, plus what the next week would cost if nothing is
    #: done, because a charge that is still running has not finished
    #: costing anything yet.
    running_amount: float

    #: The resolution.
    resolution: Resolution

    #: The band.
    severity: Severity

    @property
    def amount_at_stake(self) -> float:
        """The money that can be saved or avoided."""
        return self.overcharge
