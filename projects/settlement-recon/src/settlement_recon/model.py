"""The data a settlement reconciliation is built from.

A card scheme sends a merchant a settlement file. It says what the
scheme thinks happened: what was taken, what was refunded, what was
charged back, what is being paid out. The merchant's own ledger says
what it thinks happened. The two are almost never identical, and the
difference is either a timing difference, a mistake, or fraud.

The vocabulary:

- a **scheme record** is one line of the settlement file
- a **ledger entry** is one line of the merchant's own record
- a **match** is a pair of them that say the same thing
- a **break** is anything left over: a scheme record with no ledger
  entry, a ledger entry with no scheme record, or a pair that says
  different things

The two ideas that catch people out:

**A break is not always an error.** Most breaks are timing. The scheme
settles a transaction on the day it happens; the merchant's ledger
records it on the day it posts. A transaction on the last day of the
month is a break in one file and not in the other, and chasing it is
wasted work. So a break has an age, and a break younger than a day is
expected rather than wrong.

**The scheme's word is not automatically right.** A merchant who
disputes a settlement has to be able to say which side is wrong. The
report therefore says which side is missing from a break, rather than
assuming the merchant's record is the truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class TransactionType(str, Enum):
    """What the scheme did with the transaction."""

    SALE = "sale"
    REFUND = "refund"
    CHARGEBACK = "chargeback"
    CHARGEBACK_REVERSAL = "chargeback_reversal"
    FEE = "fee"
    ADJUSTMENT = "adjustment"
    SETTLEMENT = "settlement"

    @property
    def is_debit(self) -> bool:
        """Whether this takes money away from the merchant."""
        return self in (
            TransactionType.FEE,
            TransactionType.CHARGEBACK,
            TransactionType.SETTLEMENT,
        )

    @property
    def is_credit(self) -> bool:
        """Whether this puts money into the merchant's account."""
        return self in (
            TransactionType.SALE,
            TransactionType.REFUND,
            TransactionType.CHARGEBACK_REVERSAL,
        )


class BreakReason(str, Enum):
    """Why two records did not agree."""

    MISSING_FROM_LEDGER = "missing_from_ledger"
    MISSING_FROM_SCHEME = "missing_from_scheme"
    AMOUNT_MISMATCH = "amount_mismatch"
    TYPE_MISMATCH = "type_mismatch"
    DATE_MISMATCH = "date_mismatch"
    CURRENCY_MISMATCH = "currency_mismatch"

    @property
    def description(self) -> str:
        """A sentence saying what the break is."""
        return {
            BreakReason.MISSING_FROM_LEDGER: "The scheme has it and the ledger does not.",
            BreakReason.MISSING_FROM_SCHEME: "The ledger has it and the scheme does not.",
            BreakReason.AMOUNT_MISMATCH: "Both sides have it but the amounts differ.",
            BreakReason.TYPE_MISMATCH: "Both sides have it but it is not the same kind of transaction.",
            BreakReason.DATE_MISMATCH: "Both sides have it but on different days.",
            BreakReason.CURRENCY_MISMATCH: "Both sides have it but in different currencies.",
        }[self]


class Resolution(str, Enum):
    """What should be done about a break."""

    #: Not yet worth looking at. The two sides simply have not met.
    PENDING = "pending"
    #: Timing. It will settle on its own.
    TIMING = "timing"
    #: A real difference that a person has to look at.
    INVESTIGATE = "investigate"
    #: A real difference that has been open long enough that it needs
    #: somebody senior to look at it.
    ESCALATE = "escalate"
    #: A dispute the merchant is raising with the scheme.
    DISPUTE = "dispute"
    #: Written off. Not worth the effort.
    WRITE_OFF = "write_off"

    @property
    def needs_action(self) -> bool:
        """Whether somebody has to do something about it."""
        return self in (
            Resolution.INVESTIGATE,
            Resolution.ESCALATE,
            Resolution.DISPUTE,
        )


@dataclass(frozen=True)
class SchemeRecord:
    """One line of the settlement file the scheme sent."""

    record_id: str
    transaction_type: TransactionType
    amount: float
    transaction_date: date
    currency: str = "GBP"
    reference: str = ""
    #: The merchant's own order or transaction reference, if the
    #: scheme carried one. This is the join key.
    merchant_reference: str = ""

    @property
    def signed_amount(self) -> float:
        """The amount with the direction folded in."""
        if self.transaction_type.is_debit:
            return -self.amount
        return self.amount


@dataclass(frozen=True)
class LedgerEntry:
    """One line of the merchant's own record."""

    entry_id: str
    transaction_type: TransactionType
    amount: float
    posting_date: date
    currency: str = "GBP"
    reference: str = ""
    merchant_reference: str = ""

    @property
    def signed_amount(self) -> float:
        """The amount with the direction folded in."""
        if self.transaction_type.is_debit:
            return -self.amount
        return self.amount


