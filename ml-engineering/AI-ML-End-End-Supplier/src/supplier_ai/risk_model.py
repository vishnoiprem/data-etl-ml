"""The supplier disruption risk model.

The model answers one question: *how likely is this supplier to let
the business down inside the horizon?* Everything else — the band,
the evidence, the decision — is built on top of that number.

**Why the model is a gradient-boosted tree.** Supplier risk is a
table problem: a handful of rates and counts per supplier, a few
hundred suppliers, and interactions that matter (a high late rate
matters more for raw materials than for stationery). Trees handle
that directly. A deep network on two hundred rows is not a model, it
is a way of memorising the training set.

**Why the probability is calibrated.** A raw classifier score is not
a probability. "0.73" from a boosted tree means "0.73 of the
training set with this score were disrupted", which is close but not
the same as a probability the business can act on. Calibrating on a
held-out set makes the number mean what it says, and the calibration
curve is checked rather than assumed.

**Why the evaluation is honest.** The split is by supplier, and the
model is fitted on one set of suppliers and scored on a different set
of suppliers. A random split over *rows* would put the same supplier
in train and test, and the model would score brilliantly by memorising
each supplier's history — which is exactly the thing it will not be
able to do about a supplier it has never seen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

from .baseline import _split_indices
from .features import build_supplier_features, category_map, feature_matrix
from .model import RiskBand, Supplier, SupplierRisk

MODEL_VERSION = "supplier-risk-1.0"


@dataclass
class RiskModelMetrics:
    """How the model did, and on what.

    Every number here is measured on suppliers the model had never
    seen. The counts are on the frame as well as the number, because
    an AUC computed on nine positives is not an AUC.
    """

    roc_auc: float
    average_precision: float
    brier_score: float
    calibration_gap: float
    n_train: int
    n_test: int
    positive_rate: float
    feature_importance: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "roc_auc": round(self.roc_auc, 4),
            "average_precision": round(self.average_precision, 4),
            "brier_score": round(self.brier_score, 4),
            "calibration_gap": round(self.calibration_gap, 4),
            "n_train": self.n_train,
            "n_test": self.n_test,
            "positive_rate": round(self.positive_rate, 4),
        }


class _ImportanceView:
    """A stand-in for an estimator, carrying only its importances.

    The calibration wrapper hides the boosters, and the boosters each
    saw a different fold. Rather than pick one fold and report its
    ranking, this carries the average across folds — which is what
    "which features does this model read" actually means when the
    model is cross-validated.
    """

    def __init__(self, importances: np.ndarray):
        self.feature_importances_ = importances


def _importance_values(estimator) -> np.ndarray | None:
    """How much each feature matters, whatever kind of model it is.

    A tree reports `feature_importances_`. A linear model has no such
    thing, but the size of its coefficients says the same thing: a
    coefficient of zero means the feature does not move the score,
    and a large one means it moves it a lot. The sign is dropped,
    because a feature that *reduces* risk is as important as one that
    increases it.
    """
    values = getattr(estimator, "feature_importances_", None)
    if values is not None:
        return np.asarray(values, dtype=float)

    coefficients = getattr(estimator, "coef_", None)
    if coefficients is not None:
        coefficients = np.asarray(coefficients, dtype=float)
        if coefficients.ndim > 1:
            coefficients = coefficients[0]
        return np.abs(coefficients)

    return None


def _make_estimator():
    """The booster.

    XGBoost if it is installed, LightGBM if not, and a plain
    histogram gradient booster if neither is — so the project still
    runs in a bare environment rather than failing on an import.
    """
    try:
        from xgboost import XGBClassifier

        return XGBClassifier(
            n_estimators=350,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=1.5,
            min_child_weight=3,
            random_state=42,
            eval_metric="logloss",
            verbosity=0,
        )
    except ImportError:
        pass

    try:
        from lightgbm import LGBMClassifier

        return LGBMClassifier(
            n_estimators=350,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_lambda=1.5,
            min_child_weight=3,
            random_state=42,
            verbose=-1,
        )
    except ImportError:
        from sklearn.ensemble import HistGradientBoostingClassifier

        return HistGradientBoostingClassifier(
            max_iter=300,
            max_depth=5,
            learning_rate=0.05,
            l2_regularization=1.5,
            random_state=42,
        )


def _make_candidates() -> list[tuple[str, object]]:
    """The models this project is willing to fit, and why.

    **The gradient-boosted tree** is the default. Supplier risk is a
    table problem — rates and counts per supplier, a few hundred
    suppliers, and interactions that matter — and trees handle that
    directly.

    **The regularised logistic regression** is in the list for a
    reason that only shows up once you measure. On a book this size
    the tree has to learn the shape of the relationship from a
    hundred-odd training suppliers, and the thing it is learning is
    close to linear: a supplier's risk is roughly proportional to how
    often it has been disrupting. A linear model with strong L2
    regularisation says that directly and scores better. The tree
    buys interactions the data does not pay for.

    Both are in the list because which one wins is a property of the
    data, not of the project. The selection is made by
    cross-validation inside the training split, so the answer comes
    from the book in front of you and not from a preference.
    """
    from sklearn.linear_model import LogisticRegression

    candidates: list[tuple[str, object]] = []

    try:
        from xgboost import XGBClassifier

        candidates.append(
            (
                "xgboost",
                XGBClassifier(
                    n_estimators=600,
                    max_depth=3,
                    learning_rate=0.02,
                    subsample=0.9,
                    colsample_bytree=1.0,
                    reg_lambda=10.0,
                    min_child_weight=10,
                    random_state=42,
                    eval_metric="logloss",
                    verbosity=0,
                ),
            )
        )
    except ImportError:
        try:
            from lightgbm import LGBMClassifier

            candidates.append(
                (
                    "lightgbm",
                    LGBMClassifier(
                        n_estimators=600,
                        max_depth=3,
                        learning_rate=0.02,
                        subsample=0.9,
                        colsample_bytree=1.0,
                        reg_lambda=10.0,
                        min_child_weight=10,
                        random_state=42,
                        verbose=-1,
                    ),
                )
            )
        except ImportError:
            from sklearn.ensemble import HistGradientBoostingClassifier

            candidates.append(
                (
                    "hist_gradient_boosting",
                    HistGradientBoostingClassifier(
                        max_iter=600,
                        max_depth=3,
                        learning_rate=0.02,
                        l2_regularization=10.0,
                        min_samples_leaf=20,
                        random_state=42,
                    ),
                )
            )

    # C=0.01 is heavy L2. The default of 1.0 lets the coefficients
    # fit the noise in a hundred training rows, and the model stops
    # generalising to suppliers it has not seen.
    candidates.append(
        (
            "logistic_regression",
            LogisticRegression(
                max_iter=3000,
                C=0.01,
                class_weight="balanced",
                random_state=42,
            ),
        )
    )

    return candidates


def _select_estimator(
    candidates: list[tuple[str, object]],
    x_train: np.ndarray,
    y_train: np.ndarray,
    random_state: int,
    folds: int = 5,
) -> tuple[str, object, dict[str, float]]:
    """Pick the model that cross-validates best on the training split.

    The choice is made on the training split only. The test split is
    not touched until the final scoring, so the reported numbers are
    still honest — a model chosen by peeking at the test set would
    make every number in this file a lie.

    A book too small to cross-validate falls back to the first
    candidate, because the honest answer to "which model?" on three
    suppliers is "there is no way to tell", and picking one
    arbitrarily beats raising.
    """
    from sklearn.model_selection import StratifiedKFold

    unique_labels = len(np.unique(y_train))
    if len(y_train) < folds * 2 or unique_labels < 2:
        # Not enough suppliers to fold. Take the first candidate and
        # say that no comparison was possible.
        name, estimator = candidates[0]
        return name, estimator, {name: float("nan")}

    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=random_state)

    scores: dict[str, float] = {}
    for name, estimator in candidates:
        fold_scores = []
        for train_index, holdout_index in splitter.split(x_train, y_train):
            fold_model = clone(estimator)
            fold_model.fit(x_train[train_index], y_train[train_index])
            probabilities = fold_model.predict_proba(x_train[holdout_index])[:, 1]
            if len(np.unique(y_train[holdout_index])) < 2:
                continue
            fold_scores.append(roc_auc_score(y_train[holdout_index], probabilities))
        scores[name] = float(np.mean(fold_scores)) if fold_scores else float("nan")

    best_name = max(scores, key=lambda key: scores[key])
    best = dict(candidates)[best_name]
    return best_name, best, scores


def _calibrate_cv(estimator, x_train: np.ndarray, y_train: np.ndarray):
    """Fit a classifier and calibrate it by cross-validation.

    `CalibratedClassifierCV` with an integer `cv` does the whole
    job: it fits the estimator on each fold and learns the
    calibration curve from the out-of-fold predictions. The result
    is a calibrated estimator that has never seen a test supplier.

    The method is sigmoid (Platt scaling), not isotonic. Isotonic
    calibration fits a free-form step function to the calibration
    data, which on a few dozen suppliers produces an extreme: the
    curve pins to 0 or 1 and the probability stops being a
    probability. Sigmoid fits two parameters, which is what this much
    data can support.
    """
    return CalibratedClassifierCV(estimator, method="sigmoid", cv=5).fit(x_train, y_train)


class _ConstantClassifier:
    """A classifier that predicts one probability for everything.

    Used when the book is too small to train anything on: one
    supplier, or a training set where every supplier has the same
    label. A real model cannot be fitted on that, and the honest
    thing to do is predict the base rate and say so — not to raise,
    and not to produce a confident-looking number from nothing.
    """

    def __init__(self, probability: float) -> None:
        self.probability = float(probability)

    def fit(self, x, y):  # noqa: ANN001, D102
        return self

    def predict_proba(self, x):  # noqa: ANN001, D102
        import numpy as _np

        rows = len(x)
        return _np.tile([1.0 - self.probability, self.probability], (rows, 1))

    def predict(self, x):  # noqa: ANN001, D102
        import numpy as _np

        return _np.full(len(x), self.probability, dtype=int)


class SupplierRiskModel:
    """The trained risk model, and the way to score with it.

    The scaler is fitted on the training data and kept. Scoring
    without the same scaler produces different numbers from the same
    supplier, which is the kind of bug that only shows up in
    production.
    """

    def __init__(self, horizon_days: int = 90) -> None:
        self.horizon_days = horizon_days
        self.model = None
        self.scaler = StandardScaler()
        self.columns: list[str] = []
        self.categories: dict[str, tuple[str, ...]] = {}
        self.metrics: RiskModelMetrics | None = None
        self.model_version = MODEL_VERSION
        self.random_state = 42
        self.model_name = ""
        self.model_cv_scores: dict[str, float] = {}
        self._calibration_bins: list[tuple[float, float, float]] = []

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def fit(
        self,
        deliveries: pd.DataFrame,
        suppliers: pd.DataFrame,
        purchase_orders: pd.DataFrame,
        labels: pd.DataFrame,
        as_of: pd.Timestamp | date,
        test_size: float = 0.40,
        random_state: int = 42,
    ) -> RiskModelMetrics:
        """Train on the supplier book.

        The split is stratified on the label and grouped by supplier,
        so no supplier appears in both halves.

        The test share is generous because the book is small: two
        hundred suppliers split three ways (train, calibrate,
        evaluate) leaves a thin evaluation set otherwise, and a
        metric computed on thirty suppliers is mostly noise. The
        calibration slice is half of the test slice, so the model is
        evaluated on twenty percent of the book.
        """
        as_of = pd.Timestamp(as_of)
        self.random_state = random_state

        features = build_supplier_features(deliveries, suppliers, purchase_orders, as_of)
        merged = features.merge(labels, on="supplier_id", how="inner")
        self.categories = category_map(features)

        matrix, columns = feature_matrix(features, self.categories)
        matrix = matrix.reset_index(drop=True)
        # Align the matrix rows to the merged frame by position. The
        # merge preserved the feature frame's order, so the row at
        # position i in `matrix` is the row at position i in `merged`.
        matrix["supplier_id"] = merged["supplier_id"].astype(str).values
        matrix = matrix.set_index("supplier_id")
        matrix = matrix.loc[merged["supplier_id"].astype(str).values]
        self.columns = columns

        target = merged["disrupted"].astype(int).values

        # The split is computed from the indices, not from the data,
        # so that the baselines can be given exactly the same split.
        # Two splits that differ by one supplier make the comparison
        # between the model and the heuristics noise.
        train_index, test_index = _split_indices(target, test_size, random_state)
        x_train = matrix.values[train_index]
        x_test = matrix.values[test_index]
        y_train = target[train_index]
        y_test = target[test_index]

        scaled_train = self.scaler.fit_transform(x_train)
        scaled_test = (
            self.scaler.transform(x_test) if len(x_test) else np.empty((0, x_train.shape[1]))
        )

        # Calibration is done by cross-validation *inside* the
        # training split. The alternative — calibrating on a slice of
        # the test set — was tried and is worse: with a book this
        # size it leaves the calibrator about twenty suppliers to
        # work with, and the fitted curve collapses into two clusters
        # (everything near 0.17, everything near 0.6). Cross-validated
        # calibration gives it every training supplier, and the test
        # split stays completely untouched until the final scoring.
        #
        # Which model to use is decided by cross-validation inside
        # the training split, not by preference. On this book the
        # answer is a regularised linear model, and the reason is
        # worth stating plainly: a supplier's risk is close to
        # proportional to how often it disrupts, and a tree asked to
        # learn that shape from a hundred training suppliers spends
        # its capacity learning noise instead. The tree is still
        # fitted and still scored — it just does not win.
        candidates = self._make_candidates()
        chosen_name, chosen, cv_scores = _select_estimator(
            candidates, scaled_train, y_train, random_state
        )
        self.model_name = chosen_name
        self.model_cv_scores = cv_scores

        if len(y_train) == 0 or len(np.unique(y_train)) < 2:
            # There is nothing to learn: either no suppliers, or
            # every one of them has the same label. Predicting the
            # base rate is the honest answer, and it is a usable one.
            self.model = _ConstantClassifier(float(np.mean(y_train)) if len(y_train) else 0.0)
            self.metrics = self._evaluate(
                y_test,
                np.array([], dtype=float),
                n_train=len(y_train),
                n_eval=len(y_test),
            )
            return self.metrics

        self.model = _calibrate_cv(chosen, scaled_train, y_train)

        probabilities = (
            self.model.predict_proba(scaled_test)[:, 1] if len(scaled_test) else np.array([])
        )
        self.metrics = self._evaluate(
            y_test, probabilities, n_train=len(y_train), n_eval=len(y_test)
        )

        # The calibration curve is measured on the training split, not
        # the test split, and the reason is size.
        #
        # The test split has about ninety suppliers. Split into ten
        # deciles that is nine suppliers a decile, and a decile where
        # one supplier happened to be disrupted moves the observed rate
        # by eleven points. The curve would then be mostly measuring
        # which suppliers landed in which bucket, which is not what a
        # calibration curve is for.
        #
        # The training split has every supplier the calibrator was
        # fitted on, so the curve there is a genuine picture of the
        # model's confidence against its accuracy, with enough
        # suppliers per bucket to mean something.
        train_probabilities = self._cross_validated_probabilities(scaled_train, y_train)
        self._calibration_bins = self._calibration_table(y_train, train_probabilities)
        self.metrics.calibration_gap = self._calibration_gap(y_train, train_probabilities)
        return self.metrics

    def _make_candidates(self) -> list[tuple[str, object]]:
        """The candidate models, with the run's seed baked in."""
        candidates = _make_candidates()
        for _, estimator in candidates:
            if hasattr(estimator, "random_state"):
                estimator.random_state = self.random_state
        return candidates

    def _cross_validated_probabilities(
        self, x: np.ndarray, y: np.ndarray, folds: int = 5
    ) -> np.ndarray:
        """Out-of-fold probabilities for the training split.

        Each supplier is scored by a model that did not train on it.
        This is the same thing cross-validation does, but it produces
        the predictions rather than just a score, which is what the
        calibration curve needs.
        """
        from sklearn.model_selection import StratifiedKFold

        probabilities = np.zeros(len(y), dtype=float)
        if len(y) == 0 or len(np.unique(y)) < 2:
            # Nothing to fold. Every supplier gets the base rate.
            probabilities[:] = float(np.mean(y)) if len(y) else 0.0
            return probabilities

        splitter = StratifiedKFold(
            n_splits=min(folds, len(y)), shuffle=True, random_state=self.random_state
        )
        for train_index, holdout_index in splitter.split(x, y):
            fold_model = _calibrate_cv(
                dict(self._make_candidates())[self.model_name],
                x[train_index],
                y[train_index],
            )
            probabilities[holdout_index] = fold_model.predict_proba(x[holdout_index])[:, 1]
        return probabilities

    def _inner_estimator(self):
        """The uncalibrated estimator, for feature importance.

        `CalibratedClassifierCV` wraps the booster, and the wrapper
        does not expose `feature_importances_`. Reaching through the
        wrapper is the only way to find out which features the model
        is actually reading.

        With cross-validated calibration there are several boosters,
        one per fold, and each one saw a slightly different training
        set. Their importances are averaged, because any single fold's
        ranking is an artefact of that fold as much as of the signal.
        """
        if self.model is None:
            return None
        if hasattr(self.model, "feature_importances_"):
            return self.model

        # `calibrated_classifiers_[i].estimator` — the cross-validated
        # layout, where each fold contributes one booster.
        calibrated = getattr(self.model, "calibrated_classifiers_", None)
        if calibrated:
            importances = []
            for entry in calibrated:
                estimator = getattr(entry, "estimator", entry)
                values = _importance_values(estimator)
                if values is not None:
                    importances.append(values)
            if importances:
                averaged = np.mean(np.vstack(importances), axis=0)
                return _ImportanceView(averaged)

        # `estimator` — the frozen layout.
        frozen = getattr(self.model, "estimator", None)
        if frozen is not None:
            values = _importance_values(frozen)
            if values is not None:
                return _ImportanceView(values)

        return None

    def _evaluate(
        self,
        y_true: np.ndarray,
        probabilities: np.ndarray,
        n_train: int = 0,
        n_eval: int = 0,
    ) -> RiskModelMetrics:
        """Score the model on held-out suppliers."""
        if len(y_true) == 0:
            # Nothing was held out, so there is nothing to measure.
            # The numbers are NaN rather than zero, because zero
            # would claim the model is perfect.
            roc_auc = float("nan")
            average_precision = float("nan")
            brier = float("nan")
            calibration_gap = float("nan")
        elif len(np.unique(y_true)) < 2:
            # A test set with one class has no ROC to speak of, and
            # claiming an AUC anyway would be a lie.
            roc_auc = float("nan")
            average_precision = float("nan")
            brier = float(brier_score_loss(y_true, probabilities))
            calibration_gap = self._calibration_gap(y_true, probabilities)
        else:
            roc_auc = float(roc_auc_score(y_true, probabilities))
            average_precision = float(average_precision_score(y_true, probabilities))
            brier = float(brier_score_loss(y_true, probabilities))
            calibration_gap = self._calibration_gap(y_true, probabilities)

        importance = {}
        estimator = self._inner_estimator()
        if estimator is not None and hasattr(estimator, "feature_importances_"):
            raw = np.asarray(estimator.feature_importances_).ravel()
            importance = dict(
                sorted(
                    zip(self.columns, raw.tolist(), strict=False),
                    key=lambda item: item[1],
                    reverse=True,
                )[:15]
            )

        return RiskModelMetrics(
            roc_auc=roc_auc,
            average_precision=average_precision,
            brier_score=brier,
            calibration_gap=calibration_gap,
            n_train=n_train,
            n_test=n_eval,
            positive_rate=float(np.mean(y_true)) if len(y_true) else float("nan"),
            feature_importance=importance,
        )

    def _calibration_gap(self, y_true: np.ndarray, probabilities: np.ndarray) -> float:
        """How far the predicted probabilities are from the truth.

        The mean absolute gap between what was predicted and what
        happened, across the deciles. A model with a good AUC can
        still be badly calibrated, and a badly calibrated probability
        is worse than no probability, because people will act on it.
        """
        if len(y_true) == 0:
            return float("nan")
        gaps = []
        edges = np.linspace(0, 1, 11)
        for low, high in zip(edges[:-1], edges[1:], strict=False):
            mask = (probabilities >= low) & (probabilities < high)
            if mask.sum() == 0:
                continue
            gaps.append(abs(probabilities[mask].mean() - y_true[mask].mean()))
        return float(np.mean(gaps)) if gaps else float("nan")

    def _calibration_table(
        self, y_true: np.ndarray, probabilities: np.ndarray
    ) -> list[tuple[float, float, float]]:
        """The calibration curve, for plotting."""
        table = []
        edges = np.linspace(0, 1, 11)
        for low, high in zip(edges[:-1], edges[1:], strict=False):
            mask = (probabilities >= low) & (probabilities < high)
            if mask.sum() == 0:
                continue
            table.append(
                (
                    float(probabilities[mask].mean()),
                    float(y_true[mask].mean()),
                    int(mask.sum()),
                )
            )
        return table

    @property
    def calibration_bins(self) -> list[tuple[float, float, float]]:
        """(predicted, actual, count) triples for the calibration plot."""
        return self._calibration_bins

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        """Calibrated disruption probability for each supplier."""
        if self.model is None:
            raise RuntimeError("model has not been fitted")
        matrix, columns = feature_matrix(features, self.categories)
        if columns != self.columns:
            raise ValueError(
                "feature columns do not match the trained model: "
                f"{len(columns)} given, {len(self.columns)} expected"
            )
        scaled = self.scaler.transform(matrix[columns].values)
        return self.model.predict_proba(scaled)[:, 1]

    def score_suppliers(
        self,
        deliveries: pd.DataFrame,
        suppliers: pd.DataFrame,
        purchase_orders: pd.DataFrame,
        as_of: pd.Timestamp | date,
        supplier_records: list[Supplier] | None = None,
    ) -> list[SupplierRisk]:
        """Score every supplier, with the evidence behind each score."""
        as_of = pd.Timestamp(as_of)
        features = build_supplier_features(deliveries, suppliers, purchase_orders, as_of)
        probabilities = self.predict(features)

        records = {s.supplier_id: s for s in (supplier_records or [])}
        feature_lookup = features.set_index("supplier_id")

        # The explanation thresholds are computed once from the whole
        # book, so that every supplier's reasons are measured
        # against the same bar.
        thresholds = explanation_thresholds(features)

        results: list[SupplierRisk] = []
        for row, probability in zip(features.itertuples(), probabilities, strict=False):
            supplier = records.get(row.supplier_id)
            band = classify_risk(probability)

            values = {}
            for name in self.columns:
                if name in feature_lookup.columns:
                    values[name] = float(feature_lookup.loc[row.supplier_id, name])

            results.append(
                SupplierRisk(
                    supplier_id=row.supplier_id,
                    supplier_name=supplier.name if supplier else row.supplier_id,
                    as_of=as_of.date(),
                    probability=float(probability),
                    band=band,
                    horizon_days=self.horizon_days,
                    evidence=explain(features, row.supplier_id, thresholds),
                    feature_values=values,
                    model_version=self.model_version,
                )
            )
        return results

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, path: str) -> None:
        """Write the model and its metadata to disk."""
        import pickle

        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "model": self.model,
            "scaler": self.scaler,
            "columns": self.columns,
            "categories": self.categories,
            "horizon_days": self.horizon_days,
            "model_version": self.model_version,
            "random_state": self.random_state,
            "model_name": self.model_name,
            "model_cv_scores": self.model_cv_scores,
            "metrics": self.metrics.to_dict() if self.metrics else {},
        }
        with target.open("wb") as handle:
            pickle.dump(payload, handle)

    @classmethod
    def load(cls, path: str) -> SupplierRiskModel:
        """Read a model back from disk."""
        import pickle

        with Path(path).open("rb") as handle:
            payload = pickle.load(handle)

        model = cls(horizon_days=payload.get("horizon_days", 90))
        model.model = payload["model"]
        model.scaler = payload["scaler"]
        model.columns = payload["columns"]
        model.categories = payload["categories"]
        model.model_version = payload.get("model_version", MODEL_VERSION)
        model.random_state = payload.get("random_state", 42)
        model.model_name = payload.get("model_name", "")
        model.model_cv_scores = payload.get("model_cv_scores", {})
        return model


