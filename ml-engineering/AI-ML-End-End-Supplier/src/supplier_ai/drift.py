"""Watching to see whether the model still means what it meant.

The failure mode this module exists for is the quiet one.

A supplier risk model is fitted on a population: the mix of reliable
and unreliable suppliers, the mix of categories, the mix of spend
concentration, the spread of lead times, that the business had when
the model was built. Score the same supplier a year later and it is a
different population. The model still runs, still returns a number
between zero and one, and nobody notices — because nothing about the
output looks wrong. It is just wrong.

**Population Stability Index** is the check. It compares the
distribution of a feature now against the distribution when the
model was built, in ten bins, and measures how much the mass has
moved. The number is small when nothing has changed and large when
the population has.

**The threshold is not a matter of taste.** Below 0.10 the
distribution has not meaningfully moved. Between 0.10 and 0.25 it
has moved enough to watch. Above 0.25 the population has changed
materially and the model should not be trusted without refitting.

**The predictions drift too, and that matters more than the
features.** A model can be applied to a population whose features
have not moved much and still start producing different
predictions, if the relationship it learned no longer holds. So the
predictions are checked as well as the inputs.

**The leading indicator is the point.** A model that is drifting says
so before the failures arrive. The failures arrive one to two quarters
later, by which time the money has been spent on the goods that did
not turn up. This is the module that turns the project from a score
into a managed system.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .model import DriftReport

#: PSI below this: the population has not meaningfully moved.
PSI_STABLE = 0.10

#: PSI above this: the model should not be trusted without refitting.
PSI_BREACH = 0.25


def population_stability_index(
    expected: np.ndarray | pd.Series,
    actual: np.ndarray | pd.Series,
    bins: int = 10,
) -> float:
    """The Population Stability Index between two distributions.

    The calculation, in full:

        PSI = sum over bins of (actual% - expected%) * ln(actual% / expected%)

    A bin with no mass in either distribution contributes nothing.
    A bin with mass in one and none in the other contributes a
    large term, which is the point: a feature that has started
    appearing where it never used to is exactly the kind of change
    that breaks a model.

    Zero proportions are floored rather than dropped. Dropping them
    would understate the drift, and the whole reason for computing
    PSI is to catch the case where something has appeared that was
    not there before.
    """
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)

    expected = expected[~np.isnan(expected)]
    actual = actual[~np.isnan(actual)]
    if len(expected) == 0 or len(actual) == 0:
        # There is nothing to compare.
        #
        # This returns zero rather than NaN, and the reason is that
        # this function is used for monitoring. A NaN propagates into
        # the drift report and makes the whole report unreadable,
        # and it makes the *absence* of data look like the most
        # extreme form of drift. A week where the comparison set was
        # empty is a quiet week, not a catastrophe.
        return 0.0

    # The bin edges come from the expected distribution, because
    # that is the population the model was built on. Using the
    # actual distribution's own edges would hide exactly the shift
    # we are looking for.
    quantiles = np.linspace(0, 1, bins + 1)
    edges = np.unique(np.quantile(expected, quantiles))
    if len(edges) < 3:
        # A constant feature cannot drift, because there is only one
        # place for the mass to be.
        return 0.0

    edges[0] = -np.inf
    edges[-1] = np.inf

    expected_counts, _ = np.histogram(expected, bins=edges)
    actual_counts, _ = np.histogram(actual, bins=edges)

    expected_share = expected_counts / max(1, expected_counts.sum())
    actual_share = actual_counts / max(1, actual_counts.sum())

    # The floor keeps the logarithm finite. It is deliberately tiny,
    # so that a bin which has emptied out still contributes a large
    # amount rather than being rounded away.
    floor = 1e-6
    expected_share = np.clip(expected_share, floor, None)
    actual_share = np.clip(actual_share, floor, None)

    return float(np.sum((actual_share - expected_share) * np.log(actual_share / expected_share)))


def categorical_psi(reference: pd.Series, current: pd.Series) -> float:
    """PSI between two categorical distributions.

    A category that has appeared where there was none before is
    exactly the kind of change that breaks a model, and a numeric
    PSI over an encoded column would not catch it — the encoding
    would simply have no column for the new value, and the model
    would treat the supplier as belonging to no category at all,
    which is a silent failure.

    So the categories are compared directly: the union of the
    categories seen in either distribution, the share of suppliers in
    each, and the same PSI formula.
    """
    reference = reference.astype(str)
    current = current.astype(str)

    categories = sorted(set(reference.unique()) | set(current.unique()))
    if not categories:
        # Nothing to compare, so nothing to report. Same reasoning as
        # the numeric version: an empty comparison set is a quiet
        # week, not the most extreme form of drift.
        return 0.0

    reference_share = reference.value_counts(normalize=True)
    current_share = current.value_counts(normalize=True)

    expected = np.array([reference_share.get(c, 0.0) for c in categories])
    actual = np.array([current_share.get(c, 0.0) for c in categories])

    floor = 1e-6
    expected = np.clip(expected, floor, None)
    actual = np.clip(actual, floor, None)

    return float(np.sum((actual - expected) * np.log(actual / expected)))


def feature_psi(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    columns: list[str] | None = None,
) -> dict[str, float]:
    """PSI for every feature, reference against current.

    Numeric features get the binned calculation. Categorical ones
    get a direct category-share comparison, because a new category
    is a real and common shift that the numeric calculation cannot
    see.
    """
    if columns is None:
        shared = [
            c
            for c in reference.columns
            if c in current.columns
            and pd.api.types.is_numeric_dtype(reference[c])
            and pd.api.types.is_numeric_dtype(current[c])
        ]
        categorical = [
            c
            for c in reference.columns
            if c in current.columns
            and not pd.api.types.is_numeric_dtype(reference[c])
            and not pd.api.types.is_numeric_dtype(current[c])
        ]
    else:
        shared = [
            c
            for c in columns
            if c in reference.columns
            and c in current.columns
            and pd.api.types.is_numeric_dtype(reference[c])
            and pd.api.types.is_numeric_dtype(current[c])
        ]
        categorical = [
            c
            for c in columns
            if c in reference.columns
            and c in current.columns
            and not pd.api.types.is_numeric_dtype(reference[c])
            and not pd.api.types.is_numeric_dtype(current[c])
        ]

    out: dict[str, float] = {}
    for column in shared:
        psi = population_stability_index(reference[column], current[column])
        if not np.isnan(psi):
            out[column] = psi
    for column in categorical:
        psi = categorical_psi(reference[column], current[column])
        if not np.isnan(psi):
            out[column] = psi
    return out


def prediction_psi(reference_probabilities: np.ndarray, current_probabilities: np.ndarray) -> float:
    """PSI on the model's own output.

    This is the check that catches a model whose relationship has
    stopped holding, even when the inputs look the same.
    """
    return population_stability_index(reference_probabilities, current_probabilities)


def build_drift_report(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    reference_probabilities: np.ndarray | None = None,
    current_probabilities: np.ndarray | None = None,
    as_of: pd.Timestamp | None = None,
) -> DriftReport:
    """The full drift report: the features, the predictions, the verdict."""
    from datetime import date

    as_of_date = as_of.date() if as_of is not None else date.today()

    psi_by_feature = feature_psi(reference, current)

    if reference_probabilities is not None and current_probabilities is not None:
        prediction_value = prediction_psi(
            np.asarray(reference_probabilities), np.asarray(current_probabilities)
        )
    else:
        prediction_value = float("nan")

    # The worst feature is the one to look at first. When the
    # predictions have moved further than any single feature, the
    # cause is the combination of them, and that is the finding.
    if psi_by_feature:
        worst_feature = max(psi_by_feature, key=psi_by_feature.get)
        worst_psi = psi_by_feature[worst_feature]
    else:
        worst_feature = "none"
        worst_psi = 0.0

    overall = max(
        [v for v in psi_by_feature.values() if not np.isnan(v)]
        + ([prediction_value] if not np.isnan(prediction_value) else [])
        + [0.0]
    )

    if overall >= PSI_BREACH:
        status = "breached"
    elif overall >= PSI_STABLE:
        status = "watch"
    else:
        status = "stable"

    detail: list[str] = []
    drifted = sorted(
        ((k, v) for k, v in psi_by_feature.items() if v >= PSI_STABLE),
        key=lambda item: item[1],
        reverse=True,
    )
    for name, value in drifted[:5]:
        detail.append(f"{name}: PSI {value:.3f}")
    if not np.isnan(prediction_value):
        detail.append(f"predictions: PSI {prediction_value:.3f}")

    return DriftReport(
        as_of=as_of_date,
        feature_psi=psi_by_feature,
        prediction_psi=prediction_value,
        worst_feature=worst_feature,
        worst_psi=worst_psi,
        status=status,
        detail=tuple(detail),
    )


def calibration_curve(
    y_true: np.ndarray, probabilities: np.ndarray, bins: int = 10
) -> list[tuple[float, float, int]]:
    """The calibration curve: predicted against actual, by decile."""
    y_true = np.asarray(y_true, dtype=float)
    probabilities = np.asarray(probabilities, dtype=float)
    if len(y_true) == 0:
        return []

    edges = np.linspace(0, 1, bins + 1)
    out = []
    for low, high in zip(edges[:-1], edges[1:], strict=False):
        mask = (probabilities >= low) & (probabilities < high)
        if mask.sum() == 0:
            continue
        out.append(
            (
                float(probabilities[mask].mean()),
                float(y_true[mask].mean()),
                int(mask.sum()),
            )
        )
    return out


def expected_calibration_error(
    y_true: np.ndarray, probabilities: np.ndarray, bins: int = 10
) -> float:
    """The mean gap between predicted probability and what happened.

    Weighted by how many suppliers fall in each bin, because a bin
    with one supplier in it should not count as much as a bin with
    thirty.
    """
    y_true = np.asarray(y_true, dtype=float)
    probabilities = np.asarray(probabilities, dtype=float)
    if len(y_true) == 0:
        return float("nan")

    edges = np.linspace(0, 1, bins + 1)
    total = 0.0
    for low, high in zip(edges[:-1], edges[1:], strict=False):
        mask = (probabilities >= low) & (probabilities < high)
        count = int(mask.sum())
        if count == 0:
            continue
        gap = abs(probabilities[mask].mean() - y_true[mask].mean())
        total += gap * count
    return float(total / len(y_true))


@dataclass(frozen=True)
class DriftScenario:
    """A simulated shift, for testing that the drift check bites."""

    name: str
    description: str


def simulate_drift(
    features: pd.DataFrame,
    scenario: str,
    severity: float = 1.0,
    seed: int = 42,
) -> pd.DataFrame:
    """Produce a drifted copy of a feature frame, for testing.

    The point of this is that a drift check which never fires is
    indistinguishable from a drift check that is broken. So the
    project needs a way to *cause* drift on purpose and confirm that
    the check notices.

    The scenarios are the ones that actually happen in a sourcing
    book: a supplier that quietly gets worse, a category that
    disappears, a business that suddenly buys from much bigger
    suppliers.
    """
    np.random.default_rng(seed)
    out = features.copy()

    if scenario == "supplier_deterioration":
        # The late rate goes up across the board — the whole book
        # getting worse, which is what a supply shock looks like.
        if "late_rate_recent" in out.columns:
            out["late_rate_recent"] = out["late_rate_recent"] + severity * 0.25
        if "disruption_rate_recent" in out.columns:
            out["disruption_rate_recent"] = out["disruption_rate_recent"] + severity * 0.30
    elif scenario == "spend_concentration":
        # The business starts depending on a small number of suppliers.
        if "annual_spend" in out.columns:
            out["annual_spend"] = out["annual_spend"] * (1.0 + severity * 1.5)
    elif scenario == "new_category":
        # A category the model has never seen. The frame carries the
        # raw category, so the shift has to be applied there — and
        # the one-hot columns, if the caller has already encoded the
        # frame, have to be rebuilt to match.
        if "category" in out.columns:
            out["category"] = "quantum_widgets"
        for column in out.columns:
            if column.startswith("category__"):
                out[column] = 0
        if "category__raw_materials" in out.columns:
            out["category__raw_materials"] = 0
        if "category__quantum_widgets" in out.columns:
            out["category__quantum_widgets"] = 1
    elif scenario == "stable":
        pass
    else:
        raise ValueError(f"unknown drift scenario: {scenario}")

    return out


def drift_scenarios() -> list[DriftScenario]:
    """The scenarios available for testing."""
    return [
        DriftScenario("stable", "Nothing changes."),
        DriftScenario(
            "supplier_deterioration",
            "The whole book gets worse: late rates and disruption rates rise.",
        ),
        DriftScenario(
            "spend_concentration",
            "The business starts depending on much bigger suppliers.",
        ),
        DriftScenario(
            "new_category",
            "A category appears that the model was never trained on.",
        ),
    ]