@dataclass(frozen=True)
class Break:
    """A difference between the scheme's file and the merchant's ledger.

    A break carries both sides where it has both, and the reason the
    two disagree. `value_at_risk` is the amount the merchant is out of
    pocket until the break is settled, which is not the same as the
    difference: a missing sale is money that has gone and not arrived,
    and a fee the ledger never recorded is money that has gone and
    been forgotten.
    """

    reason: BreakReason
    scheme_record: SchemeRecord | None = None
    ledger_entry: LedgerEntry | None = None
    #: The date the difference actually happened. This is the date of
    #: the transaction, not the day the reconciliation was run. A
    #: reconciliation against a scheme file covering the last
    #: fortnight produced breaks that were all zero days old when it
    #: used the run date, so every one of them was classified as
    #: timing and nothing needed a person to look at it.
    detected_on: date = field(default_factory=date.today)
    note: str = ""

    @property
    def amount(self) -> float:
        """The size of the difference, as a positive number.

        For a break where only one side exists, the amount of that
        side. For a break where both sides exist, the difference
        between them, except for a date mismatch where the money is
        the same and only the day differs, and the amount at stake
        is the amount that moved on the wrong day.
        """
        if self.scheme_record is None and self.ledger_entry is None:
            return 0.0
        if self.scheme_record is None:
            return self.ledger_entry.amount
        if self.ledger_entry is None:
            return self.scheme_record.amount
        if self.reason is BreakReason.DATE_MISMATCH:
            return self.scheme_record.amount
        return abs(self.scheme_record.amount - self.ledger_entry.amount)

    @property
    def value_at_risk(self) -> float:
        """What the merchant is out of pocket while the break is open.

        A missing sale is money the merchant earned and has not been
        paid. A missing fee is money the scheme took. A sale the
        ledger has and the scheme has not settled is money the
        merchant is owed and has not received.

        The old rule only counted a debit the scheme did not charge,
        and left a credit the scheme did not pay worth nothing. That
        is the case where the reconciliation is worth most: the
        merchant has the sale on its books and the money has not
        arrived.
        """
        if self.scheme_record is None and self.ledger_entry is None:
            return 0.0
        if self.ledger_entry is None:
            # The scheme has it and the ledger does not. If it is a
            # sale, the merchant is owed the money. A fee is money the
            # scheme took and a chargeback is money it took back, so
            # neither is a receivable.
            record = self.scheme_record
            if record.transaction_type.is_credit:
                return record.amount
            return 0.0
        if self.scheme_record is None:
            # The ledger has it and the scheme does not. A credit is
            # money the merchant is owed and has not been paid; a
            # debit is money charged for something that may not have
            # happened.
            entry = self.ledger_entry
            return entry.amount
        # Both sides have it. For a date mismatch the money is the
        # same but it landed on the wrong day, and the amount at risk
        # is the amount that moved early or late.
        return self.amount

    @property
    def age_days(self) -> int:
        """How long the difference has been outstanding.

        Measured from the date of the transaction, so a break from a
        sale three weeks ago is three weeks old even when the
        reconciliation is run today.
        """
        return self._as_of_days

    @property
    def _as_of_days(self) -> int:
        """The age in days, set by the reconciliation."""
        return getattr(self, "_age", 0)

    @property
    def identifier(self) -> str:
        """A label for the break, taken from whichever side exists."""
        if self.scheme_record is not None:
            return self.scheme_record.record_id
        if self.ledger_entry is not None:
            return self.ledger_entry.entry_id
        return "unidentified"


