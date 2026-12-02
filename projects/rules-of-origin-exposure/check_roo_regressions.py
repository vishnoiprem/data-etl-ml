#!/usr/bin/env python3
"""Prove that the roo tests actually guard the defects they were written for.

Each check below reverts one defect -- puts the broken behaviour back
into the source, runs the test suite, and insists that the suite
FAILS. A check that passes means the defect is unguarded: either the
test does not exercise the rule, or it exercises it too weakly to see
the difference.

The build is not finished until every check here fails for the right
reason.

    python3 check_roo_regressions.py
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
        name="D1: a wholly-obtained rule that is not met does not say why",
        path=SRC / "roo" / "engine.py",
        old=(
            "        if rule is not None and rule.kind is RuleKind.WHOLLY_OBTAINED:\n"
            "            # The rule needs the goods to be the product of the country\n"
            "            # outright. Saying the value share fell short is enough to\n"
            "            # show the rule was not met, and the reader can see what\n"
            "            # would have to change.\n"
            "            return (\n"
            '                f"the goods have to be the product of {shipment.claimed_origin}"\n'
            '                f" outright, and only"\n'
            '                f" {shipment.domestic_value_share * 100:.1f}% of the value was"\n'
            '                f" added there, so the {shipment.claimed_origin} origin claim"\n'
            '                f" is not met and the {duty_at_risk:,.2f} preference is at stake"\n'
            "            )\n"
        ),
        new="",
        why="the reader cannot tell what failed without the rule's own words",
    ),
    # ---------------------------------------------------------------- D2
    Revert(
        name="D2: a shipment where nothing was claimed is reported as having money at stake",
        path=SRC / "roo" / "engine.py",
        old=(
            "    elif status is Status.UNKNOWN:\n"
            "        # There is no claim in question: either nothing was claimed,\n"
            "        # or there was no rule to claim under. Nothing is at stake.\n"
            "        duty_at_risk = 0.0\n"
        ),
        new=(
            "    elif status is Status.UNKNOWN:\n"
            "        # There is no claim in question: either nothing was claimed,\n"
            "        # or there was no rule to claim under. Nothing is at stake.\n"
            "        duty_at_risk = max(0.0, duty_saved)\n"
        ),
        why="a shipment where nothing was claimed is owed nothing",
    ).also(
        # The at-stake figure is fed from the preference worth, so a
        # revert that leaves the preference worth alone is masked by
        # it: the preference worth is already zero on a shipment where
        # nothing was claimed, and zero is what the at-stake figure
        # would be. Both halves have to go back for the defect to be
        # visible.
        old=(
            "    if rule is not None and shipment.claim_made:\n"
            "        duty_saved = duty_at_standard - duty_at_preferential\n"
            "    else:\n"
            "        duty_saved = 0.0\n"
        ),
        new=(
            "    duty_saved = duty_at_standard - duty_at_preferential\n"
        ),
    ),
    # ---------------------------------------------------------------- D3
    Revert(
        name="D3: a qualified claim is reported as having money at stake",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if status is Status.QUALIFIED:\n"
            "        # A claim that holds is not at stake. The preference is\n"
            "        # secured and the money is not in question. Reporting\n"
            "        # 288,000.00 \"at stake\" on a shipment that qualifies is a bill\n"
            "        # the reader budgets for that is never going to arrive.\n"
            "        duty_at_risk = 0.0\n"
            "    elif status is Status.UNKNOWN:\n"
        ),
        new=(
            "    if status is Status.UNKNOWN:\n"
        ),
        why="a preference that holds is secured and the money is not in question",
    ),
    # ---------------------------------------------------------------- D4
    Revert(
        name="D4: the preference is reported as worth something where none was claimed",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if rule is not None and shipment.claim_made:\n"
            "        duty_saved = duty_at_standard - duty_at_preferential\n"
            "    else:\n"
            "        duty_saved = 0.0\n"
        ),
        new=(
            "    duty_saved = duty_at_standard - duty_at_preferential\n"
        ),
        why="a preference that was never claimed is worth nothing",
    ),
    # ---------------------------------------------------------------- D5
    Revert(
        name="D5: a shipment where nothing was claimed is sent looking for a rule",
        path=SRC / "roo" / "engine.py",
        old=(
            "        if not shipment.claim_made:\n"
            "            # The shipment was declared at the standard rate. The\n"
            "            # reader is not looking for a rule that was never needed.\n"
            "            return (\n"
            '                "no preferential origin claim was made on this shipment, so"\n'
            '                " there is nothing at stake"\n'
            "            )\n"
        ),
        new="",
        why="the reason has to say what actually happened",
    ),
    # ---------------------------------------------------------------- D6
    Revert(
        name="D6: the tariff-change rule can never be met",
        path=SRC / "roo" / "engine.py",
        old=(
            "        return (\n"
            "            shipment.tariff_code == rule.required_tariff_code\n"
            "            and shipment.origin_tariff_code != rule.required_tariff_code\n"
            "        )\n"
        ),
        new=(
            "        return shipment.origin_tariff_code == rule.required_tariff_code\n"
        ),
        why="the rule names the heading the goods must end up in",
    ),
    # ---------------------------------------------------------------- D7
    Revert(
        name="D7: the direct-transport rule is met whatever the policy says",
        path=SRC / "roo" / "engine.py",
        old=(
            "        if not policy.direct_transport_required:\n"
            "            return True\n"
            "        return _came_straight_through(shipment)\n"
        ),
        new=(
            "        return _came_straight_through(shipment)\n"
        ),
        why="a business that has turned the condition off has not left a"
        " rule behind that can never be met",
    ),
    # ---------------------------------------------------------------- D8
    Revert(
        name="D8: the de minimis is a setting that does nothing",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if policy.de_minimis_value > 0 and shipment.value < policy.de_minimis_value:\n"
            "        # Below the de minimis no duty is collected at all, so there is\n"
            "        # no duty to be short of and no preference to lose. This is a\n"
            "        # rule about whether the exposure exists, not about how serious\n"
            "        # it is: the money is not at stake on a shipment that carries\n"
            "        # no duty in the first place.\n"
            "        return Status.UNKNOWN\n"
        ),
        new="",
        why="below the de minimis no duty is collected at all",
    ),
    # ---------------------------------------------------------------- D9
    Revert(
        name="D9: the business's own tolerance is a setting that does nothing",
        path=SRC / "roo" / "engine.py",
        old=(
            "        threshold = max(rule.domestic_value_share, policy.domestic_value_tolerance)\n"
            "        return shipment.domestic_value_share >= threshold\n"
        ),
        new=(
            "        return shipment.domestic_value_share >= rule.domestic_value_share\n"
        ),
        why="the stricter of the two measures is the one that applies",
    ),
    # ---------------------------------------------------------------- D10
    Revert(
        name="D10: the reason quotes the rule's threshold when the business's is binding",
        path=SRC / "roo" / "engine.py",
        old=(
            "            if threshold > rule.domestic_value_share:\n"
            "                return (\n"
            '                    f"only {shipment.domestic_value_share * 100:.1f}% of the value"\n'
            '                    f" was added in {shipment.claimed_origin} and the"\n'
            '                    f" {threshold * 100:.1f}% tolerance this business applies is"\n'
            '                    f" higher than the {rule.domestic_value_share * 100:.1f}% the"\n'
            '                    f" rule needs, so the {shipment.claimed_origin} origin claim"\n'
            '                    f" is not met and the {duty_at_risk:,.2f} preference is at"\n'
            '                    f" stake"\n'
            "                )\n"
        ),
        new="",
        why="the reader is told the threshold that was applied",
    ),
    # ---------------------------------------------------------------- D11
    Revert(
        name="D11: a claim made after the agreement expired is not at risk",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if not _agreement_in_force(shipment.agreement, shipment):\n"
            "        # The preference was gone by the time the claim was made.\n"
            "        return Status.AT_RISK\n"
        ),
        new="",
        why="the preference was gone by the time the claim was made",
    ),
    # ---------------------------------------------------------------- D12
    Revert(
        name="D12: a claim made after the rule expired is not at risk",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if not _rule_in_force(rule, shipment):\n"
            "        return Status.AT_RISK\n"
        ),
        new="",
        why="the rule has to have been in force when the claim was made",
    ),
    # ---------------------------------------------------------------- D13
    Revert(
        name="D13: the goods do not have to come straight through",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if policy.direct_transport_required and not _came_straight_through(shipment):\n"
            "        # The goods did not come straight through. This is a condition\n"
            "        # of the preference, and it is not met whatever the rule says.\n"
            "        return Status.AT_RISK\n"
        ),
        new="",
        why="coming straight through is a condition of the preference",
    ),
    # ---------------------------------------------------------------- D14
    Revert(
        name="D14: missing evidence is filed as a claim that holds",
        path=SRC / "roo" / "engine.py",
        old=(
            "    if not shipment.evidence_on_file:\n"
            "        # The rule is met on the facts, but the evidence that supports\n"
            "        # it is not on file. The claim cannot be defended without it.\n"
            "        return Status.EVIDENCE_MISSING\n"
        ),
        new="",
        why="the evidence is a separate thing from the facts",
    ),
    # ---------------------------------------------------------------- D15
    Revert(
        name="D15: the goods are not required to have changed heading at all",
        path=SRC / "roo" / "engine.py",
        old=(
            "        if shipment.origin_tariff_code == \"\":\n"
            "            # The heading the goods came from has not been supplied.\n"
            "            # An unknown is not a yes.\n"
            "            return False\n"
        ),
        new="",
        why="an unknown is not a yes",
    ),
    # ---------------------------------------------------------------- D16
    Revert(
        name="D16: the book is not ordered by severity",
        path=SRC / "roo" / "engine.py",
        old=(
            "    exposures.sort(\n"
            "        key=lambda e: (\n"
            "            SEVERITY_ORDER[e.severity],\n"
            "            -e.duty_at_risk,\n"
            "            e.shipment.shipment_id,\n"
            "        )\n"
            "    )\n"
        ),
        new=(
            "    exposures.sort(\n"
            "        key=lambda e: (\n"
            "            -e.duty_at_risk,\n"
            "            e.shipment.shipment_id,\n"
            "        )\n"
            "    )\n"
        ),
        why="the kind of problem comes before the size of it",
    ),
    # ---------------------------------------------------------------- D17
    Revert(
        name="D17: the money at stake is not summed across the book",
        path=SRC / "roo" / "engine.py",
        old=(
            "        return sum(e.duty_at_risk for e in self.exposures)\n"
        ),
        new=(
            "        return max((e.duty_at_risk for e in self.exposures), default=0.0)\n"
        ),
        why="the headline has to be the sum the reader can add up",
    ),
    # ---------------------------------------------------------------- D18
    Revert(
        name="D18: a low exposure is still listed as a problem",
        path=SRC / "roo" / "engine.py",
        old=(
            "            e for e in self.exposures"
            " if e.severity not in (Severity.NONE, Severity.LOW)\n"
        ),
        new=(
            "            e for e in self.exposures if e.severity is not Severity.NONE\n"
        ),
        why="the threshold decides what is worth acting on",
    ),
    # ---------------------------------------------------------------- D19
    Revert(
        name="D19: the report does not show the duty already paid",
        path=SRC / "roo" / "report.py",
        old=(
            "    lines.append(\n"
            "        f\"    {'duty already paid':<26}\"\n"
            "        f\" {money(shipment.duty_paid):>16}\"\n"
            "    )\n"
        ),
        new="",
        why="the duty paid is one of the three different duties",
    ),
    # ---------------------------------------------------------------- D20
    Revert(
        name="D20: the report does not name the rule that was applied",
        path=SRC / "roo" / "report.py",
        old=(
            "    if rule is not None:\n"
            "        lines.append(f\"    {'rule applied':<26} {rule.rule_id}\")\n"
            "        lines.append(f\"    {'what the rule needs':<26} {rule.kind.value}\")\n"
        ),
        new="",
        why="a claim that failed a value tolerance is a different problem"
        " from one that failed because the goods went through another country",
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
            root = Path(tmp) / "roo"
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
