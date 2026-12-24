# AI & ML for Supplier Management — End to End

A complete, working supplier-risk platform: it generates its own supplier
book, learns which suppliers are about to let you down, forecasts when
their orders will actually arrive, reads the paperwork, decides what to do,
and tells you when it stops trusting itself.

**Everything runs offline.** The project synthesises its own data, so
there is no download, no API key, no database, and no network dependency.
Clone it and run it.

The whole thing is one call:

```python
from supplier_ai import run_pipeline

result = run_pipeline()
print(result.decision_frame.head())
```

---

## What it does

Five standing questions a buying business has about its supplier book, and
one module per question:

| Question | Answer | Module |
|---|---|---|
| Which suppliers are about to let us down? | A calibrated probability of disruption | `risk_model.py` |
| When will the next order actually arrive? | A lead-time forecast with honest intervals | `forecast.py` |
| What has gone wrong lately, and what does it cost? | Anomaly detection + three-way matching | `forecast.py`, `text_extraction.py` |
| What should we do about it? | An exposure-weighted decision, with reasons | `decision.py` |
| Can we still trust the answers? | Population stability monitoring | `drift.py` |

---

## The notebooks

Eight notebooks, in the order you would actually build this. Each one is
**markdown for the story, code for the proof** — read it top to bottom and
it works like a book, or run it and it works like a lab.

| # | Notebook | What you learn |
|---|---|---|
| 01 | `01_the_supplier_book.ipynb` | Generating a supplier book with known ground truth; archetypes, spend concentration, base rates |
| 02 | `02_features.ipynb` | Time-windowed features with no leakage; trend and dormancy features; the dormant-supplier trap |
| 03 | `03_the_risk_model.ipynb` | Four baselines, CV-based model selection, calibration, feature importance, risk bands |
| 04 | `04_forecasting_and_anomalies.ipynb` | Lead-time forecasting with shrinkage; two-detector anomaly detection and why both must agree |
| 05 | `05_document_intelligence.ipynb` | Extraction with confidence; a swappable LLM backend; three-way matching and the money in dispute |
| 06 | `06_decisions.ipynb` | Exposure, the decision policy, and the sole-source rule that saves you from yourself |
| 07 | `07_drift_monitoring.ipynb` | PSI, categorical drift, prediction drift, and scenarios that prove the detector fires |
| 08 | `08_the_whole_pipeline.ipynb` | All of it in one call: the joins, determinism, and the report a buyer reads |

---

## Real output

Not aspirational — this is what `run_pipeline()` prints on the default
seed, from the run that produced the code in this repo.

```
==============================================================================
  SUPPLIER AI PIPELINE -- SUMMARY
  2026-09-30  220 suppliers, 20144 deliveries
==============================================================================

  MODEL
    ROC AUC                   0.8778
    Average precision         0.7349
    Brier score               0.1463
    Calibration gap           0.0049

  DECISIONS
    CONTINUE                     104
    ESCALATE                      41
    ENGAGE                        39
    WATCH                         31
    DUAL SOURCE                    5

  NEEDS ATTENTION            85 suppliers
  MONEY IN DISPUTE           $26,906,888
  ANOMALIES FLAGGED          307 (99 critical)
```

**The model, against the baselines it has to beat** — same split, same
labels, no excuses:

| Model | ROC AUC | Brier |
|---|---|---|
| Always the base rate | 0.5000 | 0.2210 |
| Logistic regression | 0.7253 | 0.2463 |
| ERP status field | 0.7957 | 0.1533 |
| Recent disruption rate (eyeball) | 0.7998 | 0.1701 |
| **This project** (`xgboost`, calibrated) | **0.8778** | **0.1463** |

The selected model is chosen by cross-validation *inside* the training
split, then calibrated (`CalibratedClassifierCV`, sigmoid, 5-fold) so the
probability means something.

**Forecasting** — MAE 3.79 days (RMSE 5.39) against 6.36 days for a flat
category-average estimate on the same held-out split, with 88.6% interval
coverage against a nominal 80%, scored over 6,031 deliveries. A forecast
that is wide enough to be right is worthless; a forecast that is narrow
enough to be useful has to be honest about coverage.

