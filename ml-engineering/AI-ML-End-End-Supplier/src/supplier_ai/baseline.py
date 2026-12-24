"""The baseline the risk model has to beat.

A model that cannot beat "always predict the base rate" is not a
model. It is a rounding error.

The baselines here are the ones a buying team would actually use, and
they are deliberately simple, because that is what makes them hard
to beat:

**The base rate.** Predict the fraction of suppliers that are
disrupted, for everybody. The AUC of this is 0.5 by definition, and
its Brier score is the score of a coin flip that always guesses the
same way.

**Recent disruption rate.** Score each supplier by the proportion of
its recent deliveries that were disrupted. This is the "eyeball the
last quarter" heuristic, and it is what most teams actually do.

**The status field.** Score each supplier by its status — a supplier
on credit hold scores high, one on probation scores middling, one
active scores low. This is the "read the ERP" heuristic.

**Logistic regression on everything.** The same features, a linear
model. This is the one that matters most, because it is what a
reasonable person would reach for, and if the boosted tree cannot
beat it then the extra complexity is not earning its keep.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import build_supplier_features, category_map, feature_matrix


@dataclass(frozen=True)
class BaselineResult:
    """How one baseline did."""

    name: str
    roc_auc: float
    average_precision: float
    brier_score: float

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "roc_auc": round(self.roc_auc, 4),
            "average_precision": round(self.average_precision, 4),
            "brier_score": round(self.brier_score, 4),
        }


def _split_indices(
    target: np.ndarray, test_size: float, random_state: int
) -> tuple[np.ndarray, np.ndarray]:
    """The train and test indices for a given split.

    This lives here rather than being duplicated in the risk model,
    because the model and the baselines have to be evaluated on the
    *same* suppliers. Two splits that differ by one supplier make
    the comparison noise, and the conclusion wrong.

    A book too small to split is a special case, and it is handled
    here rather than by letting the splitter raise. A caller who
    hands over two suppliers and gets a stack trace learns nothing;
    a caller who gets a book with one supplier scored and no
    evaluation can use the score. So the split degrades: with too few
    suppliers to hold any out, everything is training data and the
    test set is empty.
    """
    indices = np.arange(len(target))

    if len(indices) < 4:
        # Too small to hold anything out. Train on everything, and
        # leave the evaluation set empty rather than raising.
        return indices, np.array([], dtype=int)

    try:
        train_index, test_index = train_test_split(
            indices,
            test_size=test_size,
            random_state=random_state,
            stratify=target,
        )
    except ValueError:
        # Stratification failed: too few members of the minority
        # class to split. Fall back to an unstratified split, which
        # is worse but is better than nothing.
        train_index, test_index = train_test_split(
            indices,
            test_size=test_size,
            random_state=random_state,
        )
    return train_index, test_index


def _metrics(name: str, y_true: np.ndarray, probabilities: np.ndarray) -> BaselineResult:
    """Score one baseline."""
    if len(np.unique(y_true)) < 2:
        roc_auc = float("nan")
        average_precision = float("nan")
    else:
        roc_auc = float(roc_auc_score(y_true, probabilities))
        average_precision = float(average_precision_score(y_true, probabilities))
    return BaselineResult(
        name=name,
        roc_auc=roc_auc,
        average_precision=average_precision,
        brier_score=float(brier_score_loss(y_true, probabilities)),
    )


def run_baselines(
    deliveries: pd.DataFrame,
    suppliers: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    labels: pd.DataFrame,
    as_of: pd.Timestamp,
    test_size: float = 0.40,
    random_state: int = 42,
) -> list[BaselineResult]:
    """Run every baseline on the same split as the risk model.

    The split is identical — same seed, same size — so the numbers
    are comparable. A baseline evaluated on a different split than
    the model it is meant to be compared against is not a baseline,
    it is a distraction.
    """
    features = build_supplier_features(deliveries, suppliers, purchase_orders, pd.Timestamp(as_of))
    merged = features.merge(labels, on="supplier_id", how="inner")
    categories = category_map(features)
    matrix, columns = feature_matrix(features, categories)

    matrix = matrix.reset_index(drop=True)
    matrix["supplier_id"] = merged["supplier_id"].astype(str).values
    matrix = matrix.set_index("supplier_id")
    matrix = matrix.loc[merged["supplier_id"].astype(str).values]

    target = merged["disrupted"].astype(int).values

    train_index, test_index = _split_indices(target, test_size, random_state)
    x_train = matrix.values[train_index]
    x_test = matrix.values[test_index]
    y_train = target[train_index]
    y_test = target[test_index]

    results: list[BaselineResult] = []

    # 1. The base rate. Everybody gets the training base rate.
    base_rate = float(np.mean(y_train))
    results.append(_metrics("Always the base rate", y_test, np.full(len(y_test), base_rate)))

    # 2. Recent disruption rate — the eyeball heuristic.
    #
    # The split has to be the *same* split the model was trained on,
    # otherwise the two are being compared on different data and the
    # comparison means nothing. So the indices come from the model's
    # split rather than a fresh one.
    recent_column = "disruption_rate_recent"
    if recent_column in matrix.columns:
        from sklearn.isotonic import IsotonicRegression

        values = matrix[recent_column].values
        train_index, test_index = _split_indices(target, test_size, random_state)

        x_train_recent = values[train_index]
        x_test_recent = values[test_index]
        y_train_recent = target[train_index]

        # The rate itself is the score; a one-line isotonic fit turns
        # it into a probability. Fitting the mapping on the training
        # split (rather than hand-picking a rescaling) keeps this an
        # honest competitor rather than a straw man.
        calibrator = IsotonicRegression(out_of_bounds="clip")
        calibrator.fit(x_train_recent, y_train_recent)
        recent_probabilities = calibrator.predict(x_test_recent)
        results.append(_metrics("Recent disruption rate", y_test, recent_probabilities))

    # 3. The ERP status field — the read-the-screen heuristic.
    status_scores = {
        "active": 0.10,
        "onboarding": 0.20,
        "dormant": 0.45,
        "under_review": 0.55,
        "on_probation": 0.70,
        "credit_hold": 0.90,
    }
    if "status" in merged.columns:
        status_values = merged["status"].astype(str).str.lower().map(status_scores)
        status_values = status_values.fillna(base_rate).values
        status_test = status_values[test_index]
        results.append(_metrics("ERP status field", y_test, status_test))

    # 4. Logistic regression on the same features.
    pipeline = Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "model",
                LogisticRegression(
                    max_iter=2000, class_weight="balanced", random_state=random_state
                ),
            ),
        ]
    )
    pipeline.fit(x_train, y_train)
    logistic_probabilities = pipeline.predict_proba(x_test)[:, 1]
    results.append(_metrics("Logistic regression", y_test, logistic_probabilities))

    return results


def compare(model_metrics: dict, baselines: list[BaselineResult]) -> pd.DataFrame:
    """Put the model and the baselines in one table.

    The table is the argument. Whether the model is worth its
    complexity is a question about this table, not about the model's
    own opinion of itself.
    """
    rows = [
        {
            "model": "Gradient-boosted risk model",
            "roc_auc": model_metrics.get("roc_auc", float("nan")),
            "average_precision": model_metrics.get("average_precision", float("nan")),
            "brier_score": model_metrics.get("brier_score", float("nan")),
        }
    ]
    for baseline in baselines:
        rows.append(
            {
                "model": baseline.name,
                "roc_auc": baseline.roc_auc,
                "average_precision": baseline.average_precision,
                "brier_score": baseline.brier_score,
            }
        )
    return pd.DataFrame(rows)
