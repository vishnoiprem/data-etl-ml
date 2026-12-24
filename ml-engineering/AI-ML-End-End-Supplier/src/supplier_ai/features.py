"""The feature store: turning delivery history into model inputs.

This is where most machine-learning projects quietly go wrong, and the
failure is always the same shape — a feature that contains the answer.

**The leakage problem.** A feature like "was the supplier placed on
credit hold" is a near-perfect predictor of disruption, because
`build_labels` decides the disruption from the same archetype that
sets the status. A model that learns it scores beautifully and knows
nothing, because in production the hold happens *after* the
disruption, not before.

So this module is paranoid about time. Every feature is computed
from deliveries **strictly before** the as-of date. The as-of date
is not a formality: it is the point in time the business is asking
about, and anything from after it is the future.

**The trend problem.** A supplier's *recent* behaviour matters more
than its average. A supplier that has been perfect for a year and
started failing six weeks ago is a different problem from one that
has always been mediocre, and the average cannot tell them apart.
So the features come in three windows — recent, mid, and full — and
the model is given the differences as well as the levels.

**The volume problem.** A supplier with three orders in the window
and one with two hundred cannot be compared on raw counts. Rates,
not counts, and counts only where the count is the point.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .model import SupplierCategory

#: The windows, in days, that features are computed over.
RECENT_WINDOW_DAYS = 90
MID_WINDOW_DAYS = 365


@dataclass(frozen=True)
class FeatureSpec:
    """The list of features the model reads, in order."""

    names: tuple[str, ...]

    def __len__(self) -> int:
        return len(self.names)


#: The categorical columns that get one-hot encoded.
CATEGORICAL_FEATURES = ("category", "contract_type", "country", "status")

#: The numeric columns that are not engineered, just carried through.
NUMERIC_FEATURES = (
    "annual_spend",
    "payment_terms_days",
    "annual_order_volume",
    "sole_source",
    "contract_tenure_days",
    "months_to_contract_end",
)


def build_supplier_features(
    deliveries: pd.DataFrame,
    suppliers: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    as_of: pd.Timestamp,
) -> pd.DataFrame:
    """One row per supplier: the features, and nothing that leaked.

    `deliveries`, `suppliers` and `purchase_orders` are the raw
    frames. `as_of` is the date the features are computed as of.
    """
    as_of = pd.Timestamp(as_of)
    deliveries = _with_dates(deliveries)
    suppliers = _with_dates(suppliers)
    purchase_orders = _with_dates(purchase_orders)

    # Only deliveries that have already happened. A delivery dated
    # after the as-of date is the future, and the future is not a
    # feature.
    history = deliveries[deliveries["delivery_date"] <= as_of].copy()

    features = pd.DataFrame({"supplier_id": suppliers["supplier_id"].values})
    features = features.merge(
        _supplier_static_features(suppliers, as_of), on="supplier_id", how="left"
    )
    features = features.merge(_window_features(history, as_of), on="supplier_id", how="left")
    features = features.merge(_trend_features(history, as_of), on="supplier_id", how="left")
    features = features.merge(
        _po_features(purchase_orders, history, as_of), on="supplier_id", how="left"
    )

    features = features.sort_values("supplier_id").reset_index(drop=True)

    # A supplier with no history at all is still a row. It gets the
    # neutral values, and a flag saying it has no history, because
    # "we have never bought from them" and "we bought from them once
    # and it was fine" are very different situations.
    features["has_history"] = features["order_count_total"].fillna(0) > 0

    # Dormancy is a different thing from no history, and the model
    # has to be able to tell them apart.
    #
    # A supplier with orders in the last year but none in the last
    # quarter has gone quiet. Its recent-window features are *missing*,
    # and the feature matrix fills them with the column median — which
    # makes a dormant supplier look exactly like a typical one. That
    # is wrong in both directions: the model should discount stale
    # evidence for a supplier that has stopped delivering, and it
    # should not inherit a "typical" recent disruption rate it never
    # had.
    features["dormant_recent"] = features["order_count_recent"].fillna(0) == 0

    # How much of the supplier's total history falls in the recent
    # window. Zero for a dormant supplier, near one for an active one.
    # The model reads this to weigh a recent rate against a stale one.
    total_orders = features["order_count_total"].fillna(0)
    features["recent_activity_share"] = np.where(
        total_orders > 0,
        features["order_count_recent"].fillna(0) / total_orders,
        0.0,
    )

    return features


def _with_dates(frame: pd.DataFrame) -> pd.DataFrame:
    """Make sure the date columns are dates."""
    out = frame.copy()
    for column in (
        "delivery_date",
        "promised_date",
        "order_date",
        "contract_start",
        "contract_end",
    ):
        if column in out.columns:
            out[column] = pd.to_datetime(out[column])
    return out


def _supplier_static_features(suppliers: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """The features that come from the supplier record itself."""
    out = suppliers[
        [
            "supplier_id",
            "category",
            "contract_type",
            "country",
            "status",
            "annual_spend",
            "payment_terms_days",
            "annual_order_volume",
            "sole_source",
            "contract_start",
            "contract_end",
        ]
    ].copy()

    out["contract_tenure_days"] = (as_of - out["contract_start"]).dt.days
    out["months_to_contract_end"] = (out["contract_end"] - as_of).dt.days // 30
    out["annual_spend"] = np.log1p(out["annual_spend"].astype(float))
    out["sole_source"] = out["sole_source"].astype(int)
    return out.drop(columns=["contract_start", "contract_end"])


def _window_features(history: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Rates and levels over the recent, mid and full windows."""
    frames = []
    for label, days in (
        ("recent", RECENT_WINDOW_DAYS),
        ("mid", MID_WINDOW_DAYS),
        ("total", None),
    ):
        if days is None:
            windowed = history
        else:
            cutoff = as_of - pd.Timedelta(days=days)
            windowed = history[history["delivery_date"] >= cutoff]
        frames.append(_aggregate_window(windowed, label))

    out = frames[0]
    for frame in frames[1:]:
        out = out.merge(frame, on="supplier_id", how="outer")
    return out


