"""The reconciliation: matching the two files and classifying what is left.

Three things happen here:

- the scheme's records are matched to the merchant's ledger entries
- whatever is left over becomes a break, with a reason
- every break is given a resolution, so the finance team knows which
  ones to chase

The matching is on the merchant's own reference where there is one,
because that is the only join key both sides agree on. Without it, the
matching falls back to the amount and the date, which is where the
interesting errors come from.
"""

from __future__ import annotations

from datetime import date

from .model import (
    Break,
    BreakReason,
    LedgerEntry,
    Match,
    ReconciliationPolicy,
    ReconciliationResult,
    Resolution,
    SchemeRecord,
)

#: How close two records have to be in amount to be considered the
#: same transaction when they carry no shared reference.
#:
#: A scheme record and a ledger entry for the same sale can differ by
#: a rounding error or by a currency conversion at a slightly
#: different rate. Matching on the exact amount alone would call
#: those breaks, and a reconciliation that reports hundreds of
#: rounding differences as breaks is a reconciliation nobody reads.
AMOUNT_TOLERANCE_RATE = 0.001
AMOUNT_TOLERANCE_FLOOR = 0.05

#: How many days apart two records have to be before the dates are
#: treated as a difference rather than as posting lag.
DATE_MISMATCH_DAYS = 5


def _amount_tolerance(expected: float) -> float:
    """How far two amounts may differ and still be the same thing."""
    return max(abs(expected) * AMOUNT_TOLERANCE_RATE, AMOUNT_TOLERANCE_FLOOR)


def reconcile(
    scheme_records: list[SchemeRecord],
    ledger_entries: list[LedgerEntry],
    policy: ReconciliationPolicy | None = None,
    as_of: date | None = None,
) -> ReconciliationResult:
    """Match the two files and say what is left over.

    The order of operations matters. Records are matched first, in the
    order the scheme sent them, and each match consumes one record
    from each side. What is left over is then classified: a record on
    one side with nothing on the other is a missing record, and a pair
    that was matched but disagrees is a mismatch.
    """
    policy = policy or ReconciliationPolicy()
    today = as_of or date.today()

    matches: list[Match] = []
    breaks: list[Break] = []

    unmatched_scheme = list(scheme_records)
    unmatched_ledger = list(ledger_entries)

    # Pass one: match on the merchant's own reference. Both sides
    # carry it, it is unique per transaction, and it is the only
    # join key that cannot go wrong.
    for scheme in list(unmatched_scheme):
        candidates = [
            entry
            for entry in unmatched_ledger
            if scheme.merchant_reference
            and entry.merchant_reference == scheme.merchant_reference
        ]
        if not candidates:
            continue
        entry = candidates[0]
        unmatched_scheme.remove(scheme)
        unmatched_ledger.remove(entry)
        matches.append(_build_match(scheme, entry, policy))

    # Pass two: match what is left on the amount and the date. These
    # are the transactions where one side lost the reference, and
    # they are exactly the ones worth reporting as a broken link.
    for scheme in list(unmatched_scheme):
        candidates = []
        for entry in unmatched_ledger:
            if scheme.transaction_type is not entry.transaction_type:
                continue
            if abs(scheme.amount - entry.amount) > _amount_tolerance(scheme.amount):
                continue
            gap = abs((scheme.transaction_date - entry.posting_date).days)
            if gap > DATE_MISMATCH_DAYS:
                continue
            candidates.append((gap, entry))
        if not candidates:
            continue
        gap, entry = min(candidates, key=lambda pair: pair[0])
        unmatched_scheme.remove(scheme)
        unmatched_ledger.remove(entry)
        matches.append(_build_match(scheme, entry, policy))

    # What is left over on either side is a break, except where the
    # two sides are plainly the same transaction with the wrong
    # amount on one of them. A scheme record of 64.20 and a ledger
    # entry of 58.00 for the same order are not two missing records,
    # they are one amount mismatch, and reporting them as two tells
    # the reader nothing about what to do.
    #
    # The pairing looks at the whole of each list rather than only
    # the front of it. An earlier version took the first scheme
    # record and the first ledger entry and gave up on the pair if
    # they did not match, which meant a real mismatch further down
    # the list was reported as two missing records.
    while unmatched_scheme and unmatched_ledger:
        pair = _best_mismatch_pair(unmatched_scheme, unmatched_ledger)
        if pair is None:
            break
        scheme, entry = pair
        unmatched_scheme.remove(scheme)
        unmatched_ledger.remove(entry)
        breaks.append(
            Break(
                reason=BreakReason.AMOUNT_MISMATCH,
                scheme_record=scheme,
                ledger_entry=entry,
                detected_on=max(scheme.transaction_date, entry.posting_date),
                note=(
                    f"The scheme says {_amount(scheme.amount)} and the ledger "
                    f"says {_amount(entry.amount)} for the same transaction."
                ),
            )
        )

    for scheme in unmatched_scheme:
        breaks.append(
            Break(
                reason=BreakReason.MISSING_FROM_LEDGER,
                scheme_record=scheme,
                detected_on=scheme.transaction_date,
                note="The scheme settled this and the ledger has no record of it.",
            )
        )

    for entry in unmatched_ledger:
        breaks.append(
            Break(
                reason=BreakReason.MISSING_FROM_SCHEME,
                ledger_entry=entry,
                detected_on=entry.posting_date,
                note="The ledger has this and the scheme has settled nothing.",
            )
        )

    # A match whose dates are far apart is a break too, even though
    # the two sides were found. The merchant has the money on the
    # wrong day, which is a reconciliation difference.
    for match in matches:
        if match.date_mismatch:
            breaks.append(
                Break(
                    reason=BreakReason.DATE_MISMATCH,
                    scheme_record=match.scheme_record,
                    ledger_entry=match.ledger_entry,
                    detected_on=max(
                        match.scheme_record.transaction_date,
                        match.ledger_entry.posting_date,
                    ),
                    note=(
                        "Both sides have it, but the dates differ by "
                        f"{match.date_difference_days} days."
                    ),
                )
            )

    resolutions = {b.identifier: policy.classify(b, today) for b in breaks}

    return ReconciliationResult(
        matches=matches,
        breaks=breaks,
        resolutions=resolutions,
        policy=policy,
        as_of=today,
    )


