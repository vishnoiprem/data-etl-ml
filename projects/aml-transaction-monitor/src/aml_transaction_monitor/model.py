"""The data model for AML transaction monitoring.

Anti-money-laundering monitoring watches a stream of transactions and
looks for patterns that suggest the money is not what it says it is.

The model here is built around one idea: **a pattern is only
interesting against a baseline.** A transaction of 9,000 is not
remarkable. Nine of them in a week, from a customer whose account
normally sees two transactions a month, is. So a customer has a
profile -- their expected activity -- and every typology is measured
against it.

The model captures that: a customer with a behavioural profile, the
transactions observed, the typologies the monitor knows about, and the
policy that says how much of each matters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class TransactionType(str, Enum):
    """What the transaction was."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"
    CASH_DEPOSIT = "cash_deposit"
    CASH_WITHDRAWAL = "cash_withdrawal"
    CARD_PAYMENT = "card_payment"
    CHEQUE = "cheque"
    CRYPTO_ONRAMP = "crypto_onramp"
    CRYPTO_OFFRAMP = "crypto_offramp"
    WIRE = "wire"


class Channel(str, Enum):
    """How the transaction happened."""

    CASH = "cash"
    CARD = "card"
    TRANSFER = "transfer"
    CHEQUE = "cheque"
    WIRE = "wire"
    CRYPTO = "crypto"
    ONLINE = "online"


class Direction(str, Enum):
    """Money in or money out."""

    IN = "in"
    OUT = "out"


class Typology(str, Enum):
    """The patterns the monitor knows about."""

    STRUCTURING = "structuring"
    RAPID_MOVEMENT = "rapid_movement"
    VELOCITY_SPIKE = "velocity_spike"
    ROUND_AMOUNTS = "round_amounts"
    FUNNEL = "funnel"
    DORMANT_BURST = "dormant_burst"
    CASH_HEAVY = "cash_heavy"
    HIGH_RISK_COUNTERPARTY = "high_risk_counterparty"
    CROSS_BORDER = "cross_border"
    SANCTIONS_TOUCH = "sanctions_touch"


