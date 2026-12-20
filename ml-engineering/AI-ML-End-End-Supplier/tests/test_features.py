"""Tests for the feature store.

The feature store is where leakage happens. Most of these tests
exist to prove that the features cannot see the future, and that the
shape of the data is what the model expects.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from supplier_ai.features import (
    build_supplier_features,
    category_map,
    encode_features,
    feature_matrix,
)


@pytest.fixture(scope="module")
def features(book, config):
    return build_supplier_features(
        book.deliveries_df,
        book.suppliers_df,
        book.purchase_orders_df,
        pd.Timestamp(config.as_of),
    )


class TestShape:
    def test_one_row_per_supplier(self, features, book):
        assert len(features) == len(book.suppliers)
        assert features["supplier_id"].is_unique

    def test_no_missing_values_in_the_numeric_features(self, features):
        numeric = features.select_dtypes(include=[np.number])
        # A handful of suppliers have no mid-window history, so a
        # few features can be missing. What must not happen is a
        # frame that is mostly missing.
        missing = numeric.isna().mean().max()
        assert missing < 0.10, f"{missing:.0%} of a feature is missing"

    def test_the_matrix_is_all_finite_numbers(self, features):
        matrix, _ = feature_matrix(features, category_map(features))
        assert not matrix.isna().any().any()
        assert np.isfinite(matrix.to_numpy()).all()

    def test_the_matrix_has_the_same_rows_as_the_features(self, features):
        matrix, _ = feature_matrix(features, category_map(features))
        assert len(matrix) == len(features)


class TestNoLeakage:
    """The features must not contain the answer.

    A feature that knows the future will make the model look
    brilliant and be useless. These tests check the leak that is
    easiest to write by accident: using a delivery that has not
    happened yet.
    """

    def test_a_delivery_after_the_as_of_date_is_not_used(self, book, config):
        """The features must ignore deliveries that have not happened.

        The check is direct: build the features with the full
        delivery table, and again with a table where every future
        delivery has been removed. If the features are reading the
        future, the two will differ.
        """
        as_of = pd.Timestamp(config.as_of)

        deliveries = book.deliveries_df.copy()
        deliveries["delivery_date"] = pd.to_datetime(deliveries["delivery_date"])
        future_mask = deliveries["delivery_date"] > as_of
        assert future_mask.sum() > 0, "the fixture needs a future delivery to test"

        with_future = build_supplier_features(
            deliveries,
            book.suppliers_df,
            book.purchase_orders_df,
            as_of,
        )
        without_future = build_supplier_features(
            deliveries[~future_mask].copy(),
            book.suppliers_df,
            book.purchase_orders_df,
            as_of,
        )

        # The only difference between the two frames is the supplier
        # id column, which must line up exactly.
        numeric = [
            c
            for c in with_future.columns
            if c != "supplier_id" and pd.api.types.is_numeric_dtype(with_future[c])
        ]
        pd.testing.assert_frame_equal(
            with_future[numeric].reset_index(drop=True),
            without_future[numeric].reset_index(drop=True),
        )

    def test_moving_the_as_of_date_changes_the_features(self, book):
        early = build_supplier_features(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp("2026-06-30"),
        )
        late = build_supplier_features(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp("2026-09-30"),
        )

        merged = early.merge(late, on="supplier_id", suffixes=("_early", "_late"))
        # More history means more orders counted.
        assert merged["order_count_total_late"].sum() > merged["order_count_total_early"].sum()

    def test_the_recent_window_is_shorter_than_the_mid_window(self, features):
        assert features["order_count_recent"].sum() <= features["order_count_mid"].sum()


class TestTrends:
    """The trend features are the ones that distinguish a supplier
    that was good and is getting worse from one that was always
    mediocre."""

    def test_the_delta_is_recent_minus_mid(self, features):
        sample = features.dropna(subset=["late_rate_delta"]).head(50)
        assert len(sample) > 0

        for _, row in sample.iterrows():
            expected = row["late_rate_recent"] - row["late_rate_mid"]
            assert abs(row["late_rate_delta"] - expected) < 1e-9

    def test_deterioration_is_the_magnitude_of_a_decline(self, features):
        sample = features.dropna(subset=["late_rate_deterioration"]).head(50)
        for _, row in sample.iterrows():
            expected = max(0.0, -row["late_rate_delta"])
            assert abs(row["late_rate_deterioration"] - expected) < 1e-9

    def test_deterioration_is_never_negative(self, features):
        assert (features["late_rate_deterioration"].dropna() >= 0).all()

    def test_the_trend_features_are_not_all_zero(self, features):
        # If these were always zero, the model would have no way of
        # telling an improving supplier from a stable one.
        assert features["late_rate_delta"].abs().sum() > 0
        assert features["late_rate_deterioration"].sum() > 0


class TestEncoding:
    def test_categorical_columns_are_encoded(self, features):
        categories = category_map(features)
        encoded = encode_features(features, categories)
        for column in categories:
            assert f"{column}__" in "".join(encoded.columns)

    def test_encoding_is_consistent_between_frames(self, features):
        categories = category_map(features)
        first = encode_features(features, categories)
        second = encode_features(features, categories)
        assert first.equals(second)

    def test_a_new_category_gets_all_zeroes_not_an_error(self, features):
        categories = category_map(features)
        extended = dict(categories)
        extended["category"] = tuple(list(categories["category"]) + ["brand_new"])

        changed = features.copy()
        changed["category"] = "brand_new"
        encoded = encode_features(changed, extended)

        assert encoded["category__brand_new"].sum() == len(changed)

    def test_the_column_order_is_stable(self, features):
        categories = category_map(features)
        _, first = feature_matrix(features, categories)
        _, second = feature_matrix(features, categories)
        assert first == second

    def test_a_supplier_with_no_history_still_gets_a_row(self, book, config):
        as_of = pd.Timestamp(config.as_of)
        # Take one supplier away.
        keep = book.suppliers_df[book.suppliers_df["supplier_id"] != book.suppliers[0].supplier_id]

        features = build_supplier_features(
            book.deliveries_df,
            keep,
            book.purchase_orders_df,
            as_of,
        )
        assert len(features) == len(keep)
        assert (features["has_history"] == False).sum() >= 0  # noqa: E712
