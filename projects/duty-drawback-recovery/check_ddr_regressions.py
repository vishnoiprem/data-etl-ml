#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs the suite, and checks that a
test actually **failed**.

Two rules make the result mean something.

**A suite that BREAKS is not a suite that NOTICED.** A revert that
leaves the source unimportable produces a collection ERROR. That is
not a test noticing the defect -- it is the checker breaking, and it
would count as guarded for every defect it touched. Only a `FAILED `
line counts.

**Every revert needs a test that fails on it ALONE.** Running the
whole suite proves the revert is caught *somewhere*, which is not the
same thing: two reverts that both touch one number mask each other.
Each revert below names the single test that must catch it, and the
checker runs that test on its own.

Run it with no arguments to check every revert.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parent


@dataclass
class Revert:
    """One defect, and the change that puts it back."""

    #: What this defect was.
    name: str

    #: The file to change, relative to the project.
    file: str

    #: The text to find.
    old: str

    #: The text to put in its place.
    new: str

    #: The single test that must fail on this revert.
    caught_by: str

    #: More changes to the same file, applied together.
    also: list[tuple[str, str]] = field(default_factory=list)

    #: Changes to other files, applied together.
    also_in: list[tuple[str, str, str]] = field(default_factory=list)

    def apply(self, root: Path) -> None:
        """Put this defect back in the copy of the project."""
        target = root / self.file
        text = target.read_text()
        if text.count(self.old) != 1:
            raise AssertionError(
                f"{self.name}: the anchor appears {text.count(self.old)} times in "
                f"{self.file}, so the revert is not safe to apply"
            )
        text = text.replace(self.old, self.new)
        for old, new in self.also:
            if text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the second anchor appears {text.count(old)} times"
                )
            text = text.replace(old, new)
        target.write_text(text)

        for other_file, old, new in self.also_in:
            other = root / other_file
            other_text = other.read_text()
            if other_text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the anchor in {other_file} appears "
                    f"{other_text.count(old)} times"
                )
            other.write_text(other_text.replace(old, new))