class AlertSeverity(str, Enum):
    """How much attention an alert needs."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return {"low": 0, "medium": 1, "high": 2, "critical": 3}[self.value]


class AlertStatus(str, Enum):
    """Where an alert is in its life."""

    OPEN = "open"
    UNDER_REVIEW = "under_review"
    ESCALATED = "escalated"
    CLOSED_CLEAR = "closed_clear"
    CLOSED_SUSPICIOUS = "closed_suspicious"
    REPORTED = "reported"


class Disposition(str, Enum):
    """What to do with an alert."""

    MONITOR = "monitor"
    REVIEW = "review"
    ESCALATE = "escalate"
    FILE_SAR = "file_sar"
    CLOSE = "close"

    @property
    def rank(self) -> int:
        return {
            "close": 0,
            "monitor": 1,
            "review": 2,
            "escalate": 3,
            "file_sar": 4,
        }[self.value]


@dataclass(frozen=True)
class Transaction:
    """One movement of money.

    `counterparty_country` is empty for a domestic counterparty.
    `counterparty_is_high_risk` covers the case where the
    counterparty is on a list the bank treats as elevated, which is
    not the same as being sanctioned.
    """

    transaction_id: str
    customer_id: str
    date: date
    amount: float
    txn_type: TransactionType
    channel: Channel
    counterparty: str = ""
    counterparty_country: str = ""
    counterparty_is_high_risk: bool = False
    description: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "txn_type", TransactionType(self.txn_type))
        object.__setattr__(self, "channel", Channel(self.channel))
        if self.amount <= 0:
            raise ValueError(
                f"{self.transaction_id}: a transaction amount must be positive"
            )
        if not self.transaction_id.strip():
            raise ValueError("transaction_id cannot be empty")
        if not self.customer_id.strip():
            raise ValueError("customer_id cannot be empty")

    @property
    def direction(self) -> Direction:
        """Whether money came in or went out.

        The type says what the transaction was; this says which way
        the money moved. A cash deposit and a transfer in are both
        money arriving, and the typologies care about that rather than
        about the mechanism.
        """
        incoming = {
            TransactionType.DEPOSIT,
            TransactionType.TRANSFER_IN,
            TransactionType.CASH_DEPOSIT,
            TransactionType.CRYPTO_ONRAMP,
        }
        return (
            Direction.IN
            if self.txn_type in incoming
            else Direction.OUT
        )

    @property
    def is_cash(self) -> bool:
        return self.channel is Channel.CASH


@dataclass(frozen=True)
class BehaviourProfile:
    """What this customer normally does.

    This is the baseline every typology is measured against. It comes
    from the account's history -- twelve months of activity, or
    whatever the bank has.
    """

    customer_id: str
    expected_monthly_transactions: float = 4.0
    expected_monthly_volume: float = 3_000.0
    average_cash_ratio: float = 0.0
    months_active: int = 24
    last_activity_months_ago: int = 0
    is_expected_to_be_cash_business: bool = False
    usual_counterparty_countries: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.expected_monthly_transactions < 0:
            raise ValueError("expected monthly transactions cannot be negative")
        if self.expected_monthly_volume < 0:
            raise ValueError("expected monthly volume cannot be negative")
        if not 0.0 <= self.average_cash_ratio <= 1.0:
            raise ValueError("average cash ratio must be between 0 and 1")
        if self.months_active < 0:
            raise ValueError("months active cannot be negative")


@dataclass(frozen=True)
class Policy:
    """The bank's monitoring rules."""

    name: str = "Standard AML monitoring policy"

    #: A cash deposit at or above this has to be reported.
    cash_reporting_threshold: float = 10_000.0

    #: A single transaction below this is not worth reporting, but a
    #: pattern of them is.
    structuring_ceiling: float = 10_000.0

    #: The fraction of the ceiling below which a cash deposit counts
    #: as "just under" the threshold.
    #:
    #: Structuring is about the threshold, not about cash. A cafe
    #: taking 8,500 in cash over a week is a cafe, not a structurer;
    #: its deposits are nowhere near the line. A deposit of 9,900 is.
    #: The band is a judgement the bank makes, so it lives here.
    structuring_band: float = 0.85

    #: The window in which structuring is looked for.
    structuring_window_days: int = 7

    #: How many deposits below the threshold in the window count as
    #: structuring.
    structuring_minimum_count: int = 3

    #: The fraction of the window's cash deposits that must be below
    #: the threshold for the pattern to count.
    structuring_ratio: float = 0.7

    #: Money that comes in and goes out within this many days is
    #: moving rather than settling.
    rapid_movement_days: int = 3

    #: The fraction of money that has to leave within the window for
    #: the account to count as a pass-through.
    rapid_movement_ratio: float = 0.8

    #: Activity above this multiple of the expected volume is a
    #: spike.
    velocity_spike_multiple: float = 4.0

    #: The minimum number of transactions in the period for a spike to
    #: be measurable at all.
    velocity_minimum_transactions: int = 10

    #: A fraction of transactions that is exactly round.
    round_amount_ratio: float = 0.6

    #: How much bigger than the customer's typical transaction a
    #: round amount has to be to be interesting.
    #:
    #: A payroll of 2,450 is a multiple of 100 and it is also a
    #: payroll. The round amounts worth asking about are the ones
    #: that are both round and large relative to what the account
    #: normally sees.
    round_amount_multiple: float = 2.0

    #: The most alerts of one typology that get their own action.
    max_actions_per_typology: int = 1

    #: How many distinct sources have to converge for an account to
    #: look like a funnel.
    funnel_minimum_sources: int = 5

    #: Activity within this many days of the account waking up.
    dormant_burst_days: int = 30

    #: Above this share of cash activity is unusual.
    cash_heavy_ratio: float = 0.6

    #: The minimum volume for the cash ratio to mean anything.
    cash_heavy_minimum_volume: float = 20_000.0

    #: The score at which an alert is escalated.
    escalation_threshold: int = 60

    #: The score at which an alert is filed as a SAR.
    sar_threshold: int = 100

    #: The score at which the alert is simply closed.
    close_threshold: int = 20

    #: The window the monitor looks over.
    lookback_days: int = 90

    #: Jurisdictions that are sanctioned. A transaction with one of
    #: these is the most serious thing the monitor can find.
    sanctioned_countries: tuple[str, ...] = ("KP", "SY", "IR", "CU")

    def __post_init__(self) -> None:
        if self.cash_reporting_threshold <= 0:
            raise ValueError("the cash reporting threshold must be positive")
        if self.structuring_window_days <= 0:
            raise ValueError("the structuring window must be positive")
        if self.structuring_minimum_count < 2:
            raise ValueError(
                "structuring needs at least two deposits to be a pattern"
            )
        if not 0.0 <= self.structuring_ratio <= 1.0:
            raise ValueError("the structuring ratio must be between 0 and 1")
        if self.rapid_movement_days <= 0:
            raise ValueError("the rapid movement window must be positive")
        if not 0.0 <= self.rapid_movement_ratio <= 1.0:
            raise ValueError("the rapid movement ratio must be between 0 and 1")
        if self.velocity_spike_multiple <= 1.0:
            raise ValueError("a velocity spike must be more than one times normal")
        if not 0.0 <= self.round_amount_ratio <= 1.0:
            raise ValueError("the round amount ratio must be between 0 and 1")
        if self.round_amount_multiple <= 1.0:
            raise ValueError(
                "a round amount must be more than one times the typical transaction"
            )
        if self.structuring_band <= 0.0 or self.structuring_band > 1.0:
            raise ValueError("the structuring band must be greater than 0 and at most 1")
        if self.max_actions_per_typology < 1:
            raise ValueError("there must be room for at least one action per typology")
        if self.funnel_minimum_sources < 2:
            raise ValueError("a funnel needs at least two sources")
        if self.cash_heavy_ratio <= 0.0 or self.cash_heavy_ratio > 1.0:
            raise ValueError("the cash heavy ratio must be greater than 0 and at most 1")
        if not 0 <= self.close_threshold < self.escalation_threshold:
            raise ValueError("the close threshold must be below the escalation threshold")
        if self.escalation_threshold > self.sar_threshold:
            raise ValueError("the escalation threshold must not exceed the SAR threshold")
        if self.lookback_days <= 0:
            raise ValueError("the lookback window must be positive")