The scoring path refuses to run without the purchase orders that carry
the order date. Without them there is no actual lead time to score
against, and an earlier version quietly scored every actual as zero —
which produced a confident-looking MAE of 2.94 days that was really just
the average predicted lead time.

---

## Running them

Everything runs in the repo's virtual environment:

```bash
cd ml-engineering/AI-ML-End-End-Supplier

# Open one notebook
../../.env/bin/jupyter notebook 03_the_risk_model.ipynb

# Or run them all without opening a browser
../../.env/bin/python execute_notebooks.py            # all eight
../../.env/bin/python execute_notebooks.py 03 08      # just these two
```

Each notebook runs in its own subprocess, so a crash in one cannot affect
another. The runner validates the JSON before executing, because a
notebook that does not parse fails with an error that points at the wrong
line.

### The test suite

```bash
../../.env/bin/python -m pytest -q
```

179 tests, ~70 seconds. They cover the parts where a quiet mistake is
expensive: the generator's reproducibility, feature leakage, the
baseline/model split being identical, calibration, the sole-source
decision rule, the empty-drift-set case, and the fact that a parser never
invents a field.

---

## The supporting files

| File | What it does |
|---|---|
| `src/supplier_ai/` | The whole platform as an importable package |
| `tests/` | 179 tests, one file per module |
| `course_tools.py` | Shared notebook helpers — one visual style for every figure |
| `execute_notebooks.py` | Executes every notebook end to end and reports failures |
| `requirements.txt` | The dependencies, pinned to what was verified |

### The package

| Module | Responsibility |
|---|---|
| `generate.py` | The synthetic supplier book, and the ground truth that goes with it |
| `features.py` | Time-windowed feature construction, with the leakage guard |
| `risk_model.py` | Model selection, calibration, scoring, risk bands |
| `baseline.py` | The four baselines, on an identical split |
| `forecast.py` | Lead-time forecasting and anomaly detection |
| `text_extraction.py` | Document extraction, the LLM backend seam, three-way matching |
| `decision.py` | Exposure, the decision policy, the reasons |
| `drift.py` | PSI, drift scenarios, the health report |
| `report.py` | The three rendered reports — supplier, book, health |
| `pipeline.py` | `run_pipeline()` — all nine steps, one call |

### Editing a notebook

**These notebooks are hand-authored.** Edit the `.ipynb` file directly —
there is no `build_notebooks.py` step, and nothing overwrites them.

---

## Conventions used throughout

- **The numbers are real.** Every figure in the notebooks comes from an
  actual run of the code in this repo. Nothing is hard-coded, and nothing
  is illustrative.
- **The boring properties are the interesting ones.** Determinism, no
  leakage, no invented values, no cries-wolf monitors. Each is asserted
  in a cell rather than asserted in prose.
- **Plain words, then the maths.** The exposure formula is written out
  before the code that computes it. The PSI threshold table comes before
  the PSI implementation.
- **The failure modes are shown, not hidden.** Notebook 07 has a section on
  the empty-comparison-set bug that made a quiet week look like the worst
  week. Notebook 06 shows the sole-source case that would otherwise be
  replaced.

---

## Environment

Built and verified against:

- Python 3.13.16
- numpy 1.26.4
- pandas 3.0.5
- scikit-learn 1.9.0
- xgboost 3.4.1
- matplotlib 3.9.4
- nbformat 5.10.4 / nbconvert 7.17.1

> **Note on scikit-learn 1.9:** `CalibratedClassifierCV` no longer accepts
> `cv="prefit"`. The estimator is calibrated with a cross-validation
> scheme instead — `CalibratedClassifierCV(estimator=..., method="sigmoid",
> cv=5)` — which is the API that replaced it.
>
> **Note on the boosting backend:** the model selector tries `xgboost`
> first, and falls back to `lightgbm`, and then to scikit-learn's
> `HistGradientBoostingClassifier`, depending on what is installed. The
> shipped numbers above are from the XGBoost path. All three produce the
> same interface, so nothing downstream knows which one ran.
