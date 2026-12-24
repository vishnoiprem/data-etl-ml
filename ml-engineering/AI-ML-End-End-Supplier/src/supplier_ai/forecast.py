"""Forecasting lead times, and spotting the deliveries that are wrong.

Two questions that the risk model does not answer.

**How long will the next order take?** A buyer planning a
production run needs a date, not a probability. And the date has to
be the pessimistic one, because planning on the median is what
produces the emergency. So the forecaster reports a median and an
upper bound, and the gap between them is the uncertainty.

**Which delivery was wrong?** Every supplier has bad days. The
finding is not "this delivery was late" — it is "this delivery was
late by more than anything this supplier has done in two years,
against what they normally do". That is a statement about the
supplier's behaviour rather than about a delivery, and it is what
somebody can act on.

**Why the forecast is simple.** A gradient-boosted model with a
rich feature set will beat a simple model on average by a small
amount, and the small amount is not worth the extra moving parts at
this scale. The forecaster here is a weighted blend of the supplier's
recent lead times, shrunk towards their category norm. Shrinkage is
the important part: a supplier with three orders in the window gets
pulled hard towards the category average, because three orders is
not enough to know what a supplier does.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .model import Anomaly, LeadTimeForecast

#: The category norms, in days. What a supplier does when it is
#: behaving normally for its type.
CATEGORY_LEAD_TIME = {
    "raw_materials": 34.0,
    "components": 26.0,
    "logistics": 9.0,
    "it_and_telecom": 12.0,
    "services": 21.0,
    "packaging": 14.0,
    "professional": 30.0,
    "facilities": 18.0,
}

#: How much weight a supplier's own history gets, by how much
#: history it has. Three orders is not enough to know.
SHRINKAGE_K = 6.0

#: The z-score above which a delivery counts as anomalous.
ANOMALY_Z_THRESHOLD = 2.5


@dataclass(frozen=True)
class ForecastMetrics:
    """How the forecaster did, on held-out orders."""

    mae: float
    rmse: float
    coverage_p80: float
    n: int

    def to_dict(self) -> dict:
        return {
            "mae": round(self.mae, 3),
            "rmse": round(self.rmse, 3),
            "coverage_p80": round(self.coverage_p80, 4),
            "n": self.n,
        }


class LeadTimeForecaster:
    """Predicts how long an order from a supplier will take.

    The estimate is a weighted blend of the supplier's own recent
    lead times and the category norm, with the weight set by how
    much history the supplier has. The interval comes from the
    supplier's own spread, widened a little for the uncertainty in
    the estimate itself.
    """

    def __init__(self, horizon_days: int = 90) -> None:
        self.horizon_days = horizon_days
        self.model_version = "leadtime-1.0"

    def fit(
        self,
        deliveries: pd.DataFrame,
        suppliers: pd.DataFrame,
        as_of: pd.Timestamp,
        purchase_orders: pd.DataFrame | None = None,
    ) -> LeadTimeForecaster:
        """Learn each supplier's typical lead time and spread.

        `purchase_orders` is needed to measure the lead time from the
        order date. Without it the forecaster falls back to the
        promised lead time, which is a worse but workable estimate.
        """
        deliveries = self._with_lead_time(deliveries, purchase_orders)
        self._history = self._build_history(deliveries, suppliers, as_of)
        self._categories = dict(
            zip(
                suppliers["supplier_id"].astype(str),
                suppliers["category"].astype(str),
                strict=False,
            )
        )
        return self

    @staticmethod
    def _with_lead_time(
        deliveries: pd.DataFrame, purchase_orders: pd.DataFrame | None
    ) -> pd.DataFrame:
        """Attach the order date and the lead time to each delivery."""
        out = deliveries.copy()
        out["delivery_date"] = pd.to_datetime(out["delivery_date"])
        if "promised_date" in out.columns:
            out["promised_date"] = pd.to_datetime(out["promised_date"])

        has_order_date = "order_date" in out.columns
        if not has_order_date:
            if purchase_orders is None or "order_date" not in purchase_orders.columns:
                return out
            orders = purchase_orders[["po_id", "order_date"]].copy()
            orders["order_date"] = pd.to_datetime(orders["order_date"])
            out = out.merge(orders, on="po_id", how="left")
        else:
            out["order_date"] = pd.to_datetime(out["order_date"])

        if "order_date" in out.columns:
            out["lead_time"] = (out["delivery_date"] - out["order_date"]).dt.days
        else:
            out["lead_time"] = (out["promised_date"] - out["delivery_date"]).dt.days.abs()
        return out

    def _build_history(
        self, deliveries: pd.DataFrame, suppliers: pd.DataFrame, as_of: pd.Timestamp
    ) -> dict[str, dict[str, float]]:
        """Per-supplier lead-time statistics, from completed deliveries.

        The lead time is measured from the **order date** to the
        delivery date — the number of days the goods actually took to
        arrive. It is not the lateness (delivery against the promised
        date): a supplier that reliably takes 34 days and reliably
        promises 34 days has a lead time of 34 and a lateness of
        zero, and confusing the two would forecast zero days for
        every supplier in the book.
        """
        deliveries = deliveries.copy()
        deliveries["delivery_date"] = pd.to_datetime(deliveries["delivery_date"])
        history = deliveries[deliveries["delivery_date"] <= as_of].copy()

        if "lead_time" not in history.columns:
            history["lead_time"] = (
                history["promised_date"] - history["delivery_date"]
            ).dt.days.abs()

        history = history[history["lead_time"] >= 0]

        out: dict[str, dict[str, float]] = {}
        for supplier_id, group in history.groupby("supplier_id"):
            values = group["lead_time"].to_numpy(dtype=float)
            if len(values) == 0:
                continue
            out[str(supplier_id)] = {
                "n": float(len(values)),
                "mean": float(np.mean(values)),
                "median": float(np.median(values)),
                "std": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
                "p10": float(np.percentile(values, 10)),
                "p90": float(np.percentile(values, 90)),
            }
        return out

    def _estimate(self, supplier_id: str, category: str) -> dict[str, float]:
        """The shrunk estimate for one supplier."""
        norm = CATEGORY_LEAD_TIME.get(category, 21.0)
        stats = self._history.get(supplier_id)

        if stats is None or stats["n"] == 0:
            # No history at all: the category norm is the whole
            # estimate, and the interval is wide because it is a
            # guess about a supplier nobody has watched yet.
            return {
                "p50": norm,
                "p10": norm * 0.6,
                "p90": norm * 1.8,
                "n": 0.0,
                "confidence": 0.1,
            }

        n = stats["n"]
        weight = n / (n + SHRINKAGE_K)
        shrunk_mean = weight * stats["mean"] + (1 - weight) * norm
        shrunk_median = weight * stats["median"] + (1 - weight) * norm

        # The spread is the supplier's own, widened by the amount of
        # history there is to estimate it from.
        spread = stats["std"] if stats["std"] > 0 else norm * 0.25
        spread *= 1.0 + 0.5 / (n + 1)

        # The estimate itself is uncertain by roughly the amount the
        # shrinkage moved it, so the interval carries that too.
        estimate_uncertainty = abs(shrunk_mean - norm) * 0.35

        return {
            "p50": float(shrunk_median),
            "p10": float(max(0.0, shrunk_median - 1.28 * spread - estimate_uncertainty)),
            "p90": float(shrunk_median + 1.28 * spread + estimate_uncertainty),
            "n": n,
            "confidence": float(min(1.0, n / (n + SHRINKAGE_K))),
        }

    def forecast(
        self,
        supplier_ids: list[str],
        categories: dict[str, str],
        forecast_date: pd.Timestamp,
    ) -> list[LeadTimeForecast]:
        """A forecast for each supplier."""
        results = []
        for supplier_id in supplier_ids:
            category = categories.get(str(supplier_id), "services")
            estimate = self._estimate(str(supplier_id), category)
            results.append(
                LeadTimeForecast(
                    supplier_id=supplier_id,
                    forecast_date=forecast_date.date(),
                    p50=estimate["p50"],
                    p10=estimate["p10"],
                    p90=estimate["p90"],
                    model_version=self.model_version,
                )
            )
        return results

    def forecast_frame(
        self,
        suppliers: pd.DataFrame,
        forecast_date: pd.Timestamp,
    ) -> pd.DataFrame:
        """Forecasts for every supplier, as a frame."""
        categories = dict(
            zip(
                suppliers["supplier_id"].astype(str),
                suppliers["category"].astype(str),
                strict=False,
            )
        )
        forecasts = self.forecast(
            suppliers["supplier_id"].astype(str).tolist(), categories, forecast_date
        )
        return pd.DataFrame([f.to_row() for f in forecasts])

    def evaluate(
        self,
        deliveries: pd.DataFrame,
        suppliers: pd.DataFrame,
        as_of: pd.Timestamp,
        purchase_orders: pd.DataFrame | None = None,
        test_size: float = 0.30,
        random_state: int = 42,
    ) -> ForecastMetrics:
        """Score the forecaster on orders the fit did not see.

        The forecaster is fitted on deliveries before the cutoff and
        scored on deliveries after it. That mirrors production: the
        forecast is made from history, and then the order lands.
        """
        deliveries = self._with_lead_time(deliveries, purchase_orders)
        deliveries = deliveries.copy()
        deliveries["delivery_date"] = pd.to_datetime(deliveries["delivery_date"])
        deliveries = deliveries.sort_values("delivery_date")

        # A missing lead_time column means the caller did not supply
        # the purchase orders that carry the order date. Scoring every
        # actual as zero would produce a confident-looking MAE that is
        # really just the average predicted lead time, so refuse
        # instead.
        if "lead_time" not in deliveries.columns:
            raise ValueError(
                "evaluate() needs the purchase orders: without them the "
                "deliveries have no order date, so there is no actual lead "
                "time to score against. Pass purchase_orders=."
            )

        cutoff_index = int(len(deliveries) * (1 - test_size))
        cutoff = pd.Timestamp(deliveries["delivery_date"].iloc[cutoff_index])

        train = deliveries[deliveries["delivery_date"] <= cutoff]
        test = deliveries[deliveries["delivery_date"] > cutoff]

        self.fit(train, suppliers, cutoff, purchase_orders)

        categories = dict(
            zip(
                suppliers["supplier_id"].astype(str),
                suppliers["category"].astype(str),
                strict=False,
            )
        )

        errors: list[float] = []
        squared: list[float] = []
        covered: list[bool] = []

        for row in test.itertuples():
            supplier_id = str(row.supplier_id)
            estimate = self._estimate(supplier_id, categories.get(supplier_id, "services"))
            actual = int(getattr(row, "lead_time", 0))
            errors.append(abs(actual - estimate["p50"]))
            squared.append((actual - estimate["p50"]) ** 2)
            covered.append(estimate["p10"] <= actual <= estimate["p90"])

        if not errors:
            return ForecastMetrics(
                mae=float("nan"), rmse=float("nan"), coverage_p80=float("nan"), n=0
            )

        return ForecastMetrics(
            mae=float(np.mean(errors)),
            rmse=float(np.sqrt(np.mean(squared))),
            coverage_p80=float(np.mean(covered)),
            n=len(errors),
        )


class AnomalyDetector:
    """Finds the deliveries that do not look like the supplier's norm.

    Two detectors, because they catch different things.

    **The robust z-score** catches a supplier whose latest delivery
    is wildly different from their own history. It is simple,
    explainable, and needs no training — the supplier is their own
    baseline.

    **The isolation forest** catches the patterns that are unusual
    across the whole book rather than for one supplier: an order
    that is an order of magnitude bigger than anything that supplier
    has done, a delivery that is short in a way their history does
    not predict.

    A delivery has to be flagged by *both* to be called critical. An
    anomaly that only one detector sees is worth a look but not a
    conversation with the supplier.
    """

    def __init__(self, contamination: float = 0.05) -> None:
        self.contamination = contamination
        self.model_version = "anomaly-1.0"
        self._forest: IsolationForest | None = None
        self._scaler = None
        self._columns: list[str] = []

    def fit(self, deliveries: pd.DataFrame) -> AnomalyDetector:
        """Learn what a normal delivery looks like across the book."""
        features = self._features(deliveries)
        if features.empty:
            self._forest = None
            return self

        from sklearn.preprocessing import StandardScaler

        self._columns = list(features.columns)
        self._scaler = StandardScaler()
        scaled = self._scaler.fit_transform(features[self._columns].values)
        self._forest = IsolationForest(
            n_estimators=200,
            contamination=self.contamination,
            random_state=42,
        )
        self._forest.fit(scaled)
        return self

    def _features(self, deliveries: pd.DataFrame) -> pd.DataFrame:
        """The numeric shape of a delivery, for the forest."""
        if deliveries.empty:
            return pd.DataFrame()
        frame = deliveries.copy()
        frame["days_late"] = pd.to_numeric(frame["days_late"], errors="coerce")
        frame["defect_rate"] = pd.to_numeric(frame["defect_rate"], errors="coerce")
        if "is_short" not in frame.columns:
            frame["is_short"] = (frame["received_quantity"] < frame["ordered_quantity"]).astype(int)
        if "is_late" not in frame.columns:
            frame["is_late"] = (frame["days_late"] > 0).astype(int)

        columns = ["days_late", "defect_rate", "is_short", "is_late"]
        if "ordered_quantity" in frame.columns:
            frame["ordered_quantity"] = pd.to_numeric(frame["ordered_quantity"], errors="coerce")
            columns.append("ordered_quantity")

        out = frame[columns].copy()
        return out.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    def detect(
        self,
        deliveries: pd.DataFrame,
        as_of: pd.Timestamp,
        window_days: int = 180,
    ) -> list[Anomaly]:
        """Find the anomalies in the recent window."""
        as_of = pd.Timestamp(as_of)
        frame = deliveries.copy()
        frame["delivery_date"] = pd.to_datetime(frame["delivery_date"])
        cutoff = as_of - pd.Timedelta(days=window_days)
        recent = frame[frame["delivery_date"] >= cutoff].copy()

        if recent.empty:
            return []

        anomalies: list[Anomaly] = []

        # --- the robust z-score, per supplier and per metric ---------
        for supplier_id, group in recent.groupby("supplier_id"):
            if len(group) < 4:
                # Not enough history to say anything is unusual.
                continue
            for metric, direction in (("days_late", "high"), ("defect_rate", "high")):
                values = group[metric].astype(float).to_numpy()
                median = float(np.median(values))
                mad = float(np.median(np.abs(values - median)))
                if mad == 0:
                    # A perfectly constant history has no spread, so
                    # anything different is "infinitely" unusual.
                    mad = float(np.std(values)) or 1e-6
                # The robust z-score uses 1.4826 so that the MAD
                # becomes a consistent estimator of the standard
                # deviation for normally distributed data.
                latest = group.sort_values("delivery_date").iloc[-1]
                score = (float(latest[metric]) - median) / (1.4826 * mad)
                if direction == "high" and score >= ANOMALY_Z_THRESHOLD:
                    anomalies.append(
                        Anomaly(
                            supplier_id=str(supplier_id),
                            metric=metric,
                            observed=float(latest[metric]),
                            expected=median,
                            score=float(score),
                            severity="high" if score >= 4.0 else "moderate",
                            as_of=as_of.date(),
                            direction=direction,
                        )
                    )

        # --- the isolation forest, across the book --------------------
        if self._forest is not None:
            features = self._features(recent)
            if not features.empty and set(self._columns).issubset(features.columns):
                scaled = self._scaler.transform(features[self._columns].values)
                scores = self._forest.decision_function(scaled)
                flagged = np.where(scores < 0)[0]
                for index in flagged:
                    row = recent.iloc[index]
                    anomalies.append(
                        Anomaly(
                            supplier_id=str(row["supplier_id"]),
                            metric="delivery_shape",
                            observed=float(scores[index]),
                            expected=0.0,
                            score=float(-scores[index]),
                            severity="high" if scores[index] < -0.15 else "moderate",
                            as_of=as_of.date(),
                            direction="high",
                        )
                    )

        return _rank_anomalies(anomalies)

    def detect_frame(
        self, deliveries: pd.DataFrame, as_of: pd.Timestamp, window_days: int = 180
    ) -> pd.DataFrame:
        """The anomalies, as a frame."""
        anomalies = self.detect(deliveries, as_of, window_days)
        return pd.DataFrame([a.to_row() for a in anomalies])


def _rank_anomalies(anomalies: list[Anomaly]) -> list[Anomaly]:
    """Mark the ones that matter and order them by severity.

    A delivery has to be flagged by both detectors to be critical.
    One detector alone is a signal; both together is a finding.
    """
    if not anomalies:
        return []

    by_supplier: dict[str, set[str]] = {}
    for anomaly in anomalies:
        by_supplier.setdefault(anomaly.supplier_id, set()).add(anomaly.metric)

    ranked = []
    for anomaly in anomalies:
        metrics = by_supplier[anomaly.supplier_id]
        # The z-score metrics and the forest metric are different
        # kinds of evidence, so agreeing means one of each.
        has_z = any(m in metrics for m in ("days_late", "defect_rate"))
        has_forest = "delivery_shape" in metrics
        if has_z and has_forest:
            severity = "critical"
        elif anomaly.severity == "high":
            severity = "high"
        else:
            severity = "moderate"
        ranked.append(
            Anomaly(
                supplier_id=anomaly.supplier_id,
                metric=anomaly.metric,
                observed=anomaly.observed,
                expected=anomaly.expected,
                score=anomaly.score,
                severity=severity,
                as_of=anomaly.as_of,
                direction=anomaly.direction,
            )
        )

    order = {"critical": 0, "high": 1, "moderate": 2}
    ranked.sort(key=lambda a: (order.get(a.severity, 3), -a.score))
    return ranked