@dataclass(frozen=True)
class ReconciliationPolicy:
    """The rules the reconciliation is run against.

    These are the finance manager's decisions. The engine reads them;
    it does not choose them.
    """

    #: A break younger than this is timing, not an error.
    timing_tolerance_days: int = 1
    #: How many days apart the two sides may be dated and still be
    #: treated as a posting lag rather than a break.
    posting_lag_days: int = 2
    #: Breaks worth less than this are written off rather than chased.
    write_off_threshold: float = 10.0
    #: A break this old has to be escalated. A break nobody is
    #: chasing is a break that is never chased.
    escalation_days: int = 30
    #: The largest single break the merchant will chase at all.
    maximum_break_to_chase: float = 50_000.0

    def classify(self, difference: Break, today: date) -> Resolution:
        """What should be done about a break.

        A break that is only a posting lag, and is young, is timing:
        the two sides have simply not met yet. A break where the two
        sides are dated days apart is not timing even if it is young,
        because the posting lag window says how far apart they may be
        before the gap itself is the finding.
        """
        age = (today - difference.detected_on).days

        if difference.reason is BreakReason.DATE_MISMATCH:
            # The money is the same and only the day differs. If the
            # gap is inside the posting lag it is timing, and if it is
            # outside then the late posting is the break.
            gap = 0
            if difference.scheme_record is not None and difference.ledger_entry is not None:
                gap = abs(
                    (
                        difference.scheme_record.transaction_date
                        - difference.ledger_entry.posting_date
                    ).days
                )
            if gap <= self.posting_lag_days and age <= self.timing_tolerance_days:
                return Resolution.TIMING
            return self._by_age(difference, age)

        if age <= self.timing_tolerance_days:
            return Resolution.TIMING

        return self._by_age(difference, age)

    def _by_age(self, difference: Break, age: int) -> Resolution:
        """How to treat a break that is not merely timing.

        The order matters. A break that is too small to chase is
        written off whatever its age, because the merchant is not
        going to spend a morning on a three-pound fee. A break that
        has been open longer than the escalation window is escalated
        whatever its size, because a break nobody is chasing is a
        break that is never chased.
        """
        if difference.amount < self.write_off_threshold:
            return Resolution.WRITE_OFF

        if difference.amount > self.maximum_break_to_chase:
            return Resolution.WRITE_OFF

        if age >= self.escalation_days:
            return Resolution.ESCALATE

        return Resolution.INVESTIGATE


@dataclass(frozen=True)
class Match:
    """Two records that say the same thing."""

    scheme_record: SchemeRecord
    ledger_entry: LedgerEntry
    #: How many days apart the two sides are dated.
    date_difference_days: int = 0
    #: Whether the dates are far enough apart to be worth noting.
    date_mismatch: bool = False

    @property
    def amount_difference(self) -> float:
        """How much the two amounts differ."""
        return self.scheme_record.amount - self.ledger_entry.amount


@dataclass(frozen=True)
class ReconciliationResult:
    """The whole reconciliation: the matches, the breaks and the totals."""

    matches: list[Match] = field(default_factory=list)
    breaks: list[Break] = field(default_factory=list)
    resolutions: dict[str, Resolution] = field(default_factory=dict)
    policy: ReconciliationPolicy | None = None
    as_of: date = field(default_factory=date.today)

    @property
    def total_breaks(self) -> int:
        return len(self.breaks)

    @property
    def breaks_needing_action(self) -> list[Break]:
        """The breaks a person actually has to look at."""
        return [
            b
            for b in self.breaks
            if self.resolutions.get(b.identifier, Resolution.PENDING).needs_action
        ]

    @property
    def total_value_at_risk(self) -> float:
        """What the open breaks are worth."""
        return sum(b.value_at_risk for b in self.breaks)

    @property
    def total_break_value(self) -> float:
        """The sum of the sizes of the breaks."""
        return sum(b.amount for b in self.breaks)

    @property
    def total_scheme_records(self) -> int:
        """How many scheme records the reconciliation covered.

        Every scheme record is counted once. A record that was matched
        is counted here because it was matched, and a record that was
        not is counted because it is the reason there is a break. A
        record that was matched *and* also carries a break -- a date
        mismatch -- is still one record, and it is counted once.
        """
        seen: set[str] = set()
        for match in self.matches:
            seen.add(match.scheme_record.record_id)
        for difference in self.breaks:
            if difference.scheme_record is not None:
                seen.add(difference.scheme_record.record_id)
        return len(seen)

    @property
    def total_ledger_entries(self) -> int:
        """How many ledger entries the reconciliation covered.

        The mirror of `total_scheme_records`. A ledger entry is
        counted once whether it was matched, carried a break, or both.
        """
        seen: set[str] = set()
        for match in self.matches:
            seen.add(match.ledger_entry.entry_id)
        for difference in self.breaks:
            if difference.ledger_entry is not None:
                seen.add(difference.ledger_entry.entry_id)
        return len(seen)

    @property
    def match_rate(self) -> float:
        """The share of scheme records that matched.

        This is the number that says whether the merchant's ledger is
        in good shape. A merchant matching 98% has a process; one
        matching 82% has a problem.

        The denominator is the number of scheme records, each counted
        once. It used to be the number of matches plus the number of
        breaks carrying a scheme record, which counted a date
        mismatch twice: its scheme record is already in the matches,
        and the break carries it as well. On the demo's file that put
        20 in the denominator for 19 records and reported 45.0% where
        the real figure is 47.4% -- and the headline printed the 19
        right above it, so a reader dividing the two numbers by hand
        got a different answer from the one on the page.
        """
        total = self.total_scheme_records
        if total == 0:
            return 1.0
        return len(self.matches) / total

    def resolution_for(self, difference: Break) -> Resolution:
        """What should be done about a break."""
        return self.resolutions.get(difference.identifier, Resolution.PENDING)


