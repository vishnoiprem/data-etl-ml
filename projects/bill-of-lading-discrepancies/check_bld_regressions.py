#!/usr/bin/env python3
"""Prove the tests guard the rules they name.

A test that passes is not evidence of anything. The only evidence that
a test guards a rule is that it fails when the rule is broken. So this
script breaks each rule on purpose, one at a time, and checks that
some test notices.

The rules it breaks are the defects that were found by reading the
output of the tool, not the output of the tests. Each one was a way
the tool told a reader something false or hid something true.

If a revert comes back UNGUARDED, the fault is in the test, not in the
revert: the test does not reach the branch, or it asserts on the wrong
thing, or it does not isolate the rule it names. The cure is to fix
the fixture, the test, or the revert -- never to weaken the assertion.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "bld"
ENGINE = SRC / "engine.py"
MODEL = SRC / "model.py"
REPORT = SRC / "report.py"


@dataclass(frozen=True)
class Revert:
    """One broken rule, and the test that should notice."""

    name: str
    file: Path
    old: str
    new: str
    test: str
    also: tuple[tuple[str, str], ...] = ()
    also_in: tuple[tuple[Path, str, str], ...] = ()


REVERTS = (
    Revert(
        name="a number with a unit after it is not read",
        file=ENGINE,
        old="""        elif char in ",." and seen_digit and digits:
            digits += char
        else:
            if seen_digit:
                break""",
        new="""        elif char in ",." and seen_digit and digits:
            digits += char
        elif char.isalpha() and seen_digit:
            digits += char
        else:
            if seen_digit:
                continue""",
        test="tests/test_bld_engine.py::TestTheNumberParser::"
        "test_a_number_with_a_unit_after_it_is_read",
    ),
    Revert(
        name="a number in words is not read",
        file=ENGINE,
        old="""        if lowered not in NUMBER_WORDS:
            # The first word that is not a number ends the number. The
            # rest is the unit or the description.
            break""",
        new="""        if lowered not in NUMBER_WORDS:
            # The first word that is not a number ends the number. The
            # rest is the unit or the description.
            return None""",
        test="tests/test_bld_engine.py::TestTheNumberParser::"
        "test_a_number_in_words_is_read",
    ),
    Revert(
        name="a number in words with and is read wrong",
        file=ENGINE,
        old="""        if lowered == "and":
            # "three hundred and twenty". The "and" carries no
            # value; it just sits between the two halves.
            if found:
                continue
            break""",
        new="""        if lowered == "and":
            break""",
        test="tests/test_bld_engine.py::TestTheNumberParser::"
        "test_a_number_in_words_with_and_is_read",
    ),
    Revert(
        name="a european thousands separator is read as a decimal",
        file=ENGINE,
        old="""            if len(tail) == 3 and tail.isdigit() and head.isdigit():""",
        new="""            if False:""",
        test="tests/test_bld_engine.py::TestTheNumberParser::"
        "test_a_european_thousands_separator_is_read",
    ),
    Revert(
        name="the quantity tolerance is not applied",
        file=ENGINE,
        old="""        elif _within_tolerance(
            bill_number, other_number, rules.quantity_tolerance_pct
        ):
            is_discrepancy = False
            note = "inside the quantity tolerance\"""",
        new="""        elif False:
            is_discrepancy = False
            note = "inside the quantity tolerance\"""",
        test="tests/test_bld_engine.py::TestTheQuantityTolerance::"
        "test_a_quantity_inside_the_tolerance_is_not_a_discrepancy",
    ),
    Revert(
        name="the weight tolerance is not applied",
        file=ENGINE,
        old="""        elif _within_tolerance(
            bill_number, other_number, rules.weight_tolerance_pct
        ):
            is_discrepancy = False
            note = "inside the weight tolerance\"""",
        new="""        elif False:
            is_discrepancy = False
            note = "inside the weight tolerance\"""",
        test="tests/test_bld_engine.py::TestTheWeightTolerance::"
        "test_a_weight_inside_the_tolerance_is_not_a_discrepancy",
    ),
    Revert(
        name="the quantity tolerance is applied when it is not available",
        file=ENGINE,
        old="""        elif not tolerance_available:
            note = (
                "the invoice quantity and the packing list quantity do "
                "not agree, so the quantity tolerance is not available"
            )""",
        new="""        elif False:
            note = (
                "the invoice quantity and the packing list quantity do "
                "not agree, so the quantity tolerance is not available"
            )""",
        test="tests/test_bld_engine.py::TestTheQuantityTolerance::"
        "test_the_tolerance_is_not_available_when_the_invoice_and_packing_differ",
    ),
    Revert(
        name="the weight tolerance is applied when it is not available",
        file=ENGINE,
        old="""        elif not tolerance_available:
            note = (
                "the invoice weight and the packing list weight do not "
                "agree, so the weight tolerance is not available"
            )""",
        new="""        elif False:
            note = (
                "the invoice weight and the packing list weight do not "
                "agree, so the weight tolerance is not available"
            )""",
        test="tests/test_bld_engine.py::TestTheWeightTolerance::"
        "test_the_weight_tolerance_is_not_available_when_the_invoice_and_packing_differ",
    ),
    Revert(
        name="a tolerance of none is applied as a tolerance",
        file=ENGINE,
        old="""        if rules.quantity_tolerance_pct is None:
            note = "no quantity tolerance is available\"""",
        new="""        if rules.quantity_tolerance_pct is None:
            is_discrepancy = False
            note = "no quantity tolerance is available\"""",
        test="tests/test_bld_engine.py::TestTheQuantityTolerance::"
        "test_a_tolerance_of_none_means_no_tolerance",
    ),
    Revert(
        name="the number of packages is tolerated",
        file=ENGINE,
        old="""        if _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the number of packages agrees"
        else:
            note = "the number of packages is never tolerated\"""",
        new="""        if _within_tolerance(
            _first_number(bill), _first_number(other), 5.0
        ):
            is_discrepancy = False
            note = "inside the packages tolerance"
        else:
            note = "outside the packages tolerance\"""",
        test="tests/test_bld_engine.py::TestThePackages::"
        "test_a_different_number_of_packages_is_a_discrepancy",
    ),
    Revert(
        name="a bill dated earlier is called a discrepancy",
        file=ENGINE,
        old="""            is_discrepancy = False
            note = "the bill is dated no later than the other document\"""",
        new="""            note = "the bill is dated no later than the other document\"""",
        test="tests/test_bld_engine.py::TestTheDateOfShipment::"
        "test_a_bill_dated_earlier_than_the_invoice_is_not_a_discrepancy",
    ),
    Revert(
        name="a later date is not called a discrepancy",
        file=ENGINE,
        old="""        elif not rules.later_date_is_discrepancy:
            is_discrepancy = False
            note = "the rules do not treat a later date as a discrepancy\"""",
        new="""        elif not rules.later_date_is_discrepancy:
            note = "the rules do not treat a later date as a discrepancy\"""",
        test="tests/test_bld_engine.py::TestTheDateOfShipment::"
        "test_the_rules_can_stop_a_later_date_being_a_discrepancy",
    ),
    Revert(
        name="a general description is not called a discrepancy",
        file=ENGINE,
        old="""            if _corresponds(bill.lower(), other.lower()):
                is_discrepancy = False
                note = "the description corresponds\"""",
        new="""            if True:
                is_discrepancy = False
                note = "the description corresponds\"""",
        test="tests/test_bld_engine.py::TestTheDescription::"
        "test_a_general_description_is_a_discrepancy",
    ),
    Revert(
        name="the rules cannot ask for an exact description",
        file=ENGINE,
        old="""        elif _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the descriptions agree"
        else:
            note = "the descriptions do not agree\"""",
        new="""        elif True:
            is_discrepancy = False
            note = "the descriptions agree\"""",
        test="tests/test_bld_engine.py::TestTheDescription::"
        "test_the_rules_can_ask_for_an_exact_match_instead",
    ),
    Revert(
        name="the rules cannot ask for no named place",
        file=ENGINE,
        old="""            if bill_terms[0].upper() == other_terms[0].upper():
                is_discrepancy = False
                note = "the terms of sale agree\"""",
        new="""            if False:
                is_discrepancy = False
                note = "the terms of sale agree\"""",
        test="tests/test_bld_engine.py::TestTheTermsOfSale::"
        "test_the_rules_can_ask_for_no_named_place",
    ),
    Revert(
        name="a wrong date does not hold the payment",
        file=ENGINE,
        old="""    if field is FieldKind.DATE_OF_SHIPMENT:
        # The bank will not pay against a bill that says the goods
        # sailed later than the invoice does.
        return Effect.HOLD_PAYMENT""",
        new="""    if field is FieldKind.DATE_OF_SHIPMENT:
        # The bank will not pay against a bill that says the goods
        # sailed later than the invoice does.
        return Effect.CORRECT""",
        test="tests/test_bld_engine.py::TestTheEffect::"
        "test_a_wrong_date_holds_the_payment",
    ),
    Revert(
        name="a wrong quantity does not hold the cargo",
        file=ENGINE,
        old="""    if field is FieldKind.QUANTITY:
        # A quantity that does not agree with the invoice is what
        # customs checks, and it stops the release.
        return Effect.HOLD""",
        new="""    if field is FieldKind.QUANTITY:
        # A quantity that does not agree with the invoice is what
        # customs checks, and it stops the release.
        return Effect.CORRECT""",
        test="tests/test_bld_engine.py::TestTheEffect::"
        "test_a_wrong_quantity_holds_the_cargo",
    ),
    Revert(
        name="a wrong term of sale holds the cargo",
        file=ENGINE,
        old="""    if field is FieldKind.INCOTERM:
        # A wrong Incoterm decides who pays for what. It does not
        # stop the cargo, but it decides the bill.
        return Effect.CORRECT""",
        new="""    if field is FieldKind.INCOTERM:
        # A wrong Incoterm decides who pays for what. It does not
        # stop the cargo, but it decides the bill.
        return Effect.HOLD""",
        test="tests/test_bld_engine.py::TestTheEffect::"
        "test_a_wrong_term_of_sale_only_has_to_be_corrected",
    ),
    Revert(
        name="a discrepancy is not told to the bank",
        file=ENGINE,
        old="""    if effect is Effect.HOLD_PAYMENT:
        # The bank is the one holding the payment. It has to be told.
        return Resolution.DISCLOSE_TO_THE_BANK""",
        new="""    if effect is Effect.HOLD_PAYMENT:
        # The bank is the one holding the payment. It has to be told.
        return Resolution.ASK_THE_CARRIER_TO_AMEND""",
        test="tests/test_bld_engine.py::TestTheResolution::"
        "test_a_wrong_date_is_the_carriers_to_fix",
    ),
    Revert(
        name="a wrong quantity is the carriers to fix",
        file=ENGINE,
        old="""    if field in (FieldKind.DESCRIPTION, FieldKind.QUANTITY, FieldKind.WEIGHT):
        # The goods are the shipper's, and so is the invoice that
        # describes them. The bill follows the invoice.
        return Resolution.ASK_THE_SHIPPER_TO_AMEND""",
        new="""    if field in (FieldKind.DESCRIPTION, FieldKind.QUANTITY, FieldKind.WEIGHT):
        # The goods are the shipper's, and so is the invoice that
        # describes them. The bill follows the invoice.
        return Resolution.ASK_THE_CARRIER_TO_AMEND""",
        test="tests/test_bld_engine.py::TestTheResolution::"
        "test_a_wrong_quantity_is_the_shippers_to_fix",
    ),
    Revert(
        name="a hold is not worth the value of the goods",
        file=ENGINE,
        old="""    if effect is Effect.HOLD:
        return policy.cargo_value""",
        new="""    if effect is Effect.HOLD:
        return rules.amendment_cost""",
        test="tests/test_bld_engine.py::TestTheMoney::"
        "test_a_hold_is_worth_the_value_of_the_goods",
    ),
    Revert(
        name="the value of the goods is counted once per discrepancy",
        file=ENGINE,
        old="""    holding = holding_discrepancies(assessments)
    blocking = blocking_payment(assessments)
    if holding or blocking:
        return max(a.amount_at_stake for a in holding + blocking)
    return sum(a.amount_at_stake for a in assessments)""",
        new="""    return sum(a.amount_at_stake for a in assessments)""",
        test="tests/test_bld_engine.py::TestTheMoney::"
        "test_the_value_of_the_goods_is_counted_once",
    ),
    Revert(
        name="a shipped shipment has the same clock as one that has not",
        file=ENGINE,
        old="""    elif policy.shipment_has_sailed:
        # The goods are at sea. The clock starts when they arrive, not
        # now, so the days left are the ones after the sailing.
        days_to_cure = rules.cure_days_after_sailing""",
        new="""    elif policy.shipment_has_sailed:
        # The goods are at sea. The clock starts when they arrive, not
        # now, so the days left are the ones after the sailing.
        days_to_cure = rules.cure_days""",
        test="tests/test_bld_engine.py::TestTheDaysToCure::"
        "test_a_shipment_that_has_sailed_has_a_different_clock",
    ),
    Revert(
        name="the note is not kept",
        file=ENGINE,
        old="""        days_to_cure=days_to_cure,
        note=note,
    )""",
        new="""        days_to_cure=days_to_cure,
    )""",
        test="tests/test_bld_engine.py::TestTheNote::"
        "test_a_tolerated_difference_says_it_is_inside_the_tolerance",
    ),
    Revert(
        name="the same difference is reported twice",
        file=ENGINE,
        old="""    return tuple(_deduplicated(found))""",
        new="""    return tuple(found)""",
        test="tests/test_bld_engine.py::TestTheDifferences::"
        "test_the_same_difference_is_reported_once",
    ),
    Revert(
        name="the invoice and the packing list are not compared",
        file=ENGINE,
        old="""    (DocumentKind.COMMERCIAL_INVOICE, DocumentKind.PACKING_LIST),
)""",
        new="""    (DocumentKind.COMMERCIAL_INVOICE, DocumentKind.PACKING_LIST),
) if False else (
    DocumentKind.BILL_OF_LADING,
    DocumentKind.COMMERCIAL_INVOICE,
    DocumentKind.BILL_OF_LADING,
    DocumentKind.PACKING_LIST,
    DocumentKind.HOUSE_BILL,
    DocumentKind.BILL_OF_LADING,
    DocumentKind.HOUSE_BILL,
    DocumentKind.COMMERCIAL_INVOICE,
)""",
        test="tests/test_bld_engine.py::TestTheDifferences::"
        "test_the_invoice_and_the_packing_list_are_compared",
    ),
    Revert(
        name="the report calls a discrepancy something else",
        file=REPORT,
        old="""            f"{_count(len(real), 'discrepancy', 'discrepancies')} found. \"""",
        new="""            f"{_count(len(real), 'discrepancy', 'discrepancys')} found. \"""",
        test="tests/test_bld_report.py::TestTheSummary::"
        "test_two_discrepancies_are_plural",
    ),
    Revert(
        name="the report says one one",
        file=REPORT,
        old="""def _of_them(count: int) -> str:
    \"\"\"How many of the discrepancies a sentence is about.\"\"\"
    return f"{count} of them\"""",
        new="""def _of_them(count: int) -> str:
    \"\"\"How many of the discrepancies a sentence is about.\"\"\"
    return f"{count} one\"""",
        test="tests/test_bld_report.py::TestWhatTheReportMustNotSay::"
        "test_the_report_never_says_one_one",
    ),
    Revert(
        name="the report quotes the wrong number of days",
        file=REPORT,
        old="""        cure = max(a.days_to_cure for a in real)""",
        new="""        cure = rules.cure_days""",
        test="tests/test_bld_report.py::TestTheSummary::"
        "test_the_summary_does_not_quote_the_wrong_days",
    ),
    Revert(
        name="the report does not align the two documents",
        file=REPORT,
        old="""            width = max(len(against), len(compared))
            lines.append(f"    {against:<{width}}   {discrepancy.bill_value}")
            lines.append(f"    {compared:<{width}}   {discrepancy.other_value}")""",
        new="""            lines.append(f"    {against}      {discrepancy.bill_value}")
            lines.append(f"    {compared}      {discrepancy.other_value}")""",
        test="tests/test_bld_report.py::TestTheFactBlock::"
        "test_the_fact_block_aligns_the_two_documents",
    ),
    Revert(
        name="the report drops the reason from the fact block",
        file=REPORT,
        old="""            lines.append(f"    why              {assessment.note.capitalize()}")""",
        new="""            lines.append("    why              -")""",
        test="tests/test_bld_report.py::TestTheFactBlock::"
        "test_the_fact_block_says_why",
    ),
    Revert(
        name="the report drops the tolerable list",
        file=REPORT,
        old="""    if tolerable:
        lines.append("DIFFERENCES THAT ARE NOT DISCREPANCIES")""",
        new="""    if False:
        lines.append("DIFFERENCES THAT ARE NOT DISCREPANCIES")""",
        test="tests/test_bld_report.py::TestTheTolerableList::"
        "test_the_tolerable_list_has_a_heading",
    ),
    Revert(
        name="the report tells the reader the cargo is not held",
        file=REPORT,
        old="""    if effect is Effect.HOLD:
        return "The cargo is held until the paper is fixed.\"""",
        new="""    if effect is Effect.HOLD:
        return "The paper has to be corrected, but nothing stops.\"""",
        test="tests/test_bld_report.py::TestTheHoldingList::"
        "test_the_holding_list_says_the_cargo_is_held",
    ),
    Revert(
        name="the report does not say the goods have sailed",
        file=REPORT,
        old="""        if policy.shipment_has_sailed:
            lines.append("The goods have sailed. The days to cure are counted")
            lines.append("from the arrival, not from today.")""",
        new="""        if False:
            lines.append("The goods have sailed. The days to cure are counted")
            lines.append("from the arrival, not from today.")""",
        test="tests/test_bld_report.py::TestTheHeading::"
        "test_the_report_says_when_the_goods_have_sailed",
    ),
)


