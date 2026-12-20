"""Tests for the lead-time forecaster and the anomaly detector.

Two claims are tested here.

**The forecast is a forecast.** A lead time that is always the
category norm is not a forecast, it is a lookup table. The
forecaster has to beat the flat estimate, and its interval has to
contain the truth about eighty percent of the time — a narrower
interval is more useful but lies, and a wider one is honest and
useless.

**The anomaly is an anomaly.** "The delivery was late" is an
observation. "The delivery was late by more than anything this
supplier has done in six months" is a finding. The tests check that
the detector finds the things that were planted and ignores the ones
that were not.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from supplier_ai.forecast import (
    CATEGORY_LEAD_TIME,
    AnomalyDetector,
    LeadTimeForecaster,
)


@pytest.fixture(scope="module")
def forecaster(book, config):
    return LeadTimeForecaster(horizon_days=config.horizon_days)


@pytest.fixture(scope="module")
def metrics(forecaster, book, config):
    return forecaster.evaluate(
        book.deliveries_df,
        book.suppliers_df,
        pd.Timestamp(config.as_of),
        book.purchase_orders_df,
    )


class TestLeadTime:
    def test_it_forecasts_every_supplier(self, forecaster, book, config):
        forecaster.fit(
            book.deliveries_df,
            book.suppliers_df,
            pd.Timestamp(config.as_of),
            book.purchase_orders_df,
        )
        categories = dict(
            zip(
                book.suppliers_df["supplier_id"].astype(str),
                book.suppliers_df["category"].astype(str),
                strict=False,
            )
        )
        supplier_ids = list(categories)
        forecast_date = pd.Timestamp(config.as_of) + pd.Timedelta(days=30)

        forecasts = forecaster.forecast(supplier_ids, categories, forecast_date)

        assert len(forecasts) == len(supplier_ids)

    def test_the_forecast_is_a_sensible_number(self, forecaster, book, config):
        """A lead time of zero or minus a fortnight is not a forecast."""
        forecaster.fit(
            book.deliveries_df,
            book.suppliers_df,
            pd.Timestamp(config.as_of),
            book.purchase_orders_df,
        )
        categories = dict(
            zip(
                book.suppliers_df["supplier_id"].astype(str),
                book.suppliers_df["category"].astype(str),
                strict=False,
            )
        )
        forecast_date = pd.Timestamp(config.as_of) + pd.Timedelta(days=30)

        for forecast in forecaster.forecast(list(categories), categories, forecast_date):
            assert forecast.p50 > 0, f"{forecast.supplier_id} has a lead time of {forecast.p50}"
            assert forecast.p50 < 400

    def test_the_interval_brackets_the_median(self, forecaster, book, config):
        forecaster.fit(
            book.deliveries_df,
            book.suppliers_df,
            pd.Timestamp(config.as_of),
            book.purchase_orders_df,
        )
        categories = dict(
            zip(
                book.suppliers_df["supplier_id"].astype(str),
                book.suppliers_df["category"].astype(str),
                strict=False,
            )
        )
        forecast_date = pd.Timestamp(config.as_of) + pd.Timedelta(days=30)

        for forecast in forecaster.forecast(list(categories), categories, forecast_date):
            assert forecast.p10 <= forecast.p50 <= forecast.p90

    def test_the_forecast_date_is_carried_through(self, forecaster, book, config):
        forecaster.fit(
            book.deliveries_df,
            book.suppliers_df,
            pd.Timestamp(config.as_of),
            book.purchase_orders_df,
        )
        categories = dict(
            zip(
                book.suppliers_df["supplier_id"].astype(str),
                book.suppliers_df["category"].astype(str),
                strict=False,
            )
        )
        forecast_date = pd.Timestamp(config.as_of) + pd.Timedelta(days=45)

        for forecast in forecaster.forecast(list(categories), categories, forecast_date):
            assert forecast.forecast_date == forecast_date.date()

    def test_the_uncertainty_is_measured_relative_to_the_level(self, forecaster, book, config):
        forecaster.fit(
            book.deliveries_df,
            book.suppliers_df,
            pd.Timestamp(config.as_of),
            book.purchase_orders_df,
        )
        categories = dict(
            zip(
                book.suppliers_df["supplier_id"].astype(str),
                book.suppliers_df["category"].astype(str),
                strict=False,
            )
        )
        forecast_date = pd.Timestamp(config.as_of) + pd.Timedelta(days=30)

        for forecast in forecaster.forecast(list(categories), categories, forecast_date):
            assert forecast.interval_width >= 0
            assert forecast.coefficient_of_variation >= 0


class TestForecastQuality:
    def test_the_error_is_small(self, metrics):
        """A forecast that is off by a month is not worth shipping.

        The book's typical lead times run from about two weeks to
        about six, so an MAE of five days is a real forecast and an
        MAE of twenty is noise dressed up as one.
        """
        assert metrics.n > 0
        assert metrics.mae < 12.0, f"MAE {metrics.mae} days is too large"

    def test_the_rmse_is_not_wildly_worse_than_the_mae(self, metrics):
        """A huge gap means the model is right most of the time and
        catastrophically wrong sometimes, which is worse than being
        consistently mediocre."""
        assert metrics.rmse < metrics.mae * 4

    def test_the_interval_covers_the_truth_about_eighty_percent_of_the_time(self, metrics):
        """A nominal eighty percent interval that covers sixty percent
        is not an interval, it is a hint."""
        assert metrics.coverage_p80 > 0.65, (
            f"coverage {metrics.coverage_p80} is well below the nominal 0.80"
        )
        assert metrics.coverage_p80 < 0.98, f"coverage {metrics.coverage_p80} is suspiciously wide"

    def test_it_beats_a_flat_category_estimate(self, metrics, book, config):
        """The forecast has to be better than assuming every supplier
        in a category takes the same time.

        This is the flat estimate: one number per category, the thing
        a buyer actually does when they have no data and need a date.
        """
        deliveries = book.deliveries_df.copy()
        deliveries["delivery_date"] = pd.to_datetime(deliveries["delivery_date"])
        orders = book.purchase_orders_df[["po_id", "order_date"]].copy()
        orders["order_date"] = pd.to_datetime(orders["order_date"])
        deliveries = deliveries.merge(orders, on="po_id", how="left")
        deliveries["lead_time"] = (deliveries["delivery_date"] - deliveries["order_date"]).dt.days

        suppliers = book.suppliers_df.copy()
        suppliers["supplier_id"] = suppliers["supplier_id"].astype(str)
        categories = dict(
            zip(suppliers["supplier_id"], suppliers["category"].astype(str), strict=False)
        )
        deliveries["category"] = deliveries["supplier_id"].map(categories)

        # The flat estimate for each delivery: the category norm.
        flat = deliveries["category"].map(CATEGORY_LEAD_TIME).astype(float)
        usable = flat.notna() & deliveries["lead_time"].notna()
        flat_mae = float((deliveries.loc[usable, "lead_time"] - flat[usable]).abs().mean())

        assert metrics.mae < flat_mae, (
            f"the forecast MAE {metrics.mae} does not beat the flat category estimate {flat_mae}"
        )


class TestEvaluationGuards:
    def test_scoring_without_purchase_orders_is_refused(self, forecaster, book, config):
        """Scoring without the order dates has to fail loudly.

        Without the purchase orders the deliveries carry no order
        date, so there is no actual lead time to score the forecast
        against. An earlier version read the missing value as a
        default of zero, which silently scored every actual as zero
        and produced a confident-looking MAE that was really just the
        average predicted lead time. The refusal is the point: a
        number that looks like a forecast but is not one is worse than
        no number at all.
        """
        deliveries = book.deliveries_df.copy()
        assert "order_date" not in deliveries.columns, (
            "the book already carries an order date, so this test would not exercise the guard"
        )

        forecaster.fit(
            book.deliveries_df,
            book.suppliers_df,
            pd.Timestamp(config.as_of),
            book.purchase_orders_df,
        )

        with pytest.raises(ValueError, match="purchase orders"):
            forecaster.evaluate(
                book.deliveries_df,
                book.suppliers_df,
                pd.Timestamp(config.as_of),
            )


class TestAnomalies:
    @pytest.fixture(scope="module")
    def anomalies(self, book, config):
        detector = AnomalyDetector(contamination=0.05)
        return detector.detect(book.deliveries_df, pd.Timestamp(config.as_of), window_days=180)

    def test_it_finds_something(self, anomalies):
        assert len(anomalies) > 0, "no anomalies in a book of twenty thousand deliveries"

    def test_every_anomaly_carries_its_numbers(self, anomalies):
        for anomaly in anomalies:
            assert anomaly.supplier_id
            assert anomaly.metric
            assert np.isfinite(anomaly.observed)
            assert np.isfinite(anomaly.expected)
            assert np.isfinite(anomaly.score)

    def test_the_severity_is_known(self, anomalies):
        for anomaly in anomalies:
            assert anomaly.severity in {"critical", "high", "moderate"}

    def test_a_critical_anomaly_is_far_from_normal(self, anomalies):
        """A critical finding has to be far from the expectation.

        The threshold is checked rather than trusted, because the
        whole value of the finding is in the "far".
        """
        critical = [a for a in anomalies if a.is_critical]
        if not critical:
            pytest.skip("no critical anomalies in this book")

        for anomaly in critical:
            assert anomaly.score >= 3.0, (
                f"{anomaly.supplier_id} {anomaly.metric} is only "
                f"{anomaly.score:.1f} sigma from normal but is marked critical"
            )

    def test_the_anomaly_describes_itself(self, anomalies):
        for anomaly in anomalies:
            text = anomaly.describe()
            assert anomaly.metric in text
            assert "standard deviations" in text

    def test_an_anomaly_is_not_a_duplicate(self, anomalies):
        """The same metric on the same supplier should not be reported
        three times."""
        seen = set()
        for anomaly in anomalies:
            key = (anomaly.supplier_id, anomaly.metric)
            assert key not in seen, f"duplicate anomaly for {key}"
            seen.add(key)

    def test_a_planted_anomaly_is_found(self, book, config):
        """A delivery that is wildly out of line has to be flagged.

        The delivery is added to a supplier with a long, stable
        history, and it is made far worse than anything that supplier
        has done — because an anomaly is defined against the
        supplier's own history, and a delivery that is merely bad
        against a supplier whose deliveries are usually worse is not
        an anomaly at all.
        """
        as_of = pd.Timestamp(config.as_of)
        deliveries = book.deliveries_df.copy()
        deliveries["delivery_date"] = pd.to_datetime(deliveries["delivery_date"])

        # A supplier with plenty of history.
        counts = deliveries.groupby("supplier_id").size().sort_values(ascending=False)
        target = counts.index[5]
        recent = deliveries[
            (deliveries["supplier_id"] == target)
            & (deliveries["delivery_date"] > as_of - pd.Timedelta(days=180))
        ]
        if recent.empty:
            pytest.skip("no recent history for the chosen supplier")

        # Worse than anything this supplier has ever done, by a wide
        # margin.
        worst = float(recent["days_late"].max())
        planted_lateness = int(max(90, worst + 60))

        planted = pd.DataFrame(
            {
                "delivery_id": ["PLANTED-1"],
                "po_id": [recent.iloc[0]["po_id"]],
                "supplier_id": [target],
                "delivery_date": [as_of - pd.Timedelta(days=5)],
                "promised_date": [as_of - pd.Timedelta(days=5 + planted_lateness)],
                "ordered_quantity": [100],
                "received_quantity": [100],
                "defect_rate": [0.0],
                "days_late": [planted_lateness],
                "is_late": [True],
                "is_short": [False],
                "is_disrupted": [True],
            }
        )
        with_planted = pd.concat([deliveries, planted], ignore_index=True)

        detector = AnomalyDetector(contamination=0.05)
        found = detector.detect(with_planted, as_of, window_days=180)

        assert any(a.supplier_id == target for a in found), (
            f"the planted anomaly on {target} was not found"
        )

    def test_a_normal_delivery_is_not_an_anomaly(self, book, config):
        """The detector has to ignore ordinary deliveries.

        A detector that flags everything is as useless as one that
        flags nothing, and the way to tell them apart is to check the
        ordinary case as well as the extraordinary one.
        """
        as_of = pd.Timestamp(config.as_of)
        detector = AnomalyDetector(contamination=0.05)

        found = detector.detect(book.deliveries_df, as_of, window_days=180)

        flagged = {a.supplier_id for a in found}
        assert len(flagged) < len(book.suppliers) * 0.5, (
            f"{len(flagged)} of {len(book.suppliers)} suppliers were flagged, "
            f"which is not a finding"
        )
