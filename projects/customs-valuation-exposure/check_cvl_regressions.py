#!/usr/bin/env python3
"""Prove that the cvl tests actually guard the defects they were written for.

Each check below reverts one defect -- puts the broken behaviour back
into the source, runs the test suite, and insists that the suite
FAILS. A check that passes means the defect is unguarded: either the
test does not exercise the rule, or it exercises it too weakly to see
the difference.

The build is not finished until every check here fails for the right
reason.

    python3 check_cvl_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"


class Revert:
    """One defect, put back, and the test that has to notice.

    A defect that is spread over several places in the source is
    spread over several edits here. Removing only one of them leaves
    the rule working through the others, and the suite passes when it
    should fail.
    """

    def __init__(self, name: str, path: Path, old: str, new: str, why: str) -> None:
        self.name = name
        self.path = path
        self.old = old
        self.new = new
        self.why = why
        #: Extra edits, for a defect that lives in more than one
        #: place. Each is a (old, new) pair against the same file.
        self.extra_edits: list[tuple[str, str]] = []
        #: Extra edits in a different file. Each is a
        #: (path, old, new) triple.
        self.other_file_edits: list[tuple[Path, str, str]] = []

    def also(self, old: str, new: str) -> "Revert":
        """Add another place the same defect lives."""
        self.extra_edits.append((old, new))
        return self

    def also_in(self, path: Path, old: str, new: str) -> "Revert":
        """Add another place the same defect lives, in another file."""
        self.other_file_edits.append((path, old, new))
        return self


REVERTS: list[Revert] = [
    # ---------------------------------------------------------------- D1
    Revert(
        name="D1: a shipment with no sale to value is filed as clear",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    if valuation.declared_unit_price <= 0:\n"
            "        # There was no sale to value. The customs value has to be\n"
            "        # rebuilt, and whatever the authority rebuilds it to is the\n"
            "        # base the duty is charged on. A shipment with no declared\n"
            "        # price is not a shipment with no duty.\n"
            "        return Status.RECONSTRUCTED\n"
        ),
        new="",
        why="a shipment with no declared price still carries duty",
    ),
    # ---------------------------------------------------------------- D2
    Revert(
        name="D2: the duty is charged on the authority value, not the customs value",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    duty_at_fair = fair_value * valuation.duty_rate\n"
        ),
        new=(
            "    duty_at_fair = customs_value * valuation.duty_rate\n"
        ),
        why="the duty on the customs value and the duty on the authority value"
        " are different numbers",
    ),
    # ---------------------------------------------------------------- D3
    Revert(
        name="D3: the adjustments are not added to the customs value",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    customs_value = declared_value + adjustments\n"
        ),
        new=(
            "    customs_value = declared_value\n"
        ),
        why="the authority adds the assists, the royalties and the packing",
    ),
    # ---------------------------------------------------------------- D4
    Revert(
        name="D4: the adjustments are not multiplied by the quantity",
        path=SRC / "cvl" / "model.py",
        old=(
            "    @property\n"
            "    def adjustment_total(self) -> float:\n"
            '        """What the authority adds to the price, over the whole shipment."""\n'
            "        return self.adjustments.total() * self.quantity\n"
        ),
        new=(
            "    @property\n"
            "    def adjustment_total(self) -> float:\n"
            '        """What the authority adds to the price, over the whole shipment."""\n'
            "        return self.adjustments.total()\n"
        ),
        why="a per-unit adjustment applies to every unit in the shipment",
    ),
    # ---------------------------------------------------------------- D5
    Revert(
        name="D5: an unrelated price is revalued as if it were a related one",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    elif (\n"
            "        valuation.related_party\n"
            "        and policy.related_party_scrutiny\n"
            "        and valuation.fair_unit_value > 0\n"
            "    ):\n"
            "        # Only a related-party price can be revalued. Where the buyer\n"
            "        # and the seller are unrelated, the price is what an unrelated\n"
            "        # buyer paid, and the customs value is that price.\n"
            "        fair_value = valuation.fair_unit_value * valuation.quantity\n"
        ),
        new=(
            "    elif valuation.fair_unit_value > 0:\n"
            "        fair_value = valuation.fair_unit_value * valuation.quantity\n"
        ),
        why="the authority has no basis to revalue a price an unrelated buyer paid",
    ),
    # ---------------------------------------------------------------- D6
    Revert(
        name="D6: the cover threshold is never used",
        path=SRC / "cvl" / "engine.py",
        old=(
            "        if cover < policy.cover_threshold:\n"
            "            # The money already paid does not reach enough of the\n"
            "            # liability. The business is exposed to a bill it has not\n"
            "            # budgeted for.\n"
            "            return Severity.CRITICAL\n"
        ),
        new="",
        why="a revaluation that is already paid for is not worth acting on",
    ),
    # ---------------------------------------------------------------- D7
    # An unpaid duty filed as clear. The rule is guarded by D21, which
    # puts the whole threshold test back. This one takes the branch
    # away entirely, and the two together cover both ways the rule
    # can be broken.
    Revert(
        name="D7: an unpaid duty is filed as clear",
        path=SRC / "cvl" / "engine.py",
        old=(
            "            return Status.UNDER_PAID\n"
        ),
        new=(
            "            return Status.CLEAR\n"
        ),
        why="money owed cannot be filed as nothing to do",
    ),
    # ---------------------------------------------------------------- D8
    Revert(
        name="D8: the report shows a ratio of one against a customs value of nothing",
        path=SRC / "cvl" / "report.py",
        old=(
            "    if exposure.customs_value > 0:\n"
            "        lines.append(\n"
            "            f\"    {'the authority over the customs value':<26}\"\n"
            "            f\" {exposure.revaluation_ratio:>15.2f}x\"\n"
            "        )\n"
            "    else:\n"
            "        # There is no customs value to compare against, so there is no\n"
            "        # ratio. Saying 1.00x would be a claim that the two values are\n"
            "        # the same, and one of them is nothing.\n"
            "        lines.append(\n"
            "            f\"    {'the authority over the customs value':<26}\"\n"
            "            f\" {'no customs value':>16}\"\n"
            "        )\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"    {'the authority over the customs value':<26}\"\n"
            "        f\" {exposure.revaluation_ratio:>15.2f}x\"\n"
            "    )\n"
        ),
        why="there is no ratio against a value of nothing",
    ),
    # ---------------------------------------------------------------- D9
    Revert(
        name="D9: the report hides the cover when nothing has been paid",
        path=SRC / "cvl" / "report.py",
        old=(
            "    if exposure.cover > 0 or exposure.shortfall > 0:\n"
            "        lines.append(\n"
            "            f\"    {'the duty is covered by':<26}\"\n"
            "            f\" {exposure.cover * 100:>15.1f}%\"\n"
            "        )\n"
        ),
        new=(
            "    if exposure.cover > 0:\n"
            "        lines.append(\n"
            "            f\"    {'the duty is covered by':<26}\"\n"
            "            f\" {exposure.cover * 100:>15.1f}%\"\n"
            "        )\n"
        ),
        why="the reader has to see that nothing has been paid",
    ),
    # ---------------------------------------------------------------- D10
    Revert(
        name="D10: the reconstructed value is a unit value, not a shipment value",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    net = valuation.resale_unit_price * (1.0 - valuation.resale_margin)\n"
            "    return net * valuation.quantity\n"
        ),
        new=(
            "    net = valuation.resale_unit_price * (1.0 - valuation.resale_margin)\n"
            "    return net\n"
        ),
        why="the margin is on the whole of what the business sells",
    ),
    # ---------------------------------------------------------------- D11
    Revert(
        name="D11: the reconstructed reason does not name the duty",
        path=SRC / "cvl" / "engine.py",
        old=(
            "            f\" from the resale price and the margin, and it comes to\"\n"
            "            f\" {fair_value:,.2f}, which carries {duty_at_fair:,.2f} of duty and\"\n"
            "            f\" leaves {shortfall:,.2f} still owed\"\n"
        ),
        new=(
            "            f\" from the resale price and the margin, and it comes to\"\n"
            "            f\" {fair_value:,.2f}\"\n"
        ),
        why="the reader has to see the money that is owed",
    ),
    # ---------------------------------------------------------------- D12
    # The credibility threshold is read in three places: the status,
    # the severity and the wording of the reason. Removing only one of
    # them leaves the rule working through the other two, so the
    # defect has to be put back in all three to be a defect at all.
    #
    # The status branch is the hardest to tell apart, because the
    # ordinary revaluation branch ends in the same status. What
    # separates them is the severity: past the credibility threshold
    # the declaration cannot be used and the exposure is critical,
    # while an ordinary revaluation is high or medium.
    Revert(
        name="D12: the credibility threshold is never applied",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    if revaluation_ratio >= policy.credibility_threshold:\n"
            "        # The authority has valued the goods so far above the declared\n"
            "        # price that the declaration cannot be used at all.\n"
            "        return Status.REVALUED\n"
        ),
        new="",
        why="a declared price the authority will not accept is a critical problem",
    ).also(
        (
            "        if revaluation_ratio >= policy.credibility_threshold:\n"
            "            # The declared price cannot be used at all. The paperwork\n"
            "            # has to be sorted out before the goods move.\n"
            "            return Severity.CRITICAL\n"
        ),
        "",
    ).also(
        (
            "        if revaluation_ratio >= policy.credibility_threshold:\n"
            "            return (\n"
            "                f\"the authority has valued the goods at {fair_value:,.2f}\"\n"
            "                f\" against a customs value of {customs_value:,.2f}, which is\"\n"
            "                f\" {revaluation_ratio:.2f} times it, so the declared price cannot\"\n"
            "                f\" be used\"\n"
            "            )\n"
        ),
        "",
    ),
    # ---------------------------------------------------------------- D13
    Revert(
        name="D13: the report drops the adjustments line",
        path=SRC / "cvl" / "report.py",
        old=(
            "    if exposure.adjustments:\n"
            "        lines.append(\n"
            "            f\"    {'the authority adds':<26}\"\n"
            "            f\" {money(exposure.adjustments):>16}\"\n"
            "        )\n"
        ),
        new="",
        why="a reader who cannot see the adjustments cannot check the customs value",
    ),
    # ---------------------------------------------------------------- D14
    Revert(
        name="D14: the report drops the method",
        path=SRC / "cvl" / "report.py",
        old=(
            "    lines.append(f\"    {'method used':<26} {exposure.method.value}\")\n"
        ),
        new="",
        why="a value arrived at by the deductive method is a different claim",
    ),
    # ---------------------------------------------------------------- D15
    Revert(
        name="D15: the report drops the note that the buyer and seller are related",
        path=SRC / "cvl" / "report.py",
        old=(
            "    if valuation.related_party:\n"
            "        lines.append(f\"    {'seller and buyer':<26} related\")\n"
        ),
        new="",
        why="the reader has to know why the price is being tested",
    ),
    # ---------------------------------------------------------------- D16
    Revert(
        name="D16: the under-paid action says nothing to do",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    if status is Status.UNDER_PAID:\n"
            "        return (\n"
            "            f\"set aside {shortfall:,.2f} for the duty on the customs value that\"\n"
            "            f\" has not been paid\"\n"
            "        )\n"
        ),
        new="",
        why="an unpaid duty has to be set aside",
    ),
    # ---------------------------------------------------------------- D17
    Revert(
        name="D17: the book sorts by shortfall instead of by severity",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    exposures.sort(\n"
            "        key=lambda e: (severity_order[e.severity], -e.shortfall,"
            " e.valuation.valuation_id)\n"
            "    )\n"
        ),
        new=(
            "    exposures.sort(\n"
            "        key=lambda e: (-e.shortfall, severity_order[e.severity],"
            " e.valuation.valuation_id)\n"
            "    )\n"
        ),
        why="the reader works down the list from the worst problem",
    ),
    # ---------------------------------------------------------------- D18
    # The switch has to reach the guard that decides whether the
    # related-party price is taken on trust. Put the defect back by
    # making the guard ignore the switch, so a business that has
    # switched the scrutiny off is still told its price is a problem.
    Revert(
        name="D18: the related-party scrutiny switch is ignored",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    if not (valuation.related_party and policy.related_party_scrutiny):\n"
        ),
        new=(
            "    if not (valuation.related_party or policy.related_party_scrutiny):\n"
        ),
        why="a business that is never asked should not be told it has a problem",
    ),
    # ---------------------------------------------------------------- D19
    # There is no deposit in a customs valuation. Calling the duty
    # already paid a deposit tells the reader the money is held
    # somewhere and will come back.
    #
    # The word appears in three places: the reason for a shipment with
    # adjustments, the reason for one without, and the legend that
    # explains what each status means. All three have to go back, or
    # the rule is only half broken.
    Revert(
        name="D19: the duty already paid is called a deposit",
        path=SRC / "cvl" / "engine.py",
        old=(
            "            f\" {customs_value:,.2f}, and the {valuation.duty_paid:,.2f} of duty\"\n"
            "            f\" already paid covers the {duty_at_declared:,.2f} duty on it\"\n"
        ),
        new=(
            "            f\" {customs_value:,.2f}, and the deposit of\"\n"
            "            f\" {valuation.duty_paid:,.2f}\"\n"
            "            f\" covers the {duty_at_declared:,.2f} duty on it\"\n"
        ),
        why="there is no deposit in a customs valuation",
    ).also(
        (
            "        f\" {valuation.duty_paid:,.2f} of duty already paid covers the\"\n"
            "        f\" {duty_at_declared:,.2f} duty on it\"\n"
        ),
        (
            "        f\" the deposit of {valuation.duty_paid:,.2f} covers the\"\n"
            "        f\" {duty_at_declared:,.2f} duty on it\"\n"
        ),
    ).also_in(
        SRC / "cvl" / "report.py",
        (
            "        \"the declared price is accepted and the duty on it has been paid\",\n"
        ),
        (
            "        \"the declared price is accepted and the deposit covers the duty\",\n"
        ),
    ),
    # ---------------------------------------------------------------- D20
    # A part-paid duty is still owed, so the reason cannot say the
    # money already paid covers the duty. Put the defect back by
    # routing every shipment down the paid-and-covered wording, so a
    # part-paid duty is described as though it were settled.
    Revert(
        name="D20: the reason claims the money covers a duty it does not",
        path=SRC / "cvl" / "engine.py",
        old=(
            "    if status is Status.UNDER_PAID:\n"
            "        return (\n"
            "            f\"the {declared_value:,.2f} declared price is the customs value and\"\n"
            "            f\" the {duty_at_declared:,.2f} duty on it has not been paid, so\"\n"
            "            f\" {shortfall:,.2f} is still owed\"\n"
            "        )\n"
        ),
        new="",
        why="the reason has to agree with the figures",
    ),
    # ---------------------------------------------------------------- D21
    # The cover threshold decides how serious a shortfall is, not
    # whether there is one.
    Revert(
        name="D21: money owed is filed as clear",
        path=SRC / "cvl" / "engine.py",
        old=(
            "        if shortfall > 0:\n"
            "            # The valuation is accepted, but the duty on it has not\n"
        ),
        new=(
            "        if cover < policy.cover_threshold and shortfall > 0:\n"
            "            # The valuation is accepted, but the duty on it has not\n"
        ),
        why="money owed cannot be filed as nothing to do",
    ),
]


def run_tests(root: Path) -> tuple[bool, str]:
    """Run the suite in a copy of the project. Returns (passed, output)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(root / "tests"), "-p", "no:cacheprovider",
         "--no-header", "-x", "-q"],
        capture_output=True,
        text=True,
        cwd=str(root),
    )
    return result.returncode == 0, result.stdout + result.stderr


