"""Tests for the data generator.

The generator has two jobs: produce a book that is realistic enough to
learn from, and produce the same book every time. Both are tested
here, because a generator that is not deterministic makes every other
test in the suite meaningless.
"""

from __future__ import annotations

from supplier_ai.generate import (
    ARCHETYPES,
    GeneratorConfig,
    generate_book,
    load_book,
    save_book,
)
from supplier_ai.model import SupplierStatus


class TestDeterminism:
    def test_same_seed_gives_the_same_book(self):
        first = generate_book(GeneratorConfig(seed=99))
        second = generate_book(GeneratorConfig(seed=99))

        assert first.suppliers_df.equals(second.suppliers_df)
        assert first.deliveries_df.equals(second.deliveries_df)
        assert first.purchase_orders_df.equals(second.purchase_orders_df)
        assert first.invoices_df.equals(second.invoices_df)

    def test_different_seed_gives_a_different_book(self):
        first = generate_book(GeneratorConfig(seed=1))
        second = generate_book(GeneratorConfig(seed=2))

        assert not first.suppliers_df.equals(second.suppliers_df)

    def test_the_labels_are_the_same_every_time(self):
        """The labels have to be reproducible.

        This is not a nicety. If `build_labels` draws from the global
        numpy RNG, then every call produces a different set of labels,
        and the model gets scored against one set while the baselines
        get scored against another. The comparison between them is
        then noise, and it fails silently — the numbers look
        perfectly reasonable.
        """
        book = generate_book(GeneratorConfig(seed=99))

        first = book.build_labels()
        second = book.build_labels()

        assert first.equals(second)

    def test_the_labels_do_not_depend_on_the_global_rng(self, book):
        """Drawing from the global RNG would break this."""
        import numpy as np

        first = book.build_labels()

        # Move the global RNG somewhere else entirely.
        np.random.seed(1234)
        np.random.random(1000)

        second = book.build_labels()

        assert first.equals(second)

    def test_a_different_seed_gives_different_labels(self):
        first = generate_book(GeneratorConfig(seed=1)).build_labels()
        second = generate_book(GeneratorConfig(seed=2)).build_labels()

        assert not first["disrupted"].equals(second["disrupted"])

    def test_the_label_draw_does_not_depend_on_supplier_order(self):
        """Adding a supplier must not reshuffle everybody else's label.

        The draw is keyed by supplier id rather than by position, so
        two books that share a supplier share its label.
        """
        from supplier_ai.generate import _unit_draw

        first = _unit_draw(42, "SUP-0001")
        second = _unit_draw(42, "SUP-0001")
        assert first == second

        assert _unit_draw(42, "SUP-0001") != _unit_draw(43, "SUP-0001")
        assert _unit_draw(42, "SUP-0001") != _unit_draw(42, "SUP-0002")
        assert 0.0 <= first < 1.0


class TestStructure:
    def test_every_table_has_rows(self, book):
        assert len(book.suppliers) > 0
        assert len(book.purchase_orders) > 0
        assert len(book.deliveries) > 0
        assert len(book.invoices) > 0

    def test_every_supplier_id_is_unique(self, book):
        ids = [s.supplier_id for s in book.suppliers]
        assert len(ids) == len(set(ids))

    def test_every_delivery_points_at_a_real_order(self, book):
        order_ids = {p.po_id for p in book.purchase_orders}
        for delivery in book.deliveries:
            assert delivery.po_id in order_ids

    def test_every_delivery_points_at_a_real_supplier(self, book):
        supplier_ids = {s.supplier_id for s in book.suppliers}
        for delivery in book.deliveries:
            assert delivery.supplier_id in supplier_ids

    def test_every_invoice_points_at_a_real_supplier(self, book):
        supplier_ids = {s.supplier_id for s in book.suppliers}
        for invoice in book.invoices:
            assert invoice.supplier_id in supplier_ids

    def test_suppliers_have_every_archetype(self, book):
        assert set(book.archetypes.values()) == set(ARCHETYPES)


