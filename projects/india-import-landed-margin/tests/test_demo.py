"""The demo, tested.

The demo is where the tool's advice is put together, and the advice
can be wrong in ways the engine's own tests do not catch -- most
notably when the verdict is taken against a different order size from
the one the numbers are printed next to.

These tests run the demo's own functions rather than its output, so
they say what is wrong rather than merely that something changed.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parent / "scripts"))

import run_demo  # noqa: E402

from indialanded import assess, break_even_quantity, verdict_for  # noqa: E402


class TestTheDemoFixtures:
    def test_the_demo_has_two_products(self):
        assert len(run_demo.build_plans()) == 2

    def test_every_number_in_the_demo_carries_a_source(self):
        """A price with no source is a guess, and the whole point of
        this tool is that the numbers are auditable."""
        for plan in run_demo.build_plans():
            assert plan.offer.source, plan.product
            assert plan.selling.source, plan.product
            assert plan.lane.source, plan.product
            assert plan.duty.source, plan.product
            for tier in plan.offer.tiers:
                assert tier.source, f"{plan.product} tier {tier.tier}"

    def test_the_demo_does_not_read_the_clock(self):
        """The rates are good for the date they were quoted on, and
        the tool must not quietly change under the reader."""
        source = (HERE.parent / "scripts" / "run_demo.py").read_text()
        for forbidden in ("date.today()", "datetime.now(", "utcnow"):
            assert forbidden not in source, forbidden

    def test_the_two_products_are_the_ones_that_were_researched(self):
        products = {p.product for p in run_demo.build_plans()}
        assert products == {
            "lymphatic contour face brush",
            "bamboo pet slicker brush",
        }


class TestTheDemo:
    def test_the_summary_verdict_is_judged_against_the_shown_order_size(self):
        """The summary prints the numbers for the order size that is
        on the table, and the verdict has to be taken against that
        same order size.

        Judging a 723-unit order by the rules of the 100-unit one
        reports "do not order it" next to "order 723 units".
        """
        for plan in run_demo.build_plans():
            be = break_even_quantity(plan)
            if be is None:
                continue
            shown_plan = run_demo._swap_quantity(plan, be)
            shown = assess(shown_plan)
            verdict = verdict_for(shown, shown_plan)
            assert verdict.go, (
                f"{plan.product}: the summary shows {be} units with a "
                f"{shown.margin_pct*100:.1f}% margin but the verdict says "
                f"{verdict.label} -- the two disagree"
            )

    def test_the_demo_says_the_same_thing_in_both_places(self):
        """The demo prints a verdict in each block and a verdict in the
        summary. They have to agree, or the reader is told to order
        something and do not order it at the same time.

        This is the check that fails when the summary takes its
        verdict against the fixture's order size instead of the one it
        shows.
        """
        import io
        from contextlib import redirect_stdout

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            run_demo.main()
        out = buffer.getvalue()

        # The summary table's line for the face brush. It has to be the
        # table's line and not the closing recommendation, and it has
        # to be matched on the verdict -- "do not order it" contains
        # "order it", so a substring test would pass either way.
        summary_line = next(
            line for line in out.splitlines()
            if line.startswith("  lymphatic contour face brush")
            and "$" in line and ":" not in line
        )
        assert summary_line.rstrip().endswith("order it"), summary_line
        assert "do not order" not in summary_line, summary_line
        assert "order 723 units or more" in out

    def test_the_verdict_never_contradicts_the_recommendation(self):
        """If the demo says 'order 723 units', the summary must not
        say 'do not order it' for the same product."""
        for plan in run_demo.build_plans():
            be = break_even_quantity(plan)
            if be is None:
                continue
            shown = assess(run_demo._swap_quantity(plan, be))
            verdict = verdict_for(shown, run_demo._swap_quantity(plan, be))
            assert verdict.go == (be is not None)

    def test_the_face_brush_works_at_volume(self):
        """The finding the demo exists to show: a small order loses
        money and a big one does not."""
        plan = run_demo.build_plans()[0]
        be = break_even_quantity(plan)
        assert be is not None
        assert be > 100

    def test_the_pet_brush_never_works(self):
        """The other finding: this one loses money at every size."""
        plan = run_demo.build_plans()[1]
        assert break_even_quantity(plan) is None

    def test_the_demo_runs_without_error(self, capsys):
        assert run_demo.main() == 0
        out = capsys.readouterr().out
        assert "WHAT A FIRST IMPORT ORDER INTO INDIA REALLY COSTS" in out


class TestTheReport:
    def test_the_report_shows_the_landed_cost_and_the_profit(self):
        plan = run_demo.build_plans()[0]
        economics = assess(plan)
        verdict = verdict_for(economics, plan)
        from indialanded.report import render_plan

        out = render_plan(plan, economics, verdict)
        assert "landed cost" in out
        assert "profit" in out
        assert "igst" in out

    def test_the_report_shows_the_cash_the_order_needs(self):
        plan = run_demo.build_plans()[0]
        economics = assess(plan)
        verdict = verdict_for(economics, plan)
        from indialanded.report import render_plan

        out = render_plan(plan, economics, verdict)
        assert "cash for the order" in out

    def test_the_report_does_not_do_any_arithmetic(self):
        """The report renders and the engine computes. A report that
        does its own arithmetic will eventually do it differently."""
        source = (HERE.parent / "src" / "indialanded" / "report.py").read_text()
        for forbidden in ("* 0.2", "* 0.22", "/ 6000", "landed =", "duty_on("):
            assert forbidden not in source, forbidden
