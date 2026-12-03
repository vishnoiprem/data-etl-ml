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
SOURCE = PROJECT / "src"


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
        name="D1 -- the recovery was not bounded below by what was actually paid",
        file="src/pcr/engine.py",
        old=(
            "    paid_up_to_standard = min(shipment.duty_paid, duty_at_standard)\n"
        ),
        new=(
            "    paid_up_to_standard = duty_at_standard\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheBill::"
            "test_a_shipment_that_paid_part_of_the_duty_overpaid_only_that_part"
        ),
    ),
    Revert(
        name="D2 -- a shipment that paid nothing was reported as fully overpaid",
        file="src/pcr/engine.py",
        old=(
            "    return max(0.0, paid_up_to_standard - duty_at_preferential)\n"
        ),
        new=(
            "    return paid_up_to_standard - duty_at_preferential\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestAPartialPreference::"
            "test_a_recovery_is_never_negative"
        ),
    ),
    Revert(
        name="D3 -- the recovery was not bounded above by the preference being worth something",
        file="src/pcr/engine.py",
        old=(
            "    paid_up_to_standard = min(shipment.duty_paid, duty_at_standard)\n"
            "    return max(0.0, paid_up_to_standard - duty_at_preferential)\n"
        ),
        new=(
            "    paid_up_to_standard = shipment.duty_paid\n"
            "    return max(0.0, paid_up_to_standard - duty_at_preferential)\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheBill::"
            "test_the_recovery_is_capped_at_what_the_preference_is_worth"
        ),
    ),
    Revert(
        name="D4 -- the minimum recovery value decided nothing",
        file="src/pcr/engine.py",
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
            "tests/test_pcr_engine.py::TestTheThreshold::"
            "test_a_recovery_below_the_threshold_is_not_worth_acting_on"
        ),
    ),
    Revert(
        name="D5 -- the severity bands were built from the threshold by multiplication",
        file="src/pcr/engine.py",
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
            "tests/test_pcr_engine.py::TestTheThreshold::"
            "test_the_threshold_is_not_used_to_build_the_severity_bands"
        ),
    ),
    Revert(
        name="D6 -- a recovery already asked for was counted as money still to be won",
        file="src/pcr/engine.py",
        old=(
            "    return sum(\n"
            "        recovery.net_recovery\n"
            "        for recovery in recoveries\n"
            "        if recovery.worth_acting and recovery.status not in IN_FLIGHT_STATUSES\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        recovery.net_recovery\n"
            "        for recovery in recoveries\n"
            "        if recovery.worth_acting\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheBook::"
            "test_the_recoverable_total_leaves_out_money_already_asked_for"
        ),
    ),
    Revert(
        name="D7 -- the reason said the standard rate was paid in full whatever the bill said",
        file="src/pcr/engine.py",
        old=(
            "    if shipment.duty_paid > duty_at_standard:\n"
            "        return (\n"
            "            f\"The duty paid was {shipment.duty_paid:,.2f}, which is above the \"\n"
            "            f\"{duty_at_standard:,.2f} the standard rate calls for.\"\n"
            "        )\n"
            "    if shipment.duty_paid < duty_at_standard:\n"
            "        return (\n"
            "            f\"The duty paid was {shipment.duty_paid:,.2f}, which is below the \"\n"
            "            f\"{duty_at_standard:,.2f} the standard rate calls for.\"\n"
            "        )\n"
        ),
        new=(
            "    if True:\n"
            "        return \"The standard rate was paid in full.\"\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheReasons::"
            "test_a_shipment_that_paid_too_much_says_so"
        ),
    ),
    Revert(
        name="D8 -- the duty paid above the standard rate was swallowed",
        file="src/pcr/engine.py",
        old=(
            "    over_declared = max(0.0, shipment.duty_paid - duty_at_standard)\n"
            "    under_declared = max(0.0, duty_at_standard - shipment.duty_paid)\n"
        ),
        new=(
            "    over_declared = 0.0\n"
            "    under_declared = 0.0\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheBill::"
            "test_a_shipment_that_paid_more_than_the_standard_rate_owes_the_excess"
        ),
    ),
    Revert(
        name="D9 -- the duty that was never paid was swallowed",
        file="src/pcr/engine.py",
        old=(
            "    over_declared = max(0.0, shipment.duty_paid - duty_at_standard)\n"
            "    under_declared = max(0.0, duty_at_standard - shipment.duty_paid)\n"
        ),
        new=(
            "    over_declared = max(0.0, shipment.duty_paid - duty_at_standard)\n"
            "    under_declared = 0.0\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheBill::"
            "test_a_shipment_that_paid_part_of_the_duty_owes_the_rest"
        ),
    ),
    Revert(
        name="D10 -- a qualification established after the shipment was allowed to claim it",
        file="src/pcr/engine.py",
        old=(
            "    if qualification.established_on is None or declared_on is None:\n"
            "        return True\n"
            "    return qualification.established_on <= declared_on\n"
        ),
        new=(
            "    if qualification.established_on is None or declared_on is None:\n"
            "        return True\n"
            "    return True\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheStatus::"
            "test_a_qualification_established_after_the_shipment_does_not_help"
        ),
    ),
    Revert(
        name="D11 -- an expired agreement was treated as in force",
        file="src/pcr/engine.py",
        old=(
            "    if agreement.expires_on is not None and declared_on > agreement.expires_on:\n"
            "        return False\n"
        ),
        new=(
            "    if agreement.expires_on is not None and declared_on > agreement.expires_on:\n"
            "        return True\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheStatus::"
            "test_an_expired_agreement_qualifies_not"
        ),
    ),
    Revert(
        name="D12 -- a preference worth nothing was treated as recoverable",
        file="src/pcr/engine.py",
        old=(
            "    if not shipment.agreement.preferential_rate < shipment.agreement.standard_rate:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheStatus::"
            "test_a_preference_worth_nothing_qualifies_not"
        ),
    ),
    Revert(
        name="D13 -- a claimed and allowed preference was also counted as a recovery",
        file="src/pcr/engine.py",
        old=(
            "    if shipment.claim_kind is ClaimKind.CLAIMED_ALLOWED:\n"
            "        # The money was already saved. Nothing to recover.\n"
            "        return Status.RECOVERED\n"
        ),
        new=(
            "    if shipment.claim_kind is ClaimKind.CLAIMED_ALLOWED:\n"
            "        # The money was already saved. Nothing to recover.\n"
            "        return Status.RECOVERABLE\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheStatus::"
            "test_a_preference_that_was_claimed_and_allowed_is_recovered"
        ),
    ),
    Revert(
        name="D14 -- a recovery already asked for was not marked as in flight",
        file="src/pcr/engine.py",
        old=(
            "    if shipment.claim_submitted:\n"
            "        # A recovery has already been asked for. It is not money in the\n"
            "        # bank and it is not money available; it is money being chased.\n"
            "        return Status.RECOVERABLE_CLAIMED\n"
        ),
        new=(
            "    if shipment.claim_submitted:\n"
            "        # A recovery has already been asked for. It is not money in the\n"
            "        # bank and it is not money available; it is money being chased.\n"
            "        return Status.RECOVERABLE\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheStatus::"
            "test_a_recovery_already_asked_for_is_in_flight"
        ),
    ),
    Revert(
        name="D15 -- the cost of claiming was not taken off the recovery",
        file="src/pcr/engine.py",
        old=(
            "    net = (overpaid - policy.recovery_cost) * policy.recovery_rate\n"
        ),
        new=(
            "    net = overpaid * policy.recovery_rate\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheMoney::"
            "test_the_net_recovery_is_after_the_cost_and_the_rate"
        ),
    ),
    Revert(
        name="D16 -- a recovery that costs more than it returns was still counted",
        file="src/pcr/engine.py",
        old=(
            "    net = (overpaid - policy.recovery_cost) * policy.recovery_rate\n"
            "    return max(0.0, net)\n"
        ),
        new=(
            "    net = (overpaid - policy.recovery_cost) * policy.recovery_rate\n"
            "    return net\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheMoney::"
            "test_a_recovery_that_costs_more_than_it_returns_is_nothing"
        ),
    ),
    Revert(
        name="D17 -- the recovery rate was ignored",
        file="src/pcr/engine.py",
        old=(
            "    net = (overpaid - policy.recovery_cost) * policy.recovery_rate\n"
            "    return max(0.0, net)\n"
        ),
        new=(
            "    net = (overpaid - policy.recovery_cost)\n"
            "    return max(0.0, net)\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheMoney::"
            "test_a_recovery_rate_below_one_reduces_the_money"
        ),
    ),
    Revert(
        name="D18 -- the report crashed on a shipment with no agreement",
        file="src/pcr/report.py",
        old=(
            "    if shipment.agreement is not None:\n"
            "        # The rate rows are shown whenever there is an agreement, even\n"
            "        # when the duty on them is zero. A reader looking at a nil\n"
            "        # shipment is entitled to know which rates were in play.\n"
            "        lines.append(\n"
            "            f\"    duty at {recovery.preferential_rate:.1%} preferential\"\n"
        ),
        new=(
            "    if True:\n"
            "        # The rate rows are shown whenever there is an agreement, even\n"
            "        # when the duty on them is zero. A reader looking at a nil\n"
            "        # shipment is entitled to know which rates were in play.\n"
            "        lines.append(\n"
            "            f\"    duty at {shipment.agreement.preferential_rate:.1%} preferential\"\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheDuties::"
            "test_a_shipment_with_no_agreement_shows_the_policy_default_rate"
        ),
    ),
    Revert(
        name="D19 -- the report did not show the duty paid above the standard rate",
        file="src/pcr/report.py",
        old=(
            "    if recovery.over_declared > 0.0:\n"
            "        lines.append(f\"    duty over-declared  {_money(recovery.over_declared)}\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"    duty over-declared  {_money(recovery.over_declared)}\")\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheDebts::"
            "test_an_over_declared_shipment_shows_the_debt"
        ),
    ),
    Revert(
        name="D20 -- the report did not show the duty that was never paid",
        file="src/pcr/report.py",
        old=(
            "    if recovery.under_declared > 0.0:\n"
            "        lines.append(f\"    duty under-declared {_money(recovery.under_declared)}\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"    duty under-declared {_money(recovery.under_declared)}\")\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheDebts::"
            "test_an_under_declared_shipment_shows_the_debt"
        ),
    ),
    Revert(
        name="D21 -- the book did not total the money already asked for",
        file="src/pcr/report.py",
        old=(
            "    if in_flight > 0.0:\n"
            "        lines.append(f\"  {_money(in_flight)} has been asked for and is in flight\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"  {_money(in_flight)} has been asked for and is in flight\")\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheBook::"
            "test_the_book_says_the_money_already_asked_for_separately"
        ),
    ),
    Revert(
        name="D22 -- the book did not total the duty paid above the standard rate",
        file="src/pcr/report.py",
        old=(
            "    if over_declared > 0.0:\n"
            "        lines.append(\n"
            "            f\"  {_money(over_declared)} of duty was paid above the standard rate\"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(\n"
            "            f\"  {_money(over_declared)} of duty was paid above the standard rate\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheDebts::"
            "test_the_book_totals_the_over_declaration"
        ),
    ),
    Revert(
        name="D23 -- the book did not total the duty that was never paid",
        file="src/pcr/report.py",
        old=(
            "    if under_declared > 0.0:\n"
            "        lines.append(f\"  {_money(under_declared)} of duty was never paid\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"  {_money(under_declared)} of duty was never paid\")\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheDebts::"
            "test_the_book_totals_the_under_declaration"
        ),
    ),
    Revert(
        name="D24 -- the book did not exclude recoveries below the threshold",
        file="src/pcr/report.py",
        old=(
            "    worth_acting = [recovery for recovery in recoveries if recovery.worth_acting]\n"
        ),
        new=(
            "    worth_acting = [\n"
            "        recovery\n"
            "        for recovery in recoveries\n"
            "        if recovery.status not in IN_FLIGHT_STATUSES\n"
            "    ]\n"
        ),
        caught_by=(
            "tests/test_pcr_report.py::TestTheBook::"
            "test_the_book_does_not_list_a_shipment_that_is_not_worth_acting_on"
        ),
    ),
    Revert(
        name="D25 -- the action for a debt said the money was recoverable",
        file="src/pcr/engine.py",
        old=(
            "            f\"Settle the {over_declared:,.2f} of duty paid above the standard \"\n"
            "            \"rate -- that is owed, not recoverable.\"\n"
        ),
        new=(
            "            f\"Claim back the {over_declared:,.2f} of duty paid above the \"\n"
            "            \"standard rate.\"\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheActions::"
            "test_an_over_declared_shipment_says_to_settle_the_debt"
        ),
    ),
    Revert(
        name="D26 -- the action did not mention the duty that was never paid",
        file="src/pcr/engine.py",
        old=(
            "    if under_declared > 0.0:\n"
            "        parts.append(\n"
            "            f\"Settle the {under_declared:,.2f} of duty that was never paid \"\n"
            "            \"-- that is owed, and a recovery does not cancel it.\"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        parts.append(\n"
            "            f\"Settle the {under_declared:,.2f} of duty that was never paid \"\n"
            "            \"-- that is owed, and a recovery does not cancel it.\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_pcr_engine.py::TestTheActions::"
            "test_an_under_declared_shipment_says_to_settle_the_debt"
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