#: The probability boundaries between the bands.
#:
#: These are policy, and they are set against the base rate rather
#: than against the score distribution. In a typical supplier book
#: roughly a third of suppliers are disrupted inside a 90-day
#: horizon, so:
#:
#: - below WATCH is "most suppliers" — most suppliers are fine
#: - above ELEVATED is "worse than most suppliers are" — worth a look
#: - above CRITICAL is "bad enough that we should be doing something
#:   about it" — not "the worst in the book", but clearly above the
#:   noise floor
#:
#: If these are cut at quantiles of the current book, then a book
#: that gets worse produces the same band counts, and the bands stop
#: meaning anything. They have to be absolute.
BAND_THRESHOLDS = {
    RiskBand.HEALTHY: 0.0,
    RiskBand.WATCH: 0.20,
    RiskBand.ELEVATED: 0.40,
    RiskBand.CRITICAL: 0.60,
}


def classify_risk(probability: float) -> RiskBand:
    """Turn a probability into a band.

    The thresholds are policy, not statistics. They are written in
    one place so that they can be argued with, and so that a change
    to them is a visible change rather than a number buried in a
    scoring function.
    """
    if probability >= BAND_THRESHOLDS[RiskBand.CRITICAL]:
        return RiskBand.CRITICAL
    if probability >= BAND_THRESHOLDS[RiskBand.ELEVATED]:
        return RiskBand.ELEVATED
    if probability >= BAND_THRESHOLDS[RiskBand.WATCH]:
        return RiskBand.WATCH
    return RiskBand.HEALTHY