@dataclass(frozen=True)
class Alert:
    """One thing the monitor found.

    `typology` is what was seen, `points` is how much it moved the
    score, and the detail says what the monitor actually observed, in
    the numbers it observed it in.
    """

    code: str
    typology: Typology
    title: str
    detail: str
    points: int
    severity: AlertSeverity = AlertSeverity.MEDIUM
    transaction_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "typology", Typology(self.typology))
        object.__setattr__(self, "severity", AlertSeverity(self.severity))


@dataclass
class MonitoringResult:
    """The outcome of monitoring one customer."""

    customer_id: str
    score: int = 0
    alerts: list[Alert] = field(default_factory=list)
    transactions_reviewed: int = 0
    total_volume: float = 0.0
    disposition: Disposition = Disposition.MONITOR
    summary: str = ""

    @property
    def typologies(self) -> set[Typology]:
        return {a.typology for a in self.alerts}

    @property
    def highest_severity(self) -> AlertSeverity:
        if not self.alerts:
            return AlertSeverity.LOW
        return max((a.severity for a in self.alerts), key=lambda s: s.rank)

    @property
    def needs_escalation(self) -> bool:
        return self.disposition.rank >= Disposition.ESCALATE.rank

    @property
    def requires_sar(self) -> bool:
        return self.disposition is Disposition.FILE_SAR