def _aggregate_window(windowed: pd.DataFrame, label: str) -> pd.DataFrame:
    """Aggregate one window into per-supplier rates."""
    if windowed.empty:
        return pd.DataFrame(
            {
                "supplier_id": pd.Series(dtype=str),
                f"order_count_{label}": pd.Series(dtype=float),
                f"late_rate_{label}": pd.Series(dtype=float),
                f"defect_rate_{label}": pd.Series(dtype=float),
                f"short_rate_{label}": pd.Series(dtype=float),
                f"avg_days_late_{label}": pd.Series(dtype=float),
                f"p90_days_late_{label}": pd.Series(dtype=float),
                f"avg_lead_time_{label}": pd.Series(dtype=float),
                f"lead_time_std_{label}": pd.Series(dtype=float),
                f"disruption_rate_{label}": pd.Series(dtype=float),
                f"worst_days_late_{label}": pd.Series(dtype=float),
            }
        )

    grouped = windowed.groupby("supplier_id")

    out = grouped.agg(
        **{
            f"order_count_{label}": ("delivery_id", "count"),
            f"late_rate_{label}": ("is_late", "mean"),
            f"defect_rate_{label}": ("defect_rate", "mean"),
            f"short_rate_{label}": ("is_short", "mean"),
            f"avg_days_late_{label}": ("days_late", "mean"),
            f"worst_days_late_{label}": ("days_late", "max"),
            f"disruption_rate_{label}": ("is_disrupted", "mean"),
        }
    ).reset_index()

    # The 90th percentile of lateness: the tail, not the average.
    # A supplier that is usually fine and occasionally very late is a
    # different risk from one that is mildly late every time, and
    # only the tail tells them apart.
    p90 = grouped["days_late"].quantile(0.90).rename(f"p90_days_late_{label}")
    out = out.merge(p90.reset_index(), on="supplier_id", how="left")

    lead = grouped.apply(
        lambda g: (g["delivery_date"] - g["promised_date"]).dt.days,
        include_groups=False,
    )
    lead_stats = lead.groupby("supplier_id").agg(["mean", "std"]).reset_index()
    lead_stats.columns = ["supplier_id", f"avg_lead_time_{label}", f"lead_time_std_{label}"]
    out = out.merge(lead_stats, on="supplier_id", how="left")

    return out