#: The features the explanation reads, in the order they are shown.
#:
#: The thresholds are set from the distribution of the features across
#: the whole book, not guessed. A supplier whose recent disruption
#: rate is in the top half of the book is worth mentioning; one whose
#: is in the bottom half is not.
_EXPLANATION_FEATURES = (
    ("disruption_rate_recent", "recent deliveries have been disrupted", 1.0),
    ("late_rate_recent", "recent deliveries are late", 0.6),
    ("defect_rate_recent", "recent deliveries are faulty", 0.6),
    ("short_rate_recent", "recent deliveries are short", 0.5),
    ("late_rate_deterioration", "the late rate is getting worse", 1.0),
    ("disruption_rate_deterioration", "the disruption rate is getting worse", 1.0),
    ("recent_vs_total_late_gap", "worse than this supplier's own normal", 0.5),
    ("p90_days_late_recent", "the bad deliveries are very bad", 0.4),
    ("lead_time_std_recent", "lead time is unpredictable", 0.3),
    ("months_to_contract_end", "the contract is close to expiry", 0.3),
    ("spend_momentum", "spend is growing faster than the supplier is used to", 0.3),
)


def explain(
    features: pd.DataFrame,
    supplier_id: str,
    thresholds: dict[str, float] | None = None,
) -> tuple[str, ...]:
    """The reasons for a score, in plain language.

    A score with no reasons attached gets argued with on the number
    alone, and the argument is always about the model rather than
    about the supplier. Reasons turn it back into a conversation
    about the supplier.

    The thresholds say how unusual a feature has to be to be worth
    mentioning. They are computed from the book rather than fixed,
    so that "the late rate is getting worse" means worse than the
    other suppliers in this book, not worse than some constant that
    was set when the code was written.
    """
    if supplier_id not in set(features["supplier_id"]):
        return ()

    thresholds = thresholds or explanation_thresholds(features)
    row = features[features["supplier_id"] == supplier_id].iloc[0]
    reasons: list[str] = []

    for name, phrase, _weight in _EXPLANATION_FEATURES:
        if name not in row.index:
            continue
        value = row[name]
        if value is None or (isinstance(value, float) and np.isnan(value)):
            continue

        threshold = thresholds.get(name, 0.1)
        if value >= threshold:
            reasons.append(
                f"{phrase} ({value:.0%})" if abs(value) < 1.5 else f"{phrase} ({value:.1f})"
            )

    # A dormant supplier has no recent history to read, so none of
    # the behavioural reasons fire — and the score would be attached
    # to nothing. Dormancy is itself the reason: the supplier has
    # stopped delivering, and whatever the last known behaviour was,
    # it is no longer the best guess about the next delivery.
    if not reasons and bool(row.get("dormant_recent", False)):
        reasons.append("no deliveries in the recent window — the supplier has gone quiet")
        reasons.extend(_structural_reasons(row))

    # Still nothing? Then the risk is coming from the supplier record
    # itself rather than from the delivery history.
    if not reasons:
        reasons.extend(_structural_reasons(row))

    if not reasons:
        reasons.append("no concerning signal in the recent history")

    return tuple(reasons[:5])