def apply(revert: Revert) -> None:
    """Break the rule."""
    text = revert.file.read_text()
    if revert.old not in text:
        raise SystemExit(
            f"revert '{revert.name}' does not apply: the anchor is not in "
            f"{revert.file}"
        )
    text = text.replace(revert.old, revert.new, 1)
    for old, new in revert.also:
        if old not in text:
            raise SystemExit(
                f"revert '{revert.name}' does not apply: the second anchor "
                f"is not in {revert.file}"
            )
        text = text.replace(old, new, 1)
    revert.file.write_text(text)

    for path, old, new in revert.also_in:
        other = path.read_text()
        if old not in other:
            raise SystemExit(
                f"revert '{revert.name}' does not apply: the anchor is not "
                f"in {path}"
            )
        path.write_text(other.replace(old, new, 1))


def restore(revert: Revert) -> None:
    """Put the rule back."""
    text = revert.file.read_text()
    text = text.replace(revert.new, revert.old, 1)
    for old, new in reversed(revert.also):
        text = text.replace(new, old, 1)
    revert.file.write_text(text)

    for path, old, new in reversed(revert.also_in):
        other = path.read_text()
        path.write_text(other.replace(new, old, 1))


def run_one(test: str) -> tuple[bool, str]:
    """Run one test. Returns whether it failed, and the output."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", test, "-p", "no:cacheprovider"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr
    # A suite that BREAKS is not a suite that NOTICED. The failure has
    # to be in the output, not just in the exit code.
    failed = "FAILED " in output or "ERROR " in output
    return failed, output


def main() -> int:
    """Break each rule and check that a test notices."""
    shutil.copytree(SRC, SRC.with_name("bld_backup"), dirs_exist_ok=True)

    guarded = 0
    unguarded: list[str] = []

    for revert in REVERTS:
        backup = SRC.with_name("bld_backup")
        shutil.rmtree(SRC)
        shutil.copytree(backup, SRC)
        try:
            apply(revert)
        except SystemExit as exc:
            print(f"  BROKE    {revert.name}")
            print(f"           {exc}")
            unguarded.append(revert.name)
            continue

        failed, output = run_one(revert.test)
        if failed:
            guarded += 1
            print(f"  GUARDED  {revert.name}")
        else:
            print(f"  UNGUARDED  {revert.name}")
            print(f"           the test {revert.test} did not fail")
            unguarded.append(revert.name)

        shutil.rmtree(SRC)
        shutil.copytree(backup, SRC)

    shutil.rmtree(SRC.with_name("bld_backup"))

    print()
    print(f"{guarded} of {len(REVERTS)} reverts are guarded.")
    if unguarded:
        print()
        print("These came back unguarded. Each one is a fault in the test,")
        print("not a pass: the test does not reach the branch, or it does")
        print("not isolate the rule it names. Fix the fixture, the test, or")
        print("the revert. Do not weaken the assertion.")
        for name in unguarded:
            print(f"  - {name}")
        return 1

    print("Every revert breaks a test that notices.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