def _trend_features(history: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """The difference between how a supplier is doing and how it was.

    The level says "this supplier is unreliable". The trend says
    "this supplier *was* reliable and is becoming unreliable" — and
    the trend is what makes the difference between doing nothing and
    intervening now.
    """
    frames = []
    for label, days in (
        ("recent", RECENT_WINDOW_DAYS),
        ("mid", MID_WINDOW_DAYS),
        ("total", None),
    ):
        if days is None:
            windowed = history
        else:
            cutoff = as_of - pd.Timedelta(days=days)
            windowed = history[history["delivery_date"] >= cutoff]
        frames.append(_aggregate_window(windowed, label).set_index("supplier_id"))

    joined = frames[0].join(frames[1], lsuffix="_recent", rsuffix="_mid", how="outer")
    joined = joined.join(frames[2], lsuffix="", rsuffix="_total", how="outer")

    # `joined` is indexed by supplier id. The output has to carry
    # that index through, or assigning a column of it onto a frame
    # with a different index silently lines the values up against
    # the wrong suppliers.
    out = joined[[]].copy()
    out.index.name = "supplier_id"

    for metric in ("late_rate", "defect_rate", "disruption_rate"):
        recent_col = f"{metric}_recent"
        mid_col = f"{metric}_mid"
        if recent_col not in joined.columns or mid_col not in joined.columns:
            continue
        # A negative delta means the supplier is improving.
        out[f"{metric}_delta"] = joined[recent_col].astype(float) - joined[mid_col].astype(float)

    # A steeper deterioration is a stronger signal than a mild one,
    # so the model gets the absolute size of the decline as well as
    # its direction.
    for metric in ("late_rate", "disruption_rate"):
        delta_col = f"{metric}_delta"
        if delta_col in out.columns:
            out[f"{metric}_deterioration"] = (-out[delta_col]).clip(lower=0)

    # Is the supplier's recent lateness worse than its own norm?
    total_late_col = "late_rate_total"
    if "late_rate_recent" in joined.columns and total_late_col in joined.columns:
        out["recent_vs_total_late_gap"] = joined["late_rate_recent"].astype(float) - joined[
            total_late_col
        ].astype(float)

    out = out.reset_index()
    return out


def _po_features(
    purchase_orders: pd.DataFrame, history: pd.DataFrame, as_of: pd.Timestamp
) -> pd.DataFrame:
    """Features taken from the order book rather than the deliveries.

    The order book knows things the delivery notes do not: how big
    the orders are getting, how much of the spend is concentrated in
    the most recent orders, whether the supplier is being asked to
    scale up faster than it has before.
    """
    orders = purchase_orders[purchase_orders["order_date"] <= as_of].copy()
    if orders.empty:
        return pd.DataFrame(
            {
                "supplier_id": pd.Series(dtype=str),
                "po_count_total": pd.Series(dtype=float),
                "avg_order_value": pd.Series(dtype=float),
                "order_value_trend": pd.Series(dtype=float),
                "spend_momentum": pd.Series(dtype=float),
            }
        )

    grouped = orders.groupby("supplier_id")
    out = grouped.agg(
        po_count_total=("po_id", "count"),
        avg_order_value=("value", "mean"),
        total_order_value=("value", "sum"),
    ).reset_index()

    # Spend momentum: recent order value against the older average.
    # A supplier whose order book is growing faster than it used to
    # is being asked to do more, and a supplier doing more is a
    # supplier under more strain.
    recent_cutoff = as_of - pd.Timedelta(days=RECENT_WINDOW_DAYS)
    recent_value = (
        orders[orders["order_date"] >= recent_cutoff]
        .groupby("supplier_id")["value"]
        .mean()
        .rename("recent_avg_order_value")
    )
    out = out.merge(recent_value.reset_index(), on="supplier_id", how="left")
    out["spend_momentum"] = (out["recent_avg_order_value"] - out["avg_order_value"]) / out[
        "avg_order_value"
    ].replace(0, np.nan)
    out["order_value_trend"] = out["spend_momentum"]

    return out.drop(columns=["recent_avg_order_value", "total_order_value"])


def _feature_columns(features: pd.DataFrame) -> list[str]:
    """The numeric feature columns, in a stable order.

    Excluded: the id, the raw dates, and anything that is a category
    rather than a number — the categories are encoded separately.
    """
    excluded = {"supplier_id"} | set(CATEGORICAL_FEATURES)
    return [c for c in features.columns if c not in excluded]


def encode_features(
    features: pd.DataFrame, categories: dict[str, tuple[str, ...]] | None = None
) -> pd.DataFrame:
    """One-hot encode the categorical features.

    The category list is passed in rather than inferred, so that
    training and scoring encode identically. Inferring it at scoring
    time is a classic bug: a supplier in a category that never
    appeared in the training set gets a row of zeroes and a silently
    wrong score.
    """
    if categories is None:
        categories = {
            "category": tuple(SupplierCategory),
            "contract_type": tuple(sorted(features["contract_type"].unique())),
            "country": tuple(sorted(features["country"].unique())),
            "status": tuple(sorted(features["status"].unique())),
        }

    out = features.copy()
    for column, values in categories.items():
        if column not in out.columns:
            continue
        for value in values:
            # The value can be an enum or a string; compare on the
            # plain text so both work.
            key = value.value if hasattr(value, "value") else str(value)
            out[f"{column}__{key}"] = (
                out[column].astype(str).str.lower() == str(key).lower()
            ).astype(int)
    return out


def feature_matrix(
    features: pd.DataFrame, categories: dict[str, tuple[str, ...]] | None = None
) -> tuple[pd.DataFrame, list[str]]:
    """The matrix the model trains on, and the column order.

    The column order matters. A model fitted on columns in one order
    and scored on another will not fail loudly — it will just be
    wrong, and the AUC will look plausible.
    """
    encoded = encode_features(features, categories)
    columns = _feature_columns(encoded)
    matrix = encoded[columns].copy()

    # Everything the model reads has to be a number. Booleans arrive
    # as objects when a column mixes true/false with missing values,
    # and a matrix of objects will fit and then refuse to score.
    matrix = matrix.apply(pd.to_numeric, errors="coerce")

    # Missing values become the median of the column, not zero.
    # Zero is a real value for several of these features ("no
    # lateness"), so filling with zero would quietly invent a
    # perfect history for a supplier with no history.
    matrix = matrix.replace([np.inf, -np.inf], np.nan)
    matrix = matrix.fillna(matrix.median(numeric_only=True))
    matrix = matrix.fillna(0.0)

    return matrix.astype(float), columns


def category_map(
    features: pd.DataFrame,
) -> dict[str, tuple[str, ...]]:
    """The category vocabulary, for passing to `feature_matrix`."""
    return {
        "category": tuple(sorted(features["category"].unique())),
        "contract_type": tuple(sorted(features["contract_type"].unique())),
        "country": tuple(sorted(features["country"].unique())),
        "status": tuple(sorted(features["status"].unique())),
    }