#: The defects found while building this project.
REVERTS: list[Revert] = [
    Revert(
        name="D1 -- the same duty on one import was claimed twice over",
        file="src/ddr/engine.py",
        old=(
            "        duty_allowed, over_claimed = _duty_allowed_for(\n"
            "            export, duty_claimed, remaining[key]\n"
            "        )\n"
            "        remaining[key] = max(0.0, remaining[key] - duty_allowed)\n"
        ),
        new=(
            "        duty_allowed = duty_claimed\n"
            "        over_claimed = 0.0\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheDutyPool::"
            "test_two_exports_cannot_claim_the_same_duty_twice"
        ),
    ),
    Revert(
        name="D2 -- the excess claim was quietly dropped instead of reported",
        file="src/ddr/engine.py",
        old=(
            "    allowed = min(duty_claimed, max(0.0, remaining))\n"
            "    return allowed, duty_claimed - allowed\n"
        ),
        new=(
            "    allowed = min(duty_claimed, max(0.0, remaining))\n"
            "    return allowed, 0.0\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheDutyPool::"
            "test_the_excess_is_reported_as_an_over_claim"
        ),
    ),
    Revert(
        name="D3 -- a closed window did not stop a claim being asked for",
        file="src/ddr/engine.py",
        old=(
            "    if claim is not None and claim.filed_on is not None:\n"
            "        return claim.filed_on <= deadline\n"
            "    if today is None:\n"
            "        return True\n"
            "    return today <= deadline\n"
        ),
        new=(
            "    if claim is not None and claim.filed_on is not None:\n"
            "        return claim.filed_on <= deadline\n"
            "    return True\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheWindow::"
            "test_a_window_that_has_closed_with_no_claim_is_expired"
        ),
    ),
    Revert(
        name="D4 -- a claim filed after the window was still worth money",
        file="src/ddr/engine.py",
        old=(
            "    if status is Status.EXPIRED:\n"
            "        # The claim was filed too late, so the authority will not\n"
            "        # entertain it. The duty was real and the figure is worth\n"
            "        # knowing, but no money comes of it: the business is not going\n"
            "        # to get it back, and a recovery figure that says otherwise\n"
            "        # sends it to work a claim that cannot succeed.\n"
            "        net_recovery = 0.0\n"
        ),
        new=(
            "    if False:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheWindow::"
            "test_a_claim_filed_after_the_window_is_worth_nothing"
        ),
    ),
    Revert(
        name="D5 -- an import with no duty on it was reported as recoverable",
        file="src/ddr/engine.py",
        old=(
            "    if export.source_import.duty_paid <= 0.0:\n"
            "        # The import carried no duty. There is nothing to draw back,\n"
            "        # and saying \"recoverable\" would put a claim on the page for\n"
            "        # money that does not exist.\n"
            "        return Status.NO_DUTY_PAID\n"
        ),
        new=(
            "    if False:\n"
            "        return Status.NO_DUTY_PAID\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheStatus::"
            "test_an_import_with_no_duty_paid_has_nothing_to_draw_back"
        ),
    ),
    Revert(
        name="D6 -- an export with no import was reported as recoverable",
        file="src/ddr/engine.py",
        old=(
            "    if export.source_import is None:\n"
            "        # There is no import to draw back against, so there is no\n"
            "        # claim. Not an error: some exports use domestic inputs.\n"
            "        return Status.NO_SOURCE_IMPORT\n"
        ),
        new=(
            "    if False:\n"
            "        return Status.NO_SOURCE_IMPORT\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheStatus::"
            "test_an_export_with_no_import_has_nothing_to_draw_back"
        ),
    ),
    Revert(
        name="D7 -- the unused merchandise scheme refunded all of the duty",
        file="src/ddr/engine.py",
        old=(
            "    if export.basis is DrawbackBasis.UNUSED_MERCHANDISE:\n"
            "        return policy.unused_merchandise_rate\n"
            "    return policy.manufacturing_rate\n"
        ),
        new=(
            "    if export.basis is DrawbackBasis.UNUSED_MERCHANDISE:\n"
            "        return 1.0\n"
            "    return policy.manufacturing_rate\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheMoney::"
            "test_the_unused_merchandise_scheme_keeps_a_retention"
        ),
    ),
    Revert(
        name="D8 -- the claim was not bounded by the duty actually paid",
        file="src/ddr/engine.py",
        old=(
            "    share = min(1.0, max(0.0, export.share_used))\n"
            "    return max(0.0, source.duty_paid) * share\n"
        ),
        new=(
            "    share = min(1.0, max(0.0, export.share_used))\n"
            "    return max(0.0, source.value * 0.10) * share\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheMoney::"
            "test_the_claim_is_bounded_by_the_duty_actually_paid"
        ),
    ),
    Revert(
        name="D9 -- the share of the import was ignored",
        file="src/ddr/engine.py",
        old=(
            "    share = min(1.0, max(0.0, export.share_used))\n"
            "    return max(0.0, source.duty_paid) * share\n"
        ),
        new=(
            "    return max(0.0, source.duty_paid)\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheMoney::"
            "test_the_claim_is_the_duty_paid_times_the_share"
        ),
    ),
    Revert(
        name="D10 -- the minimum recovery value decided nothing",
        file="src/ddr/engine.py",
        old=(
            "    if net_recovery <= 0.0:\n"
            "        return False\n"
            "    return net_recovery >= policy.minimum_recovery_value\n"
        ),
        new=(
            "    if net_recovery <= 0.0:\n"
            "        return False\n"
            "    return True\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheThreshold::"
            "test_a_recovery_below_the_threshold_is_not_worth_acting_on"
        ),
    ),
    Revert(
        name="D11 -- the severity bands were built from the threshold by multiplication",
        file="src/ddr/engine.py",
        old=(
            "    if net_recovery >= policy.critical_recovery_value > 0.0:\n"
            "        return Severity.CRITICAL\n"
            "    if net_recovery >= policy.high_recovery_value > 0.0:\n"
            "        return Severity.HIGH\n"
            "    if net_recovery >= policy.medium_recovery_value > 0.0:\n"
            "        return Severity.MEDIUM\n"
        ),
        new=(
            "    if net_recovery >= policy.minimum_recovery_value * 10:\n"
            "        return Severity.CRITICAL\n"
            "    if net_recovery >= policy.minimum_recovery_value * 3:\n"
            "        return Severity.HIGH\n"
            "    if net_recovery >= policy.minimum_recovery_value:\n"
            "        return Severity.MEDIUM\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheSeverity::"
            "test_the_bands_are_not_built_out_of_the_threshold"
        ),
    ),
    Revert(
        name="D12 -- the cost of claiming was not taken off",
        file="src/ddr/engine.py",
        old=(
            "    net = (duty_recoverable - policy.recovery_cost) * policy.recovery_rate\n"
        ),
        new=(
            "    net = duty_recoverable * policy.recovery_rate\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheMoney::"
            "test_the_net_recovery_takes_off_the_cost_of_claiming"
        ),
    ),
    Revert(
        name="D13 -- the share of claims that succeed was not taken off",
        file="src/ddr/engine.py",
        old=(
            "    net = (duty_recoverable - policy.recovery_cost) * policy.recovery_rate\n"
        ),
        new=(
            "    net = duty_recoverable - policy.recovery_cost\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheMoney::"
            "test_the_net_recovery_takes_off_the_share_of_claims_that_fail"
        ),
    ),
    Revert(
        name="D14 -- a claim already filed was counted as money still to be won",
        file="src/ddr/engine.py",
        old=(
            "        if recovery.worth_acting and recovery.status not in IN_FLIGHT_STATUSES\n"
        ),
        new=(
            "        if recovery.worth_acting\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheBook::"
            "test_a_claim_already_filed_is_not_counted_as_money_to_be_won"
        ),
    ),
    Revert(
        name="D15 -- the money already in flight was not totalled",
        file="src/ddr/engine.py",
        old=(
            "    return sum(\n"
            "        recovery.net_recovery\n"
            "        for recovery in recoveries\n"
            "        if recovery.status in IN_FLIGHT_STATUSES\n"
            "    )\n"
        ),
        new=(
            "    return 0.0\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheBook::"
            "test_the_book_gives_the_in_flight_total"
        ),
    ),
    Revert(
        name="D16 -- the total claimed counted claims that were never made",
        file="src/ddr/engine.py",
        old=(
            "    return sum(\n"
            "        recovery.duty_allowed\n"
            "        for recovery in recoveries\n"
            "        if recovery.status in (\n"
            "            Status.RECOVERED,\n"
            "            *IN_FLIGHT_STATUSES,\n"
            "            Status.APPEALABLE,\n"
            "        )\n"
            "    )\n"
        ),
        new=(
            "    return sum(recovery.duty_allowed for recovery in recoveries)\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheBook::"
            "test_the_total_claimed_is_the_duty_actually_claimed"
        ),
    ),
    Revert(
        name="D17 -- the duty claimed twice was not totalled",
        file="src/ddr/engine.py",
        old=(
            "    return sum(recovery.over_claimed for recovery in recoveries)\n"
        ),
        new=(
            "    return 0.0\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheBook::"
            "test_the_book_reports_the_duty_claimed_more_than_once"
        ),
    ),
    Revert(
        name="D18 -- the page did not show the duty that had been claimed twice",
        file="src/ddr/report.py",
        old=(
            "    if recovery.over_claimed > 0.0:\n"
            "        lines.append(f\"    over-claimed        {_money(recovery.over_claimed)}\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"    over-claimed        {_money(recovery.over_claimed)}\")\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheDuties::test_the_over_claim_is_shown"
        ),
    ),
    Revert(
        name="D19 -- the page did not show the duty that may be claimed",
        file="src/ddr/report.py",
        old=(
            "    lines.append(f\"    duty allowed        {_money(recovery.duty_allowed)}\")\n"
        ),
        new=(
            "    lines.append(\"    duty allowed        0.00\")\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheDuties::"
            "test_the_block_shows_the_duty_that_may_be_claimed"
        ),
    ),
    Revert(
        name="D20 -- the page did not show the share that was used",
        file="src/ddr/report.py",
        old=(
            "    lines.append(f\"    share used          {export.share_used:.1%}\")\n"
        ),
        new=(
            "    lines.append(\"    share used          100.0%\")\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheShipmentBlock::test_the_block_gives_the_share_used"
        ),
    ),
    Revert(
        name="D21 -- the page did not show the scheme's refund rate",
        file="src/ddr/report.py",
        old=(
            "    lines.append(f\"    refund rate         {recovery.refund_rate:.1%}\")\n"
        ),
        new=(
            "    lines.append(\"    refund rate         100.0%\")\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheShipmentBlock::"
            "test_the_block_gives_the_refund_rate"
        ),
    ),
    Revert(
        name="D22 -- the page asked for a claim whose window had closed",
        file="src/ddr/engine.py",
        old=(
            "    if status is Status.EXPIRED:\n"
            "        if claim is not None and claim.filed_on is not None:\n"
            "            return (\n"
            "                \"Nothing to do. The claim was filed too late, and the duty \"\n"
            "                \"cannot be drawn back.\"\n"
            "            )\n"
            "        return (\n"
            "            \"Nothing to do. The window for claiming this drawback has closed, \"\n"
            "            \"and no claim was made in time.\"\n"
            "        )\n"
        ),
        new=(
            "    if status is Status.EXPIRED:\n"
            "        return (\n"
            "            \"File the drawback claim and set aside \"\n"
            "            f\"{net_recovery:,.2f} if it is allowed.\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestThePageDoesNotContradictItself::"
            "test_the_action_does_not_ask_for_a_claim_the_window_has_closed"
        ),
    ),
    Revert(
        name="D23 -- the page asked for a claim on an import with no duty on it",
        file="src/ddr/engine.py",
        old=(
            "    if status is Status.NO_DUTY_PAID:\n"
            "        return (\n"
            "            \"Nothing to do. No duty was paid on the import, so there is nothing \"\n"
            "            \"to draw back.\"\n"
            "        )\n"
        ),
        new=(
            "    if status is Status.NO_DUTY_PAID:\n"
            "        return (\n"
            "            \"File the drawback claim and set aside \"\n"
            "            f\"{net_recovery:,.2f} if it is allowed.\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestThePageDoesNotContradictItself::"
            "test_the_action_does_not_ask_for_duty_that_was_never_paid"
        ),
    ),
    Revert(
        name="D24 -- the page did not say when the window closed",
        file="src/ddr/engine.py",
        old=(
            "        if deadline is not None:\n"
            "            return (\n"
            "                f\"The window for claiming this drawback closed on \"\n"
            "                f\"{deadline.isoformat()} and no claim was made, so the duty \"\n"
            "                \"cannot be drawn back.\"\n"
            "            )\n"
        ),
        new=(
            "        if deadline is not None:\n"
            "            return (\n"
            "                \"The window for claiming this drawback has closed, so the duty \"\n"
            "                \"cannot be drawn back.\"\n"
            "            )\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheWindow::"
            "test_a_closed_window_says_when_it_closed"
        ),
    ),
    Revert(
        name="D25 -- the reason did not say what share of the import was used",
        file="src/ddr/engine.py",
        old=(
            "    percent = share * 100.0\n"
            "    return (\n"
            "        f\"{percent:.1f} per cent of the import went into this export, so the \"\n"
            "        \"claim is made on that share of the duty.\"\n"
            "    )\n"
        ),
        new=(
            "    percent = share * 100.0\n"
            "    return \"The import went into this export.\"\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheReasons::"
            "test_a_recoverable_export_says_the_share_that_was_used"
        ),
    ),
    Revert(
        name="D26 -- the reason did not say why the claim was refused",
        file="src/ddr/engine.py",
        old=(
            "        reason = claim.refusal_reason if claim is not None else \"\"\n"
            "        base = \"The drawback was claimed and refused, so it can be appealed.\"\n"
            "        if reason:\n"
            "            return f\"{base} The refusal was: {reason}\"\n"
            "        return base\n"
        ),
        new=(
            "        return \"The drawback was claimed and refused, so it can be appealed.\"\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheReasons::"
            "test_an_appealable_export_says_why_it_was_refused"
        ),
    ),
    Revert(
        name="D27 -- the action did not say not to claim the excess",
        file="src/ddr/engine.py",
        old=(
            "    if over_claimed > 0.0:\n"
            "        parts.append(\n"
            "            f\"Do not claim the {over_claimed:,.2f} of this export's duty: the \"\n"
            "            \"import it draws on does not have that much duty left, and filing a \"\n"
            "            \"claim that \"\n"
            "            \"does not add up risks the whole of it being refused. \"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        parts.append(\n"
            "            f\"Do not claim the {over_claimed:,.2f} of this export's duty.\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheDutyPool::"
            "test_the_action_says_not_to_claim_the_excess"
        ),
    ),
    Revert(
        name="D28 -- the claim in flight was not recognised as in flight",
        file="src/ddr/engine.py",
        old=(
            "    if claim.allowed is None:\n"
            "        # A claim was filed and the authority has not decided it yet.\n"
            "        # The money is in flight: it is not in the bank, and it is not\n"
            "        # money still to be won either, because the claim is already\n"
            "        # made.\n"
            "        return Status.RECOVERABLE_CLAIMED\n"
        ),
        new=(
            "    if claim.allowed is None:\n"
            "        return Status.RECOVERABLE\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheBook::"
            "test_a_claim_already_filed_is_not_counted_as_money_to_be_won"
        ),
    ),
    Revert(
        name="D29 -- a closed window took duty from a live claim on the same import",
        file="src/ddr/engine.py",
        old=(
            "    for index, status in enumerate(statuses):\n"
            "        if status is not Status.EXPIRED:\n"
            "            allocations[index] = draw(index, status)\n"
            "\n"
            "    for index, status in enumerate(statuses):\n"
            "        if status is Status.EXPIRED:\n"
            "            allocations[index] = draw(index, status)\n"
        ),
        new=(
            "    for index, status in enumerate(statuses):\n"
            "        allocations[index] = draw(index, status)\n"
        ),
        caught_by=(
            "tests/test_ddr_engine.py::TestTheDutyPool::"
            "test_a_closed_window_does_not_starve_a_live_claim"
        ),
    ),
    Revert(
        name="D30 -- the page did not say the duty was paid more than once",
        file="src/ddr/report.py",
        old=(
            "    if over_claimed_total > 0.0:\n"
            "        lines.append(\n"
            "            f\"  {_money(over_claimed_total)} of duty has been claimed more than \"\n"
            "            \"once\"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(\n"
            "            f\"  {_money(over_claimed_total)} of duty has been claimed more than \"\n"
            "            \"once\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_ddr_report.py::TestTheBook::"
            "test_the_book_reports_the_duty_claimed_more_than_once"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually noticed, as opposed to the suite breaking.

    A revert that leaves the source unimportable produces a collection
    ERROR. That is not a test noticing the defect: it is the checker
    breaking, and it would count as guarded for every defect it
    touched. Only a FAILED test counts.
    """
    for line in output.splitlines():
        if line.startswith("FAILED "):
            return True
    return False


def _summary(output: str) -> str:
    """The last few lines of the output, for the reader."""
    lines = [line for line in output.splitlines() if line.strip()]
    return "\n              ".join(lines[-6:])


def _run(root: Path, test_id: str | None = None) -> tuple[int, str]:
    """Run pytest in the copy, and return the output."""
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"]
    if test_id is not None:
        command.append(test_id)
    result = subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def check_one(revert: Revert) -> tuple[bool, str]:
    """Whether one revert is guarded by a test that fails on it alone.

    The single test named on the revert is run on its own, not the
    whole suite. Running the whole suite proves the revert is caught
    *somewhere*, which is not the same thing: two reverts that both
    touch one number mask each other, and a revert that only trips an
    unrelated test is not guarded at all.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(PROJECT, root, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            revert.apply(root)
        except AssertionError as exc:
            return False, str(exc)

        code, output = _run(root, revert.caught_by)
        if code == 0:
            return False, (
                f"the test that should catch it passed on the reverted code "
                f"({revert.caught_by})"
            )
        if not _noticed(output):
            return False, f"the suite broke rather than a test failing\n{_summary(output)}"
        return True, ""


def main() -> int:
    """Check every revert, and report."""
    print(f"checking {len(REVERTS)} reverts in {PROJECT.name}")
    print()

    unguarded: list[str] = []
    for revert in REVERTS:
        guarded, why = check_one(revert)
        if guarded:
            print(f"  guarded    {revert.name}")
        else:
            unguarded.append(f"{revert.name} -- {why}")
            print(f"  UNGUARDED  {revert.name}")
            print(f"              {why}")

    print()
    if unguarded:
        print(f"{len(unguarded)} of {len(REVERTS)} defects are NOT guarded by a test:")
        for item in unguarded:
            print(f"  - {item}")
        return 1

    print(
        f"every defect found while building this is guarded by a test "
        f"({len(REVERTS)} of {len(REVERTS)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