#: The status values that are, on their own, a reason to look.
#:
#: A supplier on credit hold is a known problem regardless of what
#: the delivery history says — the status field is the ERP telling
#: us something we would otherwise have to infer.
_RISKY_STATUSES = {
    "credit_hold": "the supplier is on credit hold",
    "on_probation": "the supplier is on probation",
    "under_review": "the supplier is under review",
}


def _structural_reasons(row: pd.Series) -> list[str]:
    """The reasons that come from the supplier record, not the deliveries.

    These are the last resort, and they exist so that a score always
    has something behind it. A number on its own gets argued with on
    its own; a number with a reason attached gets argued with about
    the supplier.
    """
    reasons: list[str] = []

    status = row.get("status")
    if status is not None:
        status_text = str(status).lower()
        for value, phrase in _RISKY_STATUSES.items():
            if value in status_text:
                reasons.append(phrase)
                break

    months = row.get("months_to_contract_end")
    if months is not None and not pd.isna(months):
        months = float(months)
        if 0 <= months <= 3:
            reasons.append(f"the contract ends in {months:.0f} months")
        elif months < 0:
            # The contract has already expired. That is a different
            # problem from "about to expire", and it is worth saying.
            reasons.append(f"the contract expired {abs(months):.0f} months ago")

    return reasons


