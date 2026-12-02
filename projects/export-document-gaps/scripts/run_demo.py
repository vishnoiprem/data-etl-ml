"""The demo.

A book of exports, each with a file behind it, and some of those
files wrong in the ways the authority refuses claims for.

Run it: `python3 scripts/run_demo.py`
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from edg import (  # noqa: E402
    Document,
    DocumentKind,
    DocumentStatus,
    Import,
    Policy,
    Shipment,
    assess,
    render_report,
)

TODAY = date(2025, 12, 1)


def _held(kind: DocumentKind, reference: str | None = None, note: str | None = None):
    """A document the business has."""
    return Document(kind=kind, status=DocumentStatus.HELD, reference=reference, note=note)


def _requested(kind: DocumentKind, reference: str | None = None):
    """A document the business has asked for and is waiting on."""
    return Document(kind=kind, status=DocumentStatus.REQUESTED, reference=reference)


def build_shipments() -> tuple[Shipment, ...]:
    """The book of exports."""
    textiles = Import(
        description="cotton fabric, greige",
        entry_number="IMP-4471",
        quantity=20_000.0,
        imported_on=date(2025, 3, 10),
    )
    bearings = Import(
        description="tapered roller bearings",
        entry_number="IMP-4488",
        quantity=4_000.0,
        imported_on=date(2025, 4, 2),
    )
    cans = Import(
        description="aluminium cans",
        entry_number="IMP-4502",
        quantity=80_000.0,
        imported_on=date(2025, 5, 20),
    )
    press = Import(
        description="industrial press, 200 tonne",
        entry_number="IMP-4510",
        quantity=2.0,
        imported_on=date(2025, 6, 1),
    )
    steel = Import(
        description="stamped steel brackets",
        entry_number="IMP-4517",
        quantity=5_000.0,
        imported_on=date(2025, 6, 14),
    )
    old_bearings = Import(
        description="tapered roller bearings",
        entry_number="IMP-4390",
        quantity=4_000.0,
        imported_on=date(2024, 9, 2),
    )

    return (
        # EDG-1: the file is complete. Nothing wrong here.
        Shipment(
            shipment_id="EDG-1",
            description="cotton fabric, greige",
            destination="United States",
            quantity=12_000.0,
            exported_on=date(2025, 8, 15),
            source_import=textiles,
            export_entry_number="EXP-9001",
            linked_import_number="IMP-4471",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9001"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7731"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55120", "United States"),
            ),
        ),
        # EDG-2: the exit confirmation has been asked for and has not
        # arrived. The file is incomplete, but it can be fixed.
        Shipment(
            shipment_id="EDG-2",
            description="tapered roller bearings",
            destination="Poland",
            quantity=3_000.0,
            exported_on=date(2025, 9, 2),
            source_import=bearings,
            export_entry_number="EXP-9014",
            linked_import_number="IMP-4488",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9014"),
                _requested(DocumentKind.EXIT_CONFIRMATION),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55218", "Poland"),
            ),
        ),
        # EDG-3: the export entry does not reference the import at all.
        # This is the most common reason a claim is refused.
        Shipment(
            shipment_id="EDG-3",
            description="aluminium cans",
            destination="Philippines",
            quantity=60_000.0,
            exported_on=date(2025, 7, 8),
            source_import=cans,
            export_entry_number="EXP-9022",
            linked_import_number=None,
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9022"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7740"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55301", "Philippines"),
            ),
        ),
        # EDG-4: the export entry names a different import, describes the
        # goods differently, and no exit confirmation has been asked
        # for. Three gaps on one file.
        Shipment(
            shipment_id="EDG-4",
            description="stamped steel brackets, painted",
            destination="Vietnam",
            quantity=1_500.0,
            exported_on=date(2025, 9, 20),
            source_import=steel,
            export_entry_number="EXP-9031",
            linked_import_number="IMP-4000",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9031"),
                Document(kind=DocumentKind.EXIT_CONFIRMATION, status=DocumentStatus.MISSING),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55400", "Vietnam"),
            ),
        ),
        # EDG-5: more was exported than was imported.
        Shipment(
            shipment_id="EDG-5",
            description="cotton fabric, greige",
            destination="Canada",
            quantity=25_000.0,
            exported_on=date(2025, 8, 30),
            source_import=textiles,
            export_entry_number="EXP-9044",
            linked_import_number="IMP-4471",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9044"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7762"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55488", "Canada"),
            ),
        ),
        # EDG-6: the export is dated before the import. It cannot have
        # happened.
        Shipment(
            shipment_id="EDG-6",
            description="aluminium cans",
            destination="Singapore",
            quantity=40_000.0,
            exported_on=date(2025, 5, 1),
            source_import=cans,
            export_entry_number="EXP-9050",
            linked_import_number="IMP-4502",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9050"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7770"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55501", "Singapore"),
            ),
        ),
        # EDG-7: the window has closed and no claim was made. The file
        # is perfect, and it does not matter: there is no claim left
        # to make.
        Shipment(
            shipment_id="EDG-7",
            description="tapered roller bearings",
            destination="Poland",
            quantity=500.0,
            exported_on=date(2024, 11, 30),
            source_import=old_bearings,
            export_entry_number="EXP-9063",
            linked_import_number="IMP-4390",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9063"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7784"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55600", "Poland"),
            ),
        ),
        # EDG-8: no export entry at all.
        Shipment(
            shipment_id="EDG-8",
            description="remelted aluminium billet",
            destination="Vietnam",
            quantity=18_000.0,
            exported_on=date(2025, 10, 5),
            source_import=cans,
            export_entry_number=None,
            linked_import_number=None,
            documents=(),
        ),
        # EDG-9: the scheme needs a certificate of origin and it is not
        # held. Nothing else is wrong.
        Shipment(
            shipment_id="EDG-9",
            description="cotton fabric, greige",
            destination="United Kingdom",
            quantity=5_000.0,
            exported_on=date(2025, 10, 18),
            source_import=textiles,
            export_entry_number="EXP-9077",
            linked_import_number="IMP-4471",
            needs_certificate_of_origin=True,
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9077"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7791"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55690", "United Kingdom"),
            ),
        ),
        # EDG-10: the transport document says the goods went somewhere
        # else.
        Shipment(
            shipment_id="EDG-10",
            description="stamped steel brackets",
            destination="Vietnam",
            quantity=900.0,
            exported_on=date(2025, 10, 28),
            source_import=steel,
            export_entry_number="EXP-9085",
            linked_import_number="IMP-4517",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9085"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7800"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55710", "Thailand"),
            ),
        ),
        # EDG-11: the descriptions do not match. Same goods, written
        # two ways -- or different goods. The authority cannot tell.
        Shipment(
            shipment_id="EDG-11",
            description="cotton greige fabric",
            destination="United States",
            quantity=3_000.0,
            exported_on=date(2025, 11, 4),
            source_import=textiles,
            export_entry_number="EXP-9092",
            linked_import_number="IMP-4471",
            documents=(
                _held(DocumentKind.EXPORT_ENTRY, "EXP-9092"),
                _held(DocumentKind.EXIT_CONFIRMATION, "EX-7812"),
                _held(DocumentKind.TRANSPORT_DOCUMENT, "BL-55780", "United States"),
            ),
        ),
    )


def build_duty() -> dict[str, float]:
    """The duty behind each shipment.

    This is a fact about the business's books, not something derivable
    from a file of documents, so it is told to the tool.
    """
    return {
        "EDG-1": 18_000.0,
        "EDG-2": 6_300.0,
        "EDG-3": 8_000.0,
        "EDG-4": 21_000.0,
        "EDG-5": 5_000.0,
        "EDG-6": 4_000.0,
        "EDG-7": 1_500.0,
        "EDG-8": 3_200.0,
        "EDG-9": 2_500.0,
        "EDG-10": 1_200.0,
        "EDG-11": 900.0,
    }


def main() -> int:
    """Print the page."""
    policy = Policy(
        claim_window_days=365,
        minimum_file_value=1_000.0,
        recovery_cost=250.0,
        recovery_rate=0.80,
        critical_file_value=20_000.0,
        high_file_value=10_000.0,
        medium_file_value=2_000.0,
        as_at=TODAY,
    )
    assessments = assess(build_shipments(), policy, build_duty())
    print(render_report(assessments, policy))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