def _amount(value: float) -> str:
    """Money with a thousands separator and two decimals."""
    return f"{value:,.2f}"


#: How far apart two records have to be dated to still be considered
#: the same transaction when the amounts do not agree.
#:
#: The scheme settles on the day of the transaction and the merchant
#: posts it later. A sale on the 25th posted on the 30th is the same
#: sale. A sale on the 25th posted three months later is a different
#: transaction that happens to have the same amount.
AMOUNT_MISMATCH_WINDOW_DAYS = 3


def _best_mismatch_pair(
    scheme_records: list[SchemeRecord], ledger_entries: list[LedgerEntry]
) -> tuple[SchemeRecord, LedgerEntry] | None:
    """The two leftover records that are most likely the same transaction.

    Every scheme record is tried against every ledger entry, and the
    pair with the closest dates wins. A mistyped amount still leaves
    the transaction on the same day, so the date is the tighter
    signal of the two, and it is what separates a genuine mismatch
    from two transactions that merely happen to cost the same.

    Returns None when no pair is close enough to be the same
    transaction.
    """
    best: tuple[int, float, SchemeRecord, LedgerEntry] | None = None

    for scheme in scheme_records:
        for entry in ledger_entries:
            if not _looks_like_the_same_transaction(scheme, entry):
                continue
            gap = abs((scheme.transaction_date - entry.posting_date).days)
            bigger = max(scheme.amount, entry.amount)
            smaller = min(scheme.amount, entry.amount)
            distance = (bigger - smaller) / bigger if bigger > 0 else 1.0
            candidate = (gap, distance, scheme, entry)
            if best is None or (gap, distance) < (best[0], best[1]):
                best = candidate

    if best is None:
        return None
    return best[2], best[3]


