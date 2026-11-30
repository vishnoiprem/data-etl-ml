"""The demo: a merchant whose settlement file does not agree with its ledger.

Run it with `make demo`.

The scenario is an online retailer with a card scheme that settles
daily. Most of the two files agree. Some of the differences are
timing, some are a broken data feed, and one is a chargeback the
merchant has already forgotten about.

Four reports:

1. the summary, with the match rate
2. the breaks, ordered by what needs doing
3. the breaks by reason, which says where the problem is
4. the ageing, which says which ones are going stale
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from settlement_recon import (  # noqa: E402
    BreakReason,
    LedgerEntry,
    ReconciliationPolicy,
    Resolution,
    SchemeRecord,
    TransactionType,
    ageing,
    classify_breaks,
    reconcile,
    render_ageing,
    render_breaks,
    render_reasons,
    render_summary,
)

AS_OF = date(2026, 11, 30)

POLICY = ReconciliationPolicy(
    timing_tolerance_days=1,
    posting_lag_days=2,
    write_off_threshold=25.00,
    escalation_days=30,
    recovery_rate_on_chargebacks=0.0,
    maximum_break_to_chase=50_000.0,
)


def scheme_file() -> list[SchemeRecord]:
    """What the scheme says happened."""
    return [
        # Clean matches: same reference, same amount, same day.
        SchemeRecord(
            record_id="SCH-1001",
            transaction_type=TransactionType.SALE,
            amount=142.50,
            transaction_date=date(2026, 11, 24),
            reference="AUTH 88123",
            merchant_reference="ORD-99201",
        ),
        SchemeRecord(
            record_id="SCH-1002",
            transaction_type=TransactionType.SALE,
            amount=89.99,
            transaction_date=date(2026, 11, 24),
            reference="AUTH 88140",
            merchant_reference="ORD-99202",
        ),
        SchemeRecord(
            record_id="SCH-1003",
            transaction_type=TransactionType.SALE,
            amount=1_250.00,
            transaction_date=date(2026, 11, 25),
            reference="AUTH 88201",
            merchant_reference="ORD-99203",
        ),
        SchemeRecord(
            record_id="SCH-1004",
            transaction_type=TransactionType.SALE,
            amount=64.20,
            transaction_date=date(2026, 11, 25),
            reference="AUTH 88215",
            merchant_reference="ORD-99204",
        ),
        SchemeRecord(
            record_id="SCH-1005",
            transaction_type=TransactionType.SALE,
            amount=410.00,
            transaction_date=date(2026, 11, 26),
            reference="AUTH 88301",
            merchant_reference="ORD-99205",
        ),
        SchemeRecord(
            record_id="SCH-1006",
            transaction_type=TransactionType.FEE,
            amount=12.40,
            transaction_date=date(2026, 11, 26),
            reference="SCHEME FEE",
            merchant_reference="FEE-2026-11-A",
        ),
        SchemeRecord(
            record_id="SCH-1007",
            transaction_type=TransactionType.REFUND,
            amount=89.99,
            transaction_date=date(2026, 11, 27),
            reference="RFD 4471",
            merchant_reference="ORD-99202",
        ),
        # The scheme has this and the ledger has no idea it exists.
        SchemeRecord(
            record_id="SCH-1008",
            transaction_type=TransactionType.SALE,
            amount=2_340.00,
            transaction_date=date(2026, 11, 27),
            reference="AUTH 88402",
            merchant_reference="ORD-99208",
        ),
        # A chargeback the merchant has already written off.
        SchemeRecord(
            record_id="SCH-1009",
            transaction_type=TransactionType.CHARGEBACK,
            amount=89.99,
            transaction_date=date(2026, 11, 20),
            reference="CBK 1180",
            merchant_reference="ORD-99202",
        ),
        # A fee the ledger never recorded.
        SchemeRecord(
            record_id="SCH-1010",
            transaction_type=TransactionType.FEE,
            amount=3.75,
            transaction_date=date(2026, 11, 28),
            reference="SCHEME FEE",
            merchant_reference="FEE-2026-11-B",
        ),
        # Same amount as ORD-99204 but a different order. The
        # reference is missing, so only the amount and the date can
        # be used to find it.
        SchemeRecord(
            record_id="SCH-1011",
            transaction_type=TransactionType.SALE,
            amount=64.20,
            transaction_date=date(2026, 11, 28),
            reference="AUTH 88510",
            merchant_reference="",
        ),
        # A sale the scheme settled eleven days before the ledger
        # posted it.
        SchemeRecord(
            record_id="SCH-1012",
            transaction_type=TransactionType.SALE,
            amount=327.40,
            transaction_date=date(2026, 11, 19),
            reference="AUTH 87701",
            merchant_reference="ORD-99211",
        ),
        # Older breaks, so the ageing report has something to say. A
        # scheme file that only covers a fortnight never shows a break
        # going stale, and the stale ones are the ones worth chasing.
        SchemeRecord(
            record_id="SCH-1013",
            transaction_type=TransactionType.SALE,
            amount=418.75,
            transaction_date=date(2026, 9, 14),
            reference="AUTH 86120",
            merchant_reference="ORD-99140",
        ),
        SchemeRecord(
            record_id="SCH-1014",
            transaction_type=TransactionType.FEE,
            amount=18.00,
            transaction_date=date(2026, 7, 8),
            reference="SCHEME FEE",
            merchant_reference="FEE-2026-07-A",
        ),
        SchemeRecord(
            record_id="SCH-1015",
            transaction_type=TransactionType.REFUND,
            amount=61.40,
            transaction_date=date(2026, 8, 22),
            reference="RFD 4390",
            merchant_reference="ORD-99161",
        ),
        # The scheme has 64.20 for this sale and the ledger has
        # 58.00. It is the same order with a mistyped amount. There is
        # no reference on either side, so only the amount and the date
        # can be used to find it, and the two are ten per cent apart.
        SchemeRecord(
            record_id="SCH-1016",
            transaction_type=TransactionType.SALE,
            amount=64.20,
            transaction_date=date(2026, 10, 6),
            reference="AUTH 87022",
            merchant_reference="",
        ),
        # A sale from mid-October that the ledger never recorded. It
        # fills the gap between the youngest breaks and the old ones.
        SchemeRecord(
            record_id="SCH-1017",
            transaction_type=TransactionType.SALE,
            amount=295.60,
            transaction_date=date(2026, 10, 17),
            reference="AUTH 87140",
            merchant_reference="ORD-99184",
        ),
        # A fee from late September that the ledger never recorded.
        SchemeRecord(
            record_id="SCH-1018",
            transaction_type=TransactionType.FEE,
            amount=22.10,
            transaction_date=date(2026, 9, 24),
            reference="SCHEME FEE",
            merchant_reference="FEE-2026-09-A",
        ),
        # A sale from the start of November, so the ageing report has
        # a break in the 8 to 30 day bucket as well as the others.
        SchemeRecord(
            record_id="SCH-1019",
            transaction_type=TransactionType.SALE,
            amount=512.30,
            transaction_date=date(2026, 11, 6),
            reference="AUTH 88470",
            merchant_reference="ORD-99203",
        ),
    ]


def ledger() -> list[LedgerEntry]:
    """What the merchant's own ledger says happened."""
    return [
        LedgerEntry(
            entry_id="LDG-2001",
            transaction_type=TransactionType.SALE,
            amount=142.50,
            posting_date=date(2026, 11, 24),
            reference="ORD-99201",
            merchant_reference="ORD-99201",
        ),
        LedgerEntry(
            entry_id="LDG-2002",
            transaction_type=TransactionType.SALE,
            amount=89.99,
            posting_date=date(2026, 11, 24),
            reference="ORD-99202",
            merchant_reference="ORD-99202",
        ),
        LedgerEntry(
            entry_id="LDG-2003",
            transaction_type=TransactionType.SALE,
            amount=1_250.00,
            posting_date=date(2026, 11, 25),
            reference="ORD-99203",
            merchant_reference="ORD-99203",
        ),
        # The ledger has 45.00, the scheme has 64.20. The reference
        # is missing on the scheme side.
        LedgerEntry(
            entry_id="LDG-2004",
            transaction_type=TransactionType.SALE,
            amount=45.00,
            posting_date=date(2026, 11, 25),
            reference="ORD-99204",
            merchant_reference="ORD-99204",
        ),
        LedgerEntry(
            entry_id="LDG-2005",
            transaction_type=TransactionType.SALE,
            amount=410.00,
            posting_date=date(2026, 11, 26),
            reference="ORD-99205",
            merchant_reference="ORD-99205",
        ),
        LedgerEntry(
            entry_id="LDG-2006",
            transaction_type=TransactionType.FEE,
            amount=12.40,
            posting_date=date(2026, 11, 26),
            reference="SCHEME FEE",
            merchant_reference="FEE-2026-11-A",
        ),
        LedgerEntry(
            entry_id="LDG-2007",
            transaction_type=TransactionType.REFUND,
            amount=89.99,
            posting_date=date(2026, 11, 27),
            reference="ORD-99202",
            merchant_reference="ORD-99202",
        ),
        # A sale the ledger recorded that the scheme has not settled.
        LedgerEntry(
            entry_id="LDG-2008",
            transaction_type=TransactionType.SALE,
            amount=156.75,
            posting_date=date(2026, 11, 27),
            reference="ORD-99206",
            merchant_reference="ORD-99206",
        ),
        # The chargeback, on the ledger, with a different reference.
        LedgerEntry(
            entry_id="LDG-2009",
            transaction_type=TransactionType.CHARGEBACK,
            amount=89.99,
            posting_date=date(2026, 11, 21),
            reference="CBK 1180",
            merchant_reference="ORD-99202",
        ),
        # The ledger has a fee the scheme never charged.
        LedgerEntry(
            entry_id="LDG-2010",
            transaction_type=TransactionType.FEE,
            amount=8.50,
            posting_date=date(2026, 11, 28),
            reference="SERVICE FEE",
            merchant_reference="FEE-2026-11-C",
        ),
        # The sale that posted eleven days after the scheme settled it.
        LedgerEntry(
            entry_id="LDG-2012",
            transaction_type=TransactionType.SALE,
            amount=327.40,
            posting_date=date(2026, 11, 30),
            reference="ORD-99211",
            merchant_reference="ORD-99211",
        ),
        # The ledger's version of the mistyped sale. 58.00 against
        # the scheme's 64.20, same day, no reference on either side.
        LedgerEntry(
            entry_id="LDG-2013",
            transaction_type=TransactionType.SALE,
            amount=58.00,
            posting_date=date(2026, 10, 6),
            reference="ORD-99171",
            merchant_reference="",
        ),
        # A fee from late September that the scheme never charged.
        LedgerEntry(
            entry_id="LDG-2014",
            transaction_type=TransactionType.FEE,
            amount=9.25,
            posting_date=date(2026, 9, 26),
            reference="SERVICE FEE",
            merchant_reference="FEE-2026-09-C",
        ),
    ]


def main() -> None:
    scheme = scheme_file()
    entries = ledger()

    result = reconcile(scheme, entries, POLICY, as_of=AS_OF)

    print(render_summary(result, scheme, entries))
    print()
    print(render_breaks(result, POLICY))
    print()
    print(render_reasons(result))
    print()
    print(render_ageing(result, POLICY))


if __name__ == "__main__":
    main()