class TestRealism:
    """The book has to be realistic, or nothing learned from it
    means anything."""

    def test_not_every_delivery_is_a_disruption(self, book):
        rate = book.deliveries_df["is_disrupted"].mean()
        assert 0.05 < rate < 0.70, f"disruption rate {rate} is not plausible"

    def test_not_every_delivery_is_late(self, book):
        rate = book.deliveries_df["is_late"].mean()
        assert 0.02 < rate < 0.60, f"late rate {rate} is not plausible"

    def test_some_suppliers_are_never_late(self, book):
        late_by_supplier = book.deliveries_df.groupby("supplier_id")["is_late"].mean()
        assert (late_by_supplier == 0).sum() > 0

    def test_delivery_dates_follow_order_dates(self, book):
        orders = {p.po_id: p for p in book.purchase_orders}
        for delivery in book.deliveries:
            order = orders[delivery.po_id]
            assert delivery.delivery_date >= order.order_date

    def test_defect_rates_are_bounded(self, book):
        assert (book.deliveries_df["defect_rate"] >= 0).all()
        assert (book.deliveries_df["defect_rate"] <= 1).all()

    def test_the_label_is_not_trivially_balanced(self, book):
        rate = book.build_labels()["disrupted"].mean()
        assert 0.10 < rate < 0.70, f"label rate {rate} is degenerate"


class TestSignal:
    """The book has to contain something learnable.

    The hidden archetype is the ground truth. If suppliers with
    different archetypes looked identical in their delivery history,
    the model would have nothing to find, and the whole project
    would be measuring noise.
    """

    def test_archetype_changes_the_observed_late_rate(self, book):
        deliveries = book.deliveries_df.copy()
        deliveries["archetype"] = deliveries["supplier_id"].map(book.archetypes)

        by_archetype = deliveries.groupby("archetype")["is_late"].mean()
        assert by_archetype["reliable"] < by_archetype["chronically_unreliable"]

    def test_archetype_changes_the_observed_defect_rate(self, book):
        deliveries = book.deliveries_df.copy()
        deliveries["archetype"] = deliveries["supplier_id"].map(book.archetypes)

        by_archetype = deliveries.groupby("archetype")["defect_rate"].mean()
        assert by_archetype["reliable"] < by_archetype["chronically_unreliable"]

    def test_the_label_tracks_the_archetype(self, book):
        labels = book.build_labels()
        labels["archetype"] = labels["supplier_id"].map(book.archetypes)

        by_archetype = labels.groupby("archetype")["disrupted"].mean()
        assert by_archetype["chronically_unreliable"] > by_archetype["reliable"]


class TestStatus:
    def test_status_is_derived_not_random(self, book):
        statuses = set(book.suppliers_df["status"])
        assert statuses <= set(s.value for s in SupplierStatus)

    def test_worse_history_gives_worse_status(self, book):
        deliveries = book.deliveries_df.copy()
        deliveries["archetype"] = deliveries["supplier_id"].map(book.archetypes)

        late = deliveries.groupby("archetype")["is_late"].mean()
        bad = late.idxmax()
        good = late.idxmin()

        status_by_supplier = dict(
            zip(book.suppliers_df["supplier_id"], book.suppliers_df["status"], strict=False)
        )
        bad_statuses = [
            status_by_supplier[sid] for sid, arch in book.archetypes.items() if arch == bad
        ]
        good_statuses = [
            status_by_supplier[sid] for sid, arch in book.archetypes.items() if arch == good
        ]

        # The worst archetype should contain at least one supplier
        # that is not simply "active".
        assert any(s != SupplierStatus.ACTIVE.value for s in bad_statuses)
        assert any(s == SupplierStatus.ACTIVE.value for s in good_statuses)


class TestPersistence:
    def test_save_and_load_round_trips(self, book, tmp_path):
        save_book(book, str(tmp_path))
        loaded = load_book(str(tmp_path))

        assert len(loaded.suppliers) == len(book.suppliers)
        assert len(loaded.deliveries) == len(book.deliveries)
        assert loaded.suppliers[0].supplier_id == book.suppliers[0].supplier_id
        assert loaded.deliveries[0].delivery_date == book.deliveries[0].delivery_date

    def test_the_archetype_map_is_saved(self, book, tmp_path):
        save_book(book, str(tmp_path))
        assert (tmp_path / "archetypes.csv").exists()

        loaded = load_book(str(tmp_path))
        assert loaded.archetypes == book.archetypes


class TestModelBehaviour:
    def test_a_late_delivery_is_late(self, book):
        late = [d for d in book.deliveries if d.is_late]
        assert late
        for delivery in late:
            assert delivery.days_late > 0

    def test_a_short_delivery_is_short(self, book):
        short = [d for d in book.deliveries if d.is_short]
        assert short
        for delivery in short:
            assert delivery.received_quantity < delivery.ordered_quantity

    def test_a_delivery_never_arrives_before_it_was_ordered(self, book):
        orders = {p.po_id: p for p in book.purchase_orders}
        for delivery in book.deliveries:
            assert delivery.delivery_date >= orders[delivery.po_id].order_date
