# Deep Learning Course — Notebooks

A beginner-friendly deep learning course, explained with pictures, plain
words, and code you can run.

Every notebook is a self-contained Jupyter notebook: **markdown for the
story, code for the proof**. Read it top to bottom and it works like a
book, or run it and it works like a lab.

---

## The notebooks

| # | Notebook | What you learn |
|---|---|---|
| 01 | `01_ml_basics.ipynb` | What machine learning actually is; features vs labels; how a model learns |
| 02 | `02_the_neuron.ipynb` | The neuron: multiply, add, activate. Where weights come from |
| 03 | `03_ann_forward_propagation.ipynb` | Forward propagation through a network; the geometric picture |
| 04 | `04_activation_functions.ipynb` | ReLU, sigmoid, tanh, leaky ReLU — and why you need them |
| 05 | `05_images_and_colour.ipynb` | How a computer stores an image; pixels, channels, colour mixing |
| 06 | `06_ann_image_classification.ipynb` | Classifying clothes with an ANN vs a CNN (Fashion-MNIST) |
| 07 | `07_ann_regression.ipynb` | Predicting numbers: house prices, feature scaling, MSE vs MAE |
| 08 | `08_sequence_data_and_forecasting.ipynb` | Sequence data, sliding windows, the autoregressive linear model |
| 09 | `09_recurrent_neural_networks.ipynb` | RNNs built from scratch; the long-distance problem |
| 10 | `10_gru_and_lstm.ipynb` | GRU and LSTM: the gates that fix vanishing gradients |
| 11 | `11_loss_functions.ipynb` | MSE, binary cross entropy, categorical cross entropy |
| 12 | `12_gradient_descent_and_adam.ipynb` | Gradient descent, SGD, momentum, RMSprop, Adam |
| 13 | `13_bidirectional_rnns.ipynb` | Bidirectional RNNs; using them on images |
| 14 | `14_stock_return_predictions.ipynb` | Predicting stock returns with LSTMs — and why it doesn't beat "predict zero" |
| 15 | `15_other_ways_to_forecast.ipynb` | Naive, moving average, exponential smoothing, Holt and AR — and when simple wins |
| 16 | `16_embeddings.ipynb` | One-hot vs embeddings; word vectors, vector arithmetic, representation collapse |
| 17 | `17_text_preprocessing.ipynb` | Cleaning, tokenising, stopwords, stemming, vocabulary, padding |
| 18 | `18_text_classification_with_lstm.ipynb` | Embedding + LSTM sentiment classifier; precision, recall, attribution |

---

## Running them

Everything runs in the repo's virtual environment, which already has
TensorFlow and Jupyter installed:

```bash
cd ml-engineering/Recurrent-Neural-Networks

# Run one notebook
../../.venv/bin/jupyter notebook 01_ml_basics.ipynb

# Or run them all without opening a browser
../../.venv/bin/jupyter nbconvert --to notebook --execute \
    --stdout 01_ml_basics.ipynb > /dev/null
```

### Running every notebook automatically

```bash
../../.venv/bin/python test_notebooks.py          # all of them
../../.venv/bin/python test_notebooks.py 09 10    # just the RNN ones
```

Each notebook runs in its own subprocess, so a crash in one cannot affect
another. The script prints a pass/fail line per notebook and the full
traceback for anything that fails.

---

## The supporting files

| File | What it does |
|---|---|
| `course_tools.py` | The shared diagram helpers — one visual style for every picture in the course |
| `build_notebooks.py` | **Generates** all 18 notebooks from one source of truth |
| `test_notebooks.py` | Executes every notebook end to end and reports failures |
| `test_diagrams.py` | Smoke-tests every diagram helper and writes PNGs to `./diagrams/` |
| `fix_quotes.py` | Repairs quoting artefacts in `build_notebooks.py` after an edit |

### Editing a notebook

**Edit `build_notebooks.py`, not the `.ipynb` file.** The notebooks are
generated; re-running the build overwrites any direct edits.

```bash
../../.venv/bin/python build_notebooks.py   # regenerate all 18
```

After a large edit to `build_notebooks.py`, run `fix_quotes.py` first — it
repairs two mechanical artefacts (an inner docstring written with escaped
triple quotes, or a closing `"""` truncated to `"`) that otherwise produce a
misleading "unterminated string literal" error pointing at an innocent
line far away.

---

## Conventions used throughout

- **Shape comments everywhere.** `(batch, timesteps, features)` — the shapes
  are where most bugs live, so each one is written down.
- **The mechanism first.** Notebooks 09 and 10 build an RNN and an LSTM cell
  in plain numpy before using the Keras version, so you can see what the
  library is doing for you.
- **Every claim gets a picture.** If a notebook says "momentum smooths the
  path", there is a plot two cells later showing it.
- **Plain words.** Technical terms are defined the first time they appear,
  and analogies (a shopping trolley for momentum, a marble on a bumpy floor
  for plain SGD) do the explaining before the maths does.

---

## Environment

Built and verified against:

- Python 3.10
- TensorFlow 2.15.1
- Keras 3
- numpy, pandas, matplotlib, scikit-learn
- nbformat / nbconvert (for the test harness)

> **Note on Keras 3:** a few long-standing conveniences were removed —
> `input_shape=` on the first layer, and `bidirectional=True` on RNN
> layers. The notebooks use the current API throughout.
>
> Two more that bite when you work with text:
>
> - `keras.layers.Input(..., dtype=int)` raises a `TypeError` — pass the
>   string `"int32"` instead.
> - `mask_zero=True` is an `Embedding` argument, not an LSTM one. The mask
>   propagates to the LSTM on its own; passing it to the LSTM raises
>   `Keyword argument not understood: 'mask_zero'`.