def _summary(output: str) -> str:
    """The line that says how the suite failed.

    The last line pytest prints is a count, which does not say which
    test noticed. The line with the FAILED marker does.
    """
    for line in output.splitlines():
        if line.startswith("FAILED ") or line.startswith("ERROR "):
            return line.strip()
    for line in reversed(output.splitlines()):
        if line.strip():
            return line.strip()
    return "the suite failed"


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


def apply(revert: Revert, root: Path) -> bool:
    """Put the broken behaviour back. Returns whether it applied."""
    path = root / revert.path.relative_to(ROOT)
    if not path.exists():
        return False
    text = path.read_text()
    if text.count(revert.old) != 1:
        return False
    text = text.replace(revert.old, revert.new)
    for old, new in revert.extra_edits:
        if text.count(old) != 1:
            return False
        text = text.replace(old, new)
    path.write_text(text)

    for other_path, old, new in revert.other_file_edits:
        target = root / other_path.relative_to(ROOT)
        if not target.exists():
            return False
        other_text = target.read_text()
        if other_text.count(old) != 1:
            return False
        target.write_text(other_text.replace(old, new))
    return True


def main() -> int:
    """Revert each defect in turn and insist the suite notices."""
    failures: list[tuple[str, str]] = []
    unguarded: list[str] = []

    print("Checking that every defect is guarded by a test...")
    print()

    for revert in REVERTS:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cvl"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("__pycache__"))
            if not apply(revert, root):
                unguarded.append(f"{revert.name} -- the revert did not apply")
                print(f"  UNGUARDED  {revert.name}")
                print("              the revert did not apply to the source")
                continue
            passed, output = run_tests(root)
            if passed:
                unguarded.append(f"{revert.name} -- the suite still passed")
                print(f"  UNGUARDED  {revert.name}")
                print("              the suite still passed with the defect put back")
            elif not _noticed(output):
                unguarded.append(f"{revert.name} -- the suite broke rather than failed")
                print(f"  UNGUARDED  {revert.name}")
                print("              the suite broke instead of a test failing")
                print(f"              {_summary(output)}")
            else:
                print(f"  guarded    {revert.name}")
                print(f"              {_summary(output)}")

    print()
    if unguarded:
        print(f"{len(unguarded)} of {len(REVERTS)} defects are NOT guarded:")
        for item in unguarded:
            print(f"  - {item}")
        return 1

    print(f"All {len(REVERTS)} defects are guarded. Every test fails when its defect is put back.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