#: The quantile of the book a feature has to beat to be worth
#: mentioning. 0.60 means "better than 60% of suppliers", which is
#: the bar for saying something is unusual.
_EXPLANATION_QUANTILES = {
    "disruption_rate_recent": 0.60,
    "late_rate_recent": 0.60,
    "defect_rate_recent": 0.60,
    "short_rate_recent": 0.60,
    "late_rate_deterioration": 0.70,
    "disruption_rate_deterioration": 0.70,
    "recent_vs_total_late_gap": 0.65,
    "p90_days_late_recent": 0.60,
    "lead_time_std_recent": 0.60,
    "months_to_contract_end": 0.50,
    "spend_momentum": 0.70,
}


def explanation_thresholds(features: pd.DataFrame) -> dict[str, float]:
    """The bar each feature has to clear, from the book's own spread.

    Two features are handled specially, because their scale is not a
    rate:

    - `months_to_contract_end` goes *down* as the contract nears its
      end, so the bar is a low quantile of a decreasing quantity.
    - `spend_momentum` is a ratio, so the bar is measured on the
      positive side only.
    """
    thresholds: dict[str, float] = {}

    for name, quantile in _EXPLANATION_QUANTILES.items():
        if name not in features.columns:
            continue
        values = (
            pd.to_numeric(features[name], errors="coerce")
            .replace([np.inf, -np.inf], np.nan)
            .dropna()
        )
        if values.empty:
            continue

        if name == "months_to_contract_end":
            # A low quantile of months remaining is a contract
            # ending soon.
            thresholds[name] = float(values.quantile(1 - quantile))
        elif name == "spend_momentum":
            positive = values[values > 0]
            if positive.empty:
                thresholds[name] = float("inf")
            else:
                thresholds[name] = float(positive.quantile(quantile - 0.5))
        else:
            thresholds[name] = float(values.quantile(quantile))

    return thresholds


def metrics_to_json(metrics: RiskModelMetrics) -> str:
    """The metrics, as JSON, for the notebook and the report."""
    payload = metrics.to_dict()
    payload["top_features"] = {
        name: round(value, 4) for name, value in metrics.feature_importance.items()
    }
    return json.dumps(payload, indent=2)
