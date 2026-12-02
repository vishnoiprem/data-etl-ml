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

    #: The single test that must catch it.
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
                f"the anchor appears {text.count(self.old)} times in {self.file}, "
                f"so the revert is not safe to apply"
            )
        target.write_text(text.replace(self.old, self.new))
        for extra_old, extra_new in self.also:
            text = target.read_text()
            if text.count(extra_old) != 1:
                raise AssertionError(
                    f"the extra anchor appears {text.count(extra_old)} times in "
                    f"{self.file}, so the revert is not safe to apply"
                )
            target.write_text(text.replace(extra_old, extra_new))
        for other_file, other_old, other_new in self.also_in:
            other = root / other_file
            text = other.read_text()
            if text.count(other_old) != 1:
                raise AssertionError(
                    f"the anchor appears {text.count(other_old)} times in "
                    f"{other_file}, so the revert is not safe to apply"
                )
            other.write_text(text.replace(other_old, other_new))


REVERTS = [
    Revert(
        name="X1 -- an expired bond was treated as if it still covered the stock",
        file="src/cbd/engine.py",
        old=(
            "            bond_in_force = False\n"
            "            shortfall = duty_amount\n"
            "            cover_shortfall = duty_amount\n"
            "        else:\n"
        ),
        new=(
            "            bond_in_force = False\n"
            "            shortfall = max(0.0, required - bond_face_value)\n"
            "            cover_shortfall = max(0.0, required - bond_face_value)\n"
            "        else:\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheExpiredBond::"
            "test_an_expired_bond_leaves_the_whole_duty_uncovered"
        ),
    ),
    Revert(
        name="X2 -- a bond that had run out was still being paid for",
        file="src/cbd/engine.py",
        old=(
            "    if facility.bond is None:\n"
            "        return 0.0\n"
            "    if facility.bond.expires_on < policy.as_at:\n"
            "        return 0.0\n"
            "    return facility.bond.face_value * policy.bond_cost_rate\n"
        ),
        new=(
            "    if facility.bond is None:\n"
            "        return 0.0\n"
            "    return facility.bond.face_value * policy.bond_cost_rate\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheExpiredBond::"
            "test_an_expired_bond_is_not_being_paid_for"
        ),
    ),
    Revert(
        name="X3 -- a bond that covered the duty was said not to cover the stock",
        file="src/cbd/engine.py",
        old=(
            "    elif cover_shortfall > 0.0:\n"
            "        # The bond stands behind the duty, but not the margin on top\n"
        ),
        new=(
            "    elif False:\n"
            "        # The bond stands behind the duty, but not the margin on top\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheCover::"
            "test_a_bond_that_covers_the_duty_but_not_the_margin_is_a_top_up"
        ),
    ),
    Revert(
        name="X4 -- the two shortfalls were the same figure",
        file="src/cbd/engine.py",
        old=(
            "            shortfall = max(0.0, duty_amount - bond_face_value)\n"
            "            cover_shortfall = max(0.0, required - bond_face_value)\n"
        ),
        new=(
            "            shortfall = max(0.0, required - bond_face_value)\n"
            "            cover_shortfall = max(0.0, required - bond_face_value)\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheCover::"
            "test_the_two_shortfalls_are_different_figures"
        ),
    ),
    Revert(
        name="X5 -- the severity was cut on the duty on hand, not on the money at risk",
        file="src/cbd/model.py",
        old=(
            "        if self.resolution is Resolution.TOP_UP_THE_BOND:\n"
            "            return self.cover_shortfall\n"
            "        if self.resolution is Resolution.COVERED:\n"
            "            return 0.0\n"
            "        return self.duty_amount\n"
        ),
        new=(
            "        return self.duty_amount\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheSeverity::"
            "test_a_top_up_only_risks_the_margin"
        ),
    ),
    Revert(
        name="X6 -- the worst severity was taken over the whole book",
        file="src/cbd/engine.py",
        old=(
            "    action = facilities_needing_action(assessments)\n"
            "    if not action:\n"
            "        return Severity.NONE\n"
            "    return min((assessment.severity for assessment in action), key=order.get)\n"
        ),
        new=(
            "    if not assessments:\n"
            "        return Severity.NONE\n"
            "    return min((assessment.severity for assessment in assessments), key=order.get)\n"
        ),
        also=[
            (
                "    return replace(\n"
                "        assessment, severity=_severity_for(assessment.risk_amount, policy)\n"
                "    )\n",
                "    return replace(assessment, severity=_severity_for(duty_amount, policy))\n",
            ),
        ],
        caught_by=(
            "tests/test_cbd_engine.py::TestTheBook::"
            "test_the_worst_severity_is_among_the_facilities_needing_action"
        ),
    ),
    Revert(
        name="X7 -- the renewal charged the surety's charge a second time",
        file="src/cbd/engine.py",
        old=(
            "    return policy.admin_cost_per_day * policy.bond_increase_days\n"
        ),
        new=(
            "    return (\n"
            "        facility.bond.face_value * policy.bond_cost_rate\n"
            "        + policy.admin_cost_per_day * policy.bond_increase_days\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheRenewal::"
            "test_a_renewal_does_not_charge_the_surety_twice"
        ),
    ),
    Revert(
        name="X8 -- a bond that was short was reported as a renewal",
        file="src/cbd/engine.py",
        old=(
            "    if not bond_in_force:\n"
            "        resolution = Resolution.PAY_THE_DUTY\n"
            "        remedy_cost = _pay_duty_cost(duty_amount, policy)\n"
            "    elif shortfall > 0.0:\n"
        ),
        new=(
            "    if not bond_in_force:\n"
            "        resolution = Resolution.PAY_THE_DUTY\n"
            "        remedy_cost = _pay_duty_cost(duty_amount, policy)\n"
            "    elif renewal_date is not None:\n"
            "        resolution = Resolution.RENEW_THE_BOND\n"
            "        remedy_cost = _renewal_cost(facility, policy)\n"
            "    elif shortfall > 0.0:\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheRenewal::"
            "test_a_bond_that_is_short_has_to_be_increased_not_renewed"
        ),
    ),
    Revert(
        name="X9 -- a small top-up was charged the full administration",
        file="src/cbd/engine.py",
        old=(
            "    scaled_days = policy.bond_increase_days * min(\n"
            "        1.0,\n"
            "        increase / max(1.0, policy.bond_increase_threshold),\n"
            "    )\n"
        ),
        new=(
            "    scaled_days = policy.bond_increase_days\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheCosts::"
            "test_a_small_top_up_takes_less_of_the_businesss_time"
        ),
    ),
    Revert(
        name="X10 -- the duty was counted as a cost of paying it",
        file="src/cbd/engine.py",
        old=(
            "    penalty = duty_amount * policy.penalty_rate\n"
            "    withdrawal = policy.withdrawal_cost\n"
            "    return penalty + withdrawal\n"
        ),
        new=(
            "    penalty = duty_amount * policy.penalty_rate\n"
            "    withdrawal = policy.withdrawal_cost\n"
            "    return duty_amount + penalty + withdrawal\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheCosts::"
            "test_the_duty_itself_is_not_a_cost_of_paying_it"
        ),
    ),
    Revert(
        name="X11 -- the margin was added only to the part that was short",
        file="src/cbd/engine.py",
        old=(
            "    required = _required_bond(duty_amount, policy)\n"
            "    increase = max(0.0, required - facility.bond.face_value)\n"
            "    surety_cost = increase * policy.bond_cost_rate\n"
        ),
        new=(
            "    required = _required_bond(duty_amount, policy)\n"
            "    increase = max(0.0, duty_amount - facility.bond.face_value)\n"
            "    surety_cost = increase * policy.bond_cost_rate\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheCosts::"
            "test_the_margin_is_added_to_the_whole_bond_not_the_short_part"
        ),
    ),
    Revert(
        name="X12 -- the bond was charged for the part that was never needed",
        file="src/cbd/model.py",
        old=(
            "        return max(0.0, self.bond_face_value - self.required_bond_value)\n"
        ),
        new=(
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheExcess::"
            "test_the_excess_is_the_face_above_what_is_needed"
        ),
    ),
    Revert(
        name="X13 -- the wasted bond cost was not the charge on the excess",
        file="src/cbd/model.py",
        old=(
            "        return self.excess_bond * self.bond_cost_rate\n"
        ),
        new=(
            "        return self.bond_face_value * self.bond_cost_rate\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheExcess::"
            "test_the_wasted_cost_is_the_surety_charge_on_the_excess"
        ),
    ),
    Revert(
        name="X14 -- the shortfall total counted facilities that never had a bond",
        file="src/cbd/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.shortfall\n"
            "        for assessment in assessments\n"
            "        if assessment.facility.bond is not None\n"
            "        and assessment.resolution is not Resolution.COVERED\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.shortfall\n"
            "        for assessment in assessments\n"
            "        if assessment.resolution is not Resolution.COVERED\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheBook::"
            "test_the_shortfall_total_leaves_out_the_never_bonded"
        ),
    ),
    Revert(
        name="X15 -- the over-bonded list left out the small excesses",
        file="src/cbd/engine.py",
        old=(
            "    return tuple(\n"
            "        assessment for assessment in assessments if assessment.excess_bond > 0.0\n"
            "    )\n"
        ),
        new=(
            "    return tuple(\n"
            "        assessment for assessment in assessments if assessment.over_bonded\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_cbd_engine.py::TestTheBook::"
            "test_the_over_bonded_list_covers_every_facility_with_an_excess"
        ),
    ),
    Revert(
        name="X16 -- the figure beside a facility was the cost of putting it right",
        file="src/cbd/report.py",
        old=(
            "            f\"{_money(assessment.risk_amount)}  \"\n"
            "            f\"{assessment.severity.value}  \"\n"
        ),
        new=(
            "            f\"{_money(assessment.remedy_cost)}  \"\n"
            "            f\"{assessment.severity.value}  \"\n"
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestTheAttentionList::"
            "test_the_figure_beside_a_facility_is_the_money_at_risk"
        ),
    ),
    Revert(
        name="X17 -- the renewal of an oversized bond was not sized down",
        file="src/cbd/report.py",
        old=(
            "        if assessment.over_bonded:\n"
            "            return (\n"
            "                f\"The bond on {facility.name} expires on \"\n"
        ),
        new=(
            "        if False:\n"
            "            return (\n"
            "                f\"The bond on {facility.name} expires on \"\n"
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestWhatToDo::"
            "test_a_renewal_of_an_oversized_bond_says_to_write_it_smaller"
        ),
    ),
    Revert(
        name="X18 -- the report did not say what the figures in the list were",
        file="src/cbd/report.py",
        old=(
            "    lines.append(\"  the figures are the money at risk on each facility\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestTheAttentionList::"
            "test_it_says_what_the_figures_are"
        ),
    ),
    Revert(
        name="X19 -- the headline did not separate the uncovered from the unbonded",
        file="src/cbd/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_unbonded_duty(assessments))} of duty is on \"\n"
            "        f\"facilities with no bond behind it at all\"\n"
            "    )\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestTheHeadline::"
            "test_it_states_the_uncovered_duty_and_the_unbonded_duty_separately"
        ),
    ),
    Revert(
        name="X20 -- the headline said nothing about the bond the business does not need",
        file="src/cbd/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_wasted_bond_cost(assessments))} a year is what the \"\n"
            "        f\"book pays for cover it does not need, on {len(over)} of the \"\n"
            "        f\"{facility_count} facilities\"\n"
            "    )\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestTheHeadline::"
            "test_it_states_the_wasted_bond_cost"
        ),
    ),
    Revert(
        name="X21 -- the action text for a short bond said the bond did not cover the stock",
        file="src/cbd/report.py",
        old=(
            "        f\"{_money(assessment.duty_amount)}, so it does not stand behind \"\n"
            "        f\"the whole duty on the stock. A bond is one promise about the \"\n"
        ),
        new=(
            "        f\"{_money(assessment.duty_amount)}, so it does not cover the \"\n"
            "        f\"stock on hand. A bond is one promise about the \"\n"
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestWhatToDo::"
            "test_a_short_bond_is_told_to_ask_the_surety_for_more"
        ),
    ),
    Revert(
        name="X22 -- a facility that never had a bond was told its bond had expired",
        file="src/cbd/report.py",
        old=(
            "        if facility.bond is None:\n"
            "            return (\n"
            "                f\"There is no bond in force on {facility.name}, so there \"\n"
            "                f\"is nothing behind the deferral. Pay the duty on the \"\n"
        ),
        new=(
            "        if facility.bond is None:\n"
            "            return (\n"
            "                f\"The bond on {facility.name} expired, so there \"\n"
            "                f\"is nothing behind the deferral. Pay the duty on the \"\n"
        ),
        caught_by=(
            "tests/test_cbd_report.py::TestWhatToDo::"
            "test_a_facility_that_never_had_a_bond_does_not_say_it_expired"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse
    -- is the checker breaking, and it would count as guarded for
    every defect it touched. Only a FAILED test counts.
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
