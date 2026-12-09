#!/usr/bin/env python3
"""check_regressions.py -- prove that every defect found while building
this tool is guarded by a test.

The rule this file enforces is simple and it is the house rule: a
defect that is not caught by a test is a defect that comes back. So
each entry below names a defect, describes how to reintroduce it, and
names the **one** test that must fail when the defect is back.

The check works by copying the project to a temporary directory,
applying the defect, running the named test, and requiring that the
test reports a failure. A collection error does not count: a suite
that breaks is not a suite that noticed.

Each revert names exactly one test run. Two reverts that touch the
same number cannot mask each other that way.

Run it with:

    python3 check_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE


@dataclass(frozen=True)
class Revert:
    """One defect, and how to put it back."""

    #: What the defect was.
    name: str

    #: The file to change, relative to the project root.
    file: str

    #: The text that must be present for the revert to apply.
    old: str

    #: The text that replaces it -- the defect.
    new: str

    #: The one test that must fail when the defect is back.
    caught_by: str

    #: Other places in the same file with the same change.
    also: tuple[str, ...] = ()

    #: Other files with the same change.
    also_in: tuple[tuple[str, str, str], ...] = ()


REVERTS: tuple[Revert, ...] = (
    # ------------------------------------------------------------------
    # The wrong weight
    # ------------------------------------------------------------------
    Revert(
        name="X01 -- freight was charged on the actual weight instead of "
             "the chargeable weight",
        file="src/indialanded/engine.py",
        old="    return max(actual, volumetric)\n",
        new="    return actual\n",
        caught_by="tests/test_engine.py::TestTheChargeableWeight::"
                  "test_a_light_thing_in_a_big_box_is_a_heavy_thing",
    ),
    Revert(
        name="X02 -- the volumetric weight was computed on one unit "
             "instead of the whole shipment",
        file="src/indialanded/engine.py",
        old=(
            "    volume_cm3 = length_cm * width_cm * height_cm * units\n"
            "    return volume_cm3 / VOLUMETRIC_DIVISOR\n"
        ),
        new=(
            "    volume_cm3 = length_cm * width_cm * height_cm\n"
            "    return volume_cm3 / VOLUMETRIC_DIVISOR\n"
        ),
        caught_by="tests/test_engine.py::TestTheChargeableWeight::"
                  "test_the_volumetric_weight_is_for_the_whole_shipment_not_one_unit",
    ),
    Revert(
        name="X03 -- the shipment volume was not multiplied by the units",
        file="src/indialanded/engine.py",
        old=(
            "    return (length_cm * width_cm * height_cm * units) / 1_000_000.0\n"
        ),
        new="    return (length_cm * width_cm * height_cm) / 1_000_000.0\n",
        caught_by="tests/test_engine.py::TestTheChargeableWeight::"
                  "test_the_shipment_volume_is_in_cubic_metres",
    ),
    # ------------------------------------------------------------------
    # The wrong base
    # ------------------------------------------------------------------
    Revert(
        name="X04 -- duty was charged on the landed cost instead of the "
             "CIF value",
        file="src/indialanded/engine.py",
        old=(
            "    cif = cif_usd(plan, freight)\n"
            "    duty_total = plan.duty.duty_on(cif)\n"
        ),
        new=(
            "    cif = cif_usd(plan, freight)\n"
            "    landed_for_duty = cif + plan.quantity * tier.unit_usd\n"
            "    duty_total = plan.duty.duty_on(landed_for_duty)\n"
        ),
        caught_by="tests/test_engine.py::TestTheDutyBase::"
                  "test_duty_is_charged_on_the_cif_and_not_on_the_landed_cost",
    ),
    Revert(
        name="X05 -- the social welfare surcharge was charged on the CIF "
             "instead of on the basic duty",
        file="src/indialanded/model.py",
        old="        sws = bcd * self.sws_pct_of_bcd\n",
        new="        sws = cif_usd * self.sws_pct_of_bcd\n",
        caught_by="tests/test_engine.py::TestTheDutyBase::"
                  "test_the_sws_is_a_share_of_the_bcd_and_not_of_the_cif",
    ),
    Revert(
        name="X06 -- the additional import duty was left out of the duty",
        file="src/indialanded/model.py",
        old="        aidc = cif_usd * self.aidc_pct\n",
        new="        aidc = 0.0\n",
        caught_by="tests/test_engine.py::TestTheDutyBase::"
                  "test_the_aidc_is_added_when_it_is_not_nil",
    ),
    Revert(
        name="X07 -- the igst was charged on the cif alone instead of on "
             "the cif plus the duty",
        file="src/indialanded/model.py",
        old="        assessable = cif_usd + self.duty_on(cif_usd)\n",
        new="        assessable = cif_usd\n",
        caught_by="tests/test_engine.py::TestTheDutyBase::"
                  "test_the_igst_is_charged_on_the_cif_plus_the_duty",
    ),
    # ------------------------------------------------------------------
    # The wrong tax
    # ------------------------------------------------------------------
    Revert(
        name="X08 -- the creditable igst was put into the landed cost",
        file="src/indialanded/engine.py",
        old=(
            "    landed = unit_price + freight_per_unit + duty_per_unit\n"
        ),
        new=(
            "    landed = unit_price + freight_per_unit + duty_per_unit + igst_per_unit\n"
        ),
        caught_by="tests/test_engine.py::TestTheIgst::"
                  "test_igst_is_not_in_the_landed_cost_when_it_is_creditable",
    ),
    Revert(
        name="X09 -- the cash the order needs was not reported net of the "
             "creditable igst",
        file="src/indialanded/engine.py",
        old="    cash_net = cash - igst_total\n",
        new="    cash_net = cash\n",
        caught_by="tests/test_engine.py::TestTheIgst::"
                  "test_the_cash_the_order_needs_is_reported_net_of_the_igst",
    ),
    Revert(
        name="X10 -- an importer who cannot claim the igst was not charged "
             "for it",
        file="src/indialanded/engine.py",
        old=(
            "    landed_with_igst = landed + (igst_per_unit if not plan.gst_registered else 0.0)\n"
        ),
        new="    landed_with_igst = landed\n",
        caught_by="tests/test_engine.py::TestTheIgst::"
                  "test_igst_is_in_the_landed_cost_when_it_cannot_be_claimed",
    ),
    # ------------------------------------------------------------------
    # The wrong price
    # ------------------------------------------------------------------
    Revert(
        name="X11 -- the order was priced at the supplier's most expensive "
             "tier instead of the one it qualified for",
        file="src/indialanded/model.py",
        old="        return max(usable, key=lambda t: t.min_qty)\n",
        new="        return min(usable, key=lambda t: t.min_qty)\n",
        caught_by="tests/test_engine.py::TestThePriceLadder::"
                  "test_the_tier_you_qualify_for_is_the_cheapest_one_you_can_get",
    ),
    Revert(
        name="X12 -- an order below the supplier's minimum was priced as "
             "though it could be bought",
        file="src/indialanded/model.py",
        old=(
            "        usable = [t for t in self.tiers if qty >= t.min_qty]\n"
            "        if not usable:\n"
        ),
        new=(
            "        usable = list(self.tiers)\n"
            "        if not usable:\n"
        ),
        caught_by="tests/test_engine.py::TestThePriceLadder::"
                  "test_an_order_below_the_supplier_minimum_cannot_be_priced",
    ),
    Revert(
        name="X13 -- the marketplace's fee was left out of the margin",
        file="src/indialanded/model.py",
        old="        return self.price_usd - self.fee_usd\n",
        new="        return self.price_usd\n",
        caught_by="tests/test_engine.py::TestThePriceLadder::"
                  "test_the_platform_fee_is_taken_off_the_selling_price",
    ),
    # ------------------------------------------------------------------
    # The wrong size
    # ------------------------------------------------------------------
    Revert(
        name="X14 -- the break-even search returned a quantity that does "
             "not actually work",
        file="src/indialanded/engine.py",
        old=(
            "        if candidate >= plan.offer.moq and _works(candidate):\n"
            "            qty = candidate\n"
        ),
        new=(
            "        if candidate >= plan.offer.moq:\n"
            "            qty = candidate\n"
        ),
        caught_by="tests/test_engine.py::TestTheOrderSize::"
                  "test_the_break_even_quantity_is_the_smallest_one_that_works",
    ),
    Revert(
        name="X15 -- a product that never works was given a break-even "
             "quantity anyway",
        file="src/indialanded/engine.py",
        old=(
            "        while qty <= ceiling:\n"
            "            if _works(qty):\n"
            "                break\n"
            "            qty *= 2\n"
            "        else:\n"
            "            return None\n"
        ),
        new=(
            "        while qty <= ceiling:\n"
            "            if _works(qty):\n"
            "                break\n"
            "            qty *= 2\n"
        ),
        caught_by="tests/test_engine.py::TestTheOrderSize::"
                  "test_a_product_that_never_works_has_no_break_even_quantity",
    ),
    Revert(
        name="X16 -- the cash ceiling was not applied to the break-even "
             "quantity",
        file="src/indialanded/engine.py",
        old=(
            "        return economics.first_order_cash_net_of_igst_usd <= max_cash_usd\n"
        ),
        new="        return True\n",
        caught_by="tests/test_engine.py::TestTheOrderSize::"
                  "test_the_cash_ceiling_is_respected_by_the_break_even_quantity",
    ),
    Revert(
        name="X17 -- the quantities below the supplier's minimum were "
             "priced instead of skipped",
        file="src/indialanded/engine.py",
        old=(
            "        if qty < plan.offer.moq:\n"
            "            continue\n"
        ),
        new="",
        caught_by="tests/test_engine.py::TestTheOrderSize::"
                  "test_quantities_below_the_minimum_are_skipped_not_priced",
    ),
    # ------------------------------------------------------------------
    # The wrong advice
    # ------------------------------------------------------------------
    Revert(
        name="X18 -- the verdict was taken against the wrong order size",
        file="scripts/run_demo.py",
        old=(
            "        summary_rows.append((plan.product, shown, verdict_for(shown, shown_plan)))\n"
        ),
        new=(
            "        summary_rows.append((plan.product, shown, verdict_for(shown, plan)))\n"
        ),
        caught_by="tests/test_demo.py::TestTheDemo::"
                  "test_the_demo_says_the_same_thing_in_both_places",
    ),
    Revert(
        name="X19 -- the contested duty rate was blamed for an order that "
             "had already failed on the margin",
        file="src/indialanded/engine.py",
        old=(
            "        if (\n"
            "            worst_margin is not None\n"
            "            and worst_margin < min_margin_pct\n"
            "            and economics.margin_pct >= min_margin_pct\n"
            "        ):\n"
        ),
        new=(
            "        if (\n"
            "            worst_margin is not None\n"
            "            and worst_margin < min_margin_pct\n"
            "        ):\n"
        ),
        caught_by="tests/test_engine.py::TestTheDutyUncertainty::"
                  "test_a_contested_rate_is_not_reported_twice",
    ),
    Revert(
        name="X20 -- the contested duty range was reported from high to low",
        file="src/indialanded/engine.py",
        old=(
            "        low_rate, high_rate = sorted((duty.bcd_pct, duty.contested_bcd_pct))\n"
        ),
        new=(
            "        low_rate, high_rate = duty.bcd_pct, duty.contested_bcd_pct\n"
        ),
        caught_by="tests/test_engine.py::TestTheDutyUncertainty::"
                  "test_the_duty_range_runs_from_low_to_high_whatever_the_order",
    ),
    Revert(
        name="X21 -- the air freight was not floored at the carrier's "
             "minimum chargeable weight",
        file="src/indialanded/engine.py",
        old="    billable = max(chargeable_kg, lane.min_chargeable_kg)\n",
        new="    billable = chargeable_kg\n",
        caught_by="tests/test_engine.py::TestTheFreightBill::"
                  "test_air_freight_is_floored_at_the_minimum_chargeable_weight",
    ),
    Revert(
        name="X22 -- the sea shipment's fixed charges were left out",
        file="src/indialanded/engine.py",
        old=(
            "    volume_charge = cbm * lane.rate_usd\n"
            "    return round(volume_charge + lane.fixed_shipment_usd, 2)\n"
        ),
        new=(
            "    volume_charge = cbm * lane.rate_usd\n"
            "    return round(volume_charge, 2)\n"
        ),
        caught_by="tests/test_engine.py::TestTheFreightBill::"
                  "test_sea_carries_the_fixed_charges_a_small_order_cannot_avoid",
    ),
)


def apply_revert(root: Path, revert: Revert) -> None:
    """Put the defect back in the copied project."""
    target = root / revert.file
    text = target.read_text()
    count = text.count(revert.old)
    if count != 1:
        raise SystemExit(
            f"{revert.name}: the anchor appears {count} times in "
            f"{revert.file}, expected exactly 1 -- the revert would not "
            f"be a clean change"
        )
    text = text.replace(revert.old, revert.new, 1)
    target.write_text(text)

    for extra in revert.also:
        if extra.count(revert.old) != 1:
            raise SystemExit(
                f"{revert.name}: the `also` anchor appears "
                f"{extra.count(revert.old)} times, expected exactly 1"
            )
        text = text.replace(revert.old, revert.new, 1)
        target.write_text(text)

    for rel_path, old, new in revert.also_in:
        other = root / rel_path
        other_text = other.read_text()
        if other_text.count(old) != 1:
            raise SystemExit(
                f"{revert.name}: the anchor in {rel_path} appears "
                f"{other_text.count(old)} times, expected exactly 1"
            )
        other.write_text(other_text.replace(old, new, 1))


def run_test(root: Path, test_id: str) -> tuple[bool, str]:
    """Run the named test and report whether it failed.

    A failure is ``FAILED`` in the summary. A collection *error* is not
    a pass and not a failure either -- it means the suite broke, which
    is a different thing from the suite noticing.
    """
    result = subprocess.run(
        [sys.executable, "-m", "pytest", test_id, "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr
    failed = "FAILED " in output or " failed" in output.splitlines()[-1] if output else False
    if "error" in output.lower() and "FAILED" not in output:
        # A collection error -- the suite could not even run.
        if "ERROR" in output:
            return False, output
    return failed, output


def main() -> int:
    print("=" * 74)
    print("REGRESSION CHECK -- every defect found while building this is "
          "guarded by a test")
    print("=" * 74)
    print()

    failures: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(
            PROJECT,
            root,
            ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache"
            ),
        )

        for revert in REVERTS:
            # Fresh copy each time, so reverts cannot build on each other.
            shutil.rmtree(root)
            shutil.copytree(
                PROJECT,
                root,
                ignore=shutil.ignore_patterns(
                    "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache"
                ),
            )
            try:
                apply_revert(root, revert)
            except SystemExit as exc:
                failures.append(f"{revert.name}: {exc}")
                print(f"  BROKEN  {revert.name}")
                print(f"          {exc}")
                continue

            caught, output = run_test(root, revert.caught_by)
            if caught:
                print(f"  guarded  {revert.name}")
            else:
                failures.append(
                    f"{revert.name}: the test {revert.caught_by} did not fail "
                    f"when the defect was put back"
                )
                print(f"  NOT CAUGHT  {revert.name}")
                print(f"          {revert.caught_by} passed with the defect "
                      f"put back -- the test does not guard this")
                for line in output.splitlines()[-12:]:
                    print(f"          {line}")

    print()
    print("=" * 74)
    if failures:
        print(f"{len(failures)} of {len(REVERTS)} defects are NOT guarded")
        for failure in failures:
            print(f"  - {failure}")
        print("=" * 74)
        return 1

    print(f"every defect found while building this is guarded by a test "
          f"({len(REVERTS)} of {len(REVERTS)})")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