def _looks_like_the_same_transaction(
    scheme: SchemeRecord, entry: LedgerEntry
) -> bool:
    """Whether two records that did not match are the same transaction.

    They have to be the same kind of transaction, within a few days of
    each other, and close enough in amount that one looks like a
    mistyped version of the other. Anything looser pairs transactions
    that are genuinely different, and a reconciliation that invents
    pairs is worse than one that leaves them apart.
    """
    if scheme.transaction_type is not entry.transaction_type:
        return False

    gap = abs((scheme.transaction_date - entry.posting_date).days)
    if gap > AMOUNT_MISMATCH_WINDOW_DAYS:
        return False

    # The amounts have to be within a fifth of each other. A 64.20
    # against a 45.00 is a mistyped amount; a 64.20 against a 12.40
    # is two different transactions.
    bigger = max(scheme.amount, entry.amount)
    smaller = min(scheme.amount, entry.amount)
    if bigger <= 0:
        return False
    return (bigger - smaller) / bigger <= 0.2


def _build_match(
    scheme: SchemeRecord, entry: LedgerEntry, policy: ReconciliationPolicy
) -> Match:
    """A match between two records, with the differences noted."""
    gap = (scheme.transaction_date - entry.posting_date).days
    return Match(
        scheme_record=scheme,
        ledger_entry=entry,
        date_difference_days=abs(gap),
        date_mismatch=abs(gap) > DATE_MISMATCH_DAYS,
    )


def classify_breaks(
    result: ReconciliationResult, policy: ReconciliationPolicy, as_of: date | None = None
) -> ReconciliationResult:
    """Re-classify the breaks against a policy.

    A break that was pending a week ago and is still open has not
    resolved itself. It has gone from "too soon to tell" to
    "somebody has to look at this", and the report should say so.
    """
    today = as_of or result.as_of
    resolutions = {b.identifier: policy.classify(b, today) for b in result.breaks}
    return ReconciliationResult(
        matches=result.matches,
        breaks=result.breaks,
        resolutions=resolutions,
        policy=policy,
        as_of=today,
    )


def ageing(result: ReconciliationResult, as_of: date | None = None) -> dict[int, list[Break]]:
    """The breaks grouped by how long they have been open.

    The buckets are the ones a finance team works to: this week, this
    month, this quarter, and older than that. A break that is a year
    old is not a reconciliation problem any more, it is a write-off
    that nobody has made.
    """
    today = as_of or result.as_of
    buckets: dict[int, list[Break]] = {0: [], 1: [], 2: [], 3: []}

    for difference in result.breaks:
        age = (today - difference.detected_on).days
        if age <= 7:
            buckets[0].append(difference)
        elif age <= 30:
            buckets[1].append(difference)
        elif age <= 90:
            buckets[2].append(difference)
        else:
            buckets[3].append(difference)

    return buckets


def ageing_labels() -> dict[int, str]:
    """The names of the ageing buckets."""
    return {
        0: "up to 7 days",
        1: "8 to 30 days",
        2: "31 to 90 days",
        3: "over 90 days",
    }


def recoverability(difference: Break, policy: ReconciliationPolicy) -> float:
    """How much of a break the merchant can realistically get back.

    A missing sale is money the scheme owes and will pay. A missing
    fee is money the scheme took that may or may not be refundable.
    A chargeback is money the merchant has probably lost.
    """
    if difference.reason is BreakReason.MISSING_FROM_LEDGER:
        record = difference.scheme_record
        if record is not None and record.transaction_type.is_credit:
            return difference.amount
        return 0.0

    if difference.reason is BreakReason.MISSING_FROM_SCHEME:
        entry = difference.ledger_entry
        if entry is not None and entry.transaction_type.is_credit:
            # A sale the merchant has recorded and the scheme has not
            # settled. It will arrive.
            return difference.amount
        return 0.0

    return 0.0


def scheme_totals(records: list[SchemeRecord]) -> dict[str, float]:
    """The scheme's file totalled by transaction type."""
    totals: dict[str, float] = {}
    for record in records:
        key = record.transaction_type.value
        totals[key] = totals.get(key, 0.0) + record.signed_amount
    return totals


def ledger_totals(entries: list[LedgerEntry]) -> dict[str, float]:
    """The merchant's ledger totalled by transaction type."""
    totals: dict[str, float] = {}
    for entry in entries:
        key = entry.transaction_type.value
        totals[key] = totals.get(key, 0.0) + entry.signed_amount
    return totals
