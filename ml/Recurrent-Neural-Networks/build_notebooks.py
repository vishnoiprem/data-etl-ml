#!/usr/bin/env python3
"""
build_notebooks.py — generates the course notebooks.

Every notebook is written to this directory. Run:

    python build_notebooks.py

to (re)generate them all. The notebooks are plain .ipynb files, so you can
edit them by hand afterwards; if you re-run this script it will overwrite
your edits, so edit the CONTENT in this file rather than the notebook.

Each notebook is built from markdown "cells" (the explanation) and code
"cells" (the runnable examples). The code cells are real code — they are
executed by `test_notebooks.py` to make sure the course never ships a
broken example.
"""

from __future__ import annotations

import pathlib

import nbformat as nbf

HERE = pathlib.Path(__file__).resolve().parent

# --------------------------------------------------------------------------
# Building blocks
# --------------------------------------------------------------------------


def md(text: str):
    """A markdown cell."""
    return nbf.v4.new_markdown_cell(text.strip("\n"))


def code(text: str, tags=None):
    """A code cell."""
    c = nbf.v4.new_code_cell(text.strip("\n"))
    if tags:
        c.metadata["tags"] = tags
    return c


def build(filename: str, cells) -> pathlib.Path:
    """Write a notebook and return its path."""
    nb = nbf.v4.new_notebook(cells=cells)
    path = HERE / filename
    nbf.write(nb, path)
    return path


# Shared preamble every notebook starts with.
SETUP = '''
# --- setup: make the course helpers importable, and silence noise --------
import os
import sys
import warnings

warnings.filterwarnings("ignore")
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

# The course_tools module lives next to this notebook.
sys.path.insert(0, os.path.abspath("."))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import tensorflow as tf
from tensorflow import keras

from IPython.display import display

print("TensorFlow:", tf.__version__)
print("Keras:", getattr(keras, "__version__", "unknown"))


def show(fig):
    """Display a figure produced by course_tools."""
    display(fig)
    plt.close(fig)
'''

def diagram(module_func, import_line="import course_tools as ct"):
    """A code cell that draws one of the course diagrams."""
    return code(
        f"""
{import_line}
show(ct.{module_func}())
"""
    )


# ==========================================================================
# 01 — What is machine learning?
# ==========================================================================

NB01 = [
    code(SETUP),
    md(
        """
# 1. What is Machine Learning?

Welcome! This notebook is the very first step of the course. By the end of it
you will understand the one big idea that everything else is built on.

**The big idea in one sentence:**

> Instead of writing the rules by hand, we show the computer many examples and
> let it *learn the rules for itself*.

Let's make that concrete.
"""
    ),
    md(
        """
## 1.1 Two ways to solve a problem

Imagine you want a computer to decide if an email is spam.

**Way 1 — Traditional programming.** You write the rules yourself:

```
if the email contains "free money" -> spam
if it contains "click here"        -> spam
if it has more than 5 links        -> spam
otherwise                          -> not spam
```

You are the one writing the rules. The computer just follows them.

**Way 2 — Machine learning.** You give the computer 10,000 emails that are
already labelled "spam" or "not spam", and say:

*"Figure out the rules yourself."*

The computer finds the rules for you.

| | Traditional programming | Machine learning |
|---|---|---|
| Who writes the rules? | You | The computer |
| What does it need? | A clear set of instructions | Lots of examples |
| Good for | Counting, sorting, exact calculations | Patterns that are hard to spell out |
| Example | Adding up a shopping basket | Recognising a face, spotting fraud, forecasting demand |

Machine learning wins when the pattern is real but **hard to write down by
hand**. Things like "what does spam look like" or "what will sales be next
Tuesday" are full of rules we can feel but cannot easily write down.
"""
    ),
    md(
        """
## 1.2 The three kinds of machine learning

Almost every machine learning problem falls into one of three boxes:

**1. Supervised learning** — you have labelled examples and want to predict a
label.
- *What is this email?* spam or not spam
- *What is this photo?* cat or dog
- *How much will this house cost?* a number

**2. Unsupervised learning** — no labels, you want to find structure.
- *These customers fall into 3 groups*
- *This is an unusual transaction*

**3. Reinforcement learning** — learn by trying things and seeing what gets
you a reward.
- A robot learning to walk
- A game-playing AI

**This course is mostly about supervised learning.** We will build two kinds of
model:

- **Classification** — predicting a *label* ("cat" vs "dog").
- **Regression** — predicting a *number* (the price of a house).
"""
    ),
    code(
        """
# A tiny classification example we will keep using.
# Three flowers, described by the length and width of their petals.
import pandas as pd

flowers = pd.DataFrame(
    {
        "petal_length": [5.1, 4.9, 6.0, 6.4, 5.6],
        "petal_width":  [1.4, 1.4, 2.0, 2.3, 1.8],
        "species":       ["setosa", "setosa", "versicolor", "versicolor", "versicolor"],
    }
)
flowers
"""
    ),
    md(
        """
## 1.3 Your first model in 5 lines of code

Here is a complete machine learning program. We will unpack every line.

- `features` are the **inputs** — what we can measure.
- `labels` are the **answers** — what we want to predict.
- `train_test_split` sets some data aside so we can check our work fairly.
- `model.fit` is where the learning happens.
- `model.predict` uses what was learned.
"""
    ),
    code(
        """
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score

X = flowers[["petal_length", "petal_width"]]
y = flowers["species"]

# Hold back 40% of the data so we can test on data the model has never seen.
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.4, random_state=42, stratify=y
)

model = LogisticRegression(max_iter=1000)
model.fit(X_train, y_train)              # <-- the learning happens here

predictions = model.predict(X_test)
print(f"Accuracy on unseen data: {accuracy_score(y_test, predictions):.0%}")
"""
    ),
    md(
        """
## 1.4 Training vs testing — the most important habit

Notice the split above. We **trained** on 60% of the rows and **tested** on the
other 40%.

Why not just test on the data it learned from?

Because a model can *memorise* the training data and still be useless on
anything new. Imagine studying only the exact questions that will appear on
the exam — you'd score 100% without understanding anything.

**The test set is the exam. The training set is the homework.**

> **Rule:** never look at the test set until the very end, and never let the
> model train on it.
"""
    ),
    code(
        """
# The same model, but scoring itself on the data it memorised.
memorised = model.score(X_train, y_train)
honest = model.score(X_test, y_test)

print(f"Accuracy on training data (memorised): {memorised:.0%}")
print(f"Accuracy on test data (real skill):    {honest:.0%}")
print()
print("A big gap between these two means the model is overfitting.")
"""
    ),
    md(
        """
## 1.5 What "learning" actually means

A neural network is just a big pile of numbers (called **weights**).
Training means nudging those numbers until the predictions get better.

Think of it like this:

> You are standing in the dark on a hillside, trying to walk to the bottom.
> You can feel the slope under your feet. So you take a small step downhill.
> You feel the new slope. Repeat.

That is **gradient descent**, and we will build it by hand later. For now,
just remember the shape of the idea:

1. Make a prediction.
2. Measure how wrong it was (**the loss**).
3. Nudge the weights in the direction that makes it less wrong.
4. Repeat, many thousands of times.
"""
    ),
    md(
        """
## 1.6 Summary

- Machine learning = learning rules from examples instead of writing them by hand.
- Three flavours: **supervised** (labels given), **unsupervised** (find structure), **reinforcement** (learn by reward).
- This course focuses on supervised learning: **classification** and **regression**.
- Always split off a **test set** to measure real skill.
- Learning = repeatedly nudging weights to reduce the loss.

**Next up (Notebook 2):** the neuron — the tiny building block that everything
else is made of.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 02 — The neuron
# ==========================================================================

NB02 = [
    code(SETUP),
    md(
        """
# 2. The Neuron

A neural network is made of simple units called **neurons**. One neuron is
dumb. Stack millions of them in layers and you get something that can
recognise handwriting or translate languages.

So let's build one. It's only three steps.
"""
    ),
    md(
        """
## 2.1 The three steps

A single neuron does exactly three things:

1. **Multiply** each input by a weight.
2. **Add** them all up (plus a bias).
3. **Activate** — squash the result through a function.

```
output = activation( (x₁·w₁) + (x₂·w₂) + (x₃·w₃) + bias )
```

The **weights** are the knobs the network learns to turn. The **bias** is one
extra knob that lets the neuron shift its output up or down.
"""
    ),
    diagram("draw_neuron"),
    md(
        """
## 2.2 Let's do the arithmetic by hand

Suppose our neuron has three inputs and these weights:

- x₁ = 3, w₁ = 0.5
- x₂ = 2, w₂ = 0.8
- x₃ = 1, w₃ = −0.2
- bias = 0.3

**Step 1 — multiply:**
```
3 × 0.5 = 1.5
2 × 0.8 = 1.6
1 × (−0.2) = −0.2
```

**Step 2 — add them up, plus the bias:**
```
z = 1.5 + 1.6 − 0.2 + 0.3 = 3.2
```

**Step 3 — activate** (here we use the sigmoid, which squashes any number
into the range 0 to 1):
```
sigmoid(3.2) = 1 / (1 + e^(−3.2)) ≈ 0.961
```
"""
    ),
    code(
        """
# The same neuron, in code.
import numpy as np

def sigmoid(x):
    return 1 / (1 + np.exp(-x))

def neuron(inputs, weights, bias):
    '''multiply, add, activate'''
    z = np.dot(inputs, weights) + bias
    return sigmoid(z), z

inputs  = np.array([3.0, 2.0, 1.0])
weights = np.array([0.5, 0.8, -0.2])
bias   = 0.3

output, z = neuron(inputs, weights, bias)

print("Step 1+2 — the weighted sum z:", z)
print("Step 3  — after sigmoid:      ", round(float(output), 4))
"""
    ),
    code(
        """
# Try a few different inputs to see the neuron respond.
for values in ([3, 2, 1], [0, 0, 0], [10, 10, 10], [-5, -5, -5]):
    out, z = neuron(np.array(values, dtype=float), weights, bias)
    print(f"inputs={str(values):12s} -> z={z:7.3f} -> output={out:.3f}")
"""
    ),
    md(
        """
## 2.3 Why the activation function matters

Look at the output column above: every single value landed between 0 and 1.

That is what the sigmoid does — it **squashes** any input number into the
range 0–1. This is useful, but it has a famous problem:

> For very large positive or negative inputs, the sigmoid's output gets
> **extremely flat**. The curve is nearly horizontal. When the curve is flat,
> the "slope" is almost zero — and the slope is exactly what tells the network
> which direction to adjust its weights.

If the slope is ~0, the network learns almost nothing. This is called the
**vanishing gradient problem**, and it's the single biggest reason plain
neural networks struggle to learn deep things.

This is why **ReLU** became the standard activation for hidden layers — it
doesn't flatten out on the positive side.

We will compare all of them properly in Notebook 4.
"""
    ),
    code(
        """
# Show the flattening: how does the sigmoid's slope change with input?
def sigmoid_derivative(x):
    s = sigmoid(x)
    return s * (1 - s)

print(f"{'input':>8} {'sigmoid':>10} {'slope':>12}")
for x in [-6, -3, -1, 0, 1, 3, 6]:
    print(f"{x:>8} {sigmoid(x):>10.4f} {sigmoid_derivative(x):>12.6f}")
print()
print("Look at the slope column: it collapses towards 0 for large |input|.")
print("That is the vanishing gradient problem.")
"""
    ),
    md(
        """
## 2.4 A network is neurons in layers

One neuron on its own is not much. But connect many of them and you get
layers:

- **Input layer** — your data arrives here.
- **Hidden layers** — the neurons in the middle do the actual work. This is
  where the "features" get discovered.
- **Output layer** — the final answer.

Every neuron in a layer connects to every neuron in the next layer.
"""
    ),
    diagram("draw_network"),
    md(
        """
## 2.5 Why we need many layers

Here's a nice way to think about it. Imagine you want to recognise a **cat**:

- A single neuron can't do much. But one neuron could detect "an edge".
- A layer of neurons looking at edges can detect "a corner".
- A layer looking at corners can detect "an ear".
- A layer looking at ears can detect "a cat".

**Each layer builds on the one before it.** Early layers find simple shapes;
later layers combine them into complicated ideas. This is called a
**hierarchical representation**, and it's the reason deep networks are
powerful.

We can actually watch this happen later — it's a famous experiment called
*feature visualisation*.
"""
    ),
    md(
        """
## 2.6 Summary

- A neuron = **multiply → add → activate**.
- The **weights** and **bias** are the knobs that get learned.
- The activation function squashes the output, but can cause **vanishing
  gradients** if it flattens out.
- Networks stack neurons into **layers**: inputs → hidden layers → output.
- Deeper layers build on simpler features from earlier layers.

**Next up (Notebook 3):** forward propagation — how data actually flows
through a network.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 03 — Forward propagation
# ==========================================================================

NB03 = [
    code(SETUP),
    md(
        """
# 3. Forward Propagation

**Forward propagation** is the name for "data flows forward through the
network to produce an answer". It's the *easy* half of training — the half
where you don't change anything, you just push numbers through.

The other half (going *backward* to work out which weights to change) is
**backpropagation**, which we will meet in Notebook 12.
"""
    ),
    md(
        """
## 3.1 The forward pass for one neuron

For a single neuron with inputs **x**, weights **w** and bias **b**:

```
z  = x · w + b          # linear part
y  = activation(z)      # nonlinear part
```

Two layers stacked together:

```
z₁ = x · w₁ + b₁
h  = activation(z₁)      # the "hidden" layer's output
z₂ = h · w₂ + b₂
y  = activation(z₂)
```

The word **hidden** just means "in the middle" — we never see these values
ourselves, but they carry the useful information onward.
"""
    ),
    code(
        """
# Forward propagation, written out step by step.
def relu(v):
    return np.maximum(0, v)

def forward(x, params):
    '''Push x through a 2-layer network. Returns the output and all intermediates.'''
    # Layer 1
    z1 = x @ params[\"w1\"] + params[\"b1\"]
    h = relu(z1)
    # Layer 2
    z2 = h @ params[\"w2\"] + params[\"b2\"]
    y = relu(z2)
    return y, {\"z1\": z1, \"h\": h, \"z2\": z2}

rng = np.random.default_rng(0)
x = np.array([[0.5, -1.0, 2.0]])
params = {
    \"w1\": rng.normal(size=(3, 4)),
    \"b1\": np.zeros(4),
    \"w2\": rng.normal(size=(4, 1)),
    \"b2\": np.zeros(1),
}

y, cache = forward(x, params)

print(\"Input x:\\n\", x)
print(\"\\nAfter layer 1 (hidden h):\\n\", np.round(cache[\"h\"], 3))
print(\"\\nFinal output y:\\n\", np.round(y, 3))
"""
    ),
    md(
        """
## 3.2 The shape of the data

This trips up almost everyone at first, so let's be very concrete.

Say we have **N examples**, each with **F features**.

- `x` has shape `(N, F)` — N rows, F columns.
- A weight matrix `w1` has shape `(F, H)` — it maps F features to H hidden
  neurons.
- `x @ w1` has shape `(N, H)`.

The rule of thumb: **the inner numbers must match.**

```
(N, F) @ (F, H) -> (N, H)
```

Every example goes through the same weights. That's the key idea of
**weight sharing** — one set of weights applies to the whole batch, which is
exactly why neural networks can handle huge amounts of data.
"""
    ),
    code(
        """
# A quick shape sanity check.
N, F, H = 10, 3, 4

x = np.zeros((N, F))
w1 = np.zeros((F, H))

print(f"x  shape {x.shape}  (N={N}, F={F})")
print(f"w1 shape {w1.shape}  (F={F}, H={H})")
print(f"x @ w1 shape {(x @ w1).shape}  (N={N}, H={H})")
print()
print("The middle numbers match: F == F. Good.")
"""
    ),
    md(
        """
## 3.3 Why we need a non-linear activation

This is worth pausing on, because it surprises people.

If we stacked only linear steps (multiply and add), the whole network would
collapse into a *single* linear step. Proof:

```
y = (x @ w1 + b1) @ w2 + b2
  = x @ (w1 @ w2) + (b1 @ w2 + b2)
```

The middle disappears. The result is still just `x @ W + B` — one layer's
worth of power from any number of layers.

**The activation function is what buys us depth.** Without a non-linearity
thrown in, stacking layers would be pointless.

> This is the single most important idea in this section. If you remember one
> thing, remember this one.
"""
    ),
    code(
        """
# Demonstrate the collapse: two linear layers == one linear layer.
rng = np.random.default_rng(1)
w1, b1 = rng.normal(size=(3, 4)), rng.normal(size=4)
w2, b2 = rng.normal(size=(4, 2)), rng.normal(size=2)

x = rng.normal(size=(5, 3))

two_layers = (x @ w1 + b1) @ w2 + b2
one_layer = x @ (w1 @ w2) + (b1 @ w2 + b2)

print("Max difference between 2 linear layers and 1 merged layer:")
print(f"  {np.abs(two_layers - one_layer).max():.2e}")
print()
print("Essentially zero. Linear layers collapse.")

# Now add a non-linearity and the same trick no longer works.
def relu(v):
    return np.maximum(0, v)

with_relu = relu((x @ w1 + b1)) @ w2 + b2
print("With a ReLU in the middle, the difference is:")
print(f"  {np.abs(with_relu - one_layer).max():.4f}  (no longer zero)")
"""
    ),
    md(
        """
## 3.4 The geometric picture

There's a beautiful way to picture what forward propagation does.

**A neuron is a line.** Take a neuron with two inputs (x, y). Its equation
before activation is:

```
z = w₁x + w₂y + b
```

That is the equation of a straight line in the x-y plane. Every input point
on one side of the line gets a positive z; every point on the other side gets
a negative z.

**The activation splits the plane in two.** A ReLU neuron outputs 0 on the
negative side and something positive on the other side. So one neuron draws a
straight line and picks a side of it.

**A layer of neurons draws many lines.** With enough of them you can carve
up the plane into regions of any shape you like.

**The next layer uses those regions as its inputs.** So layer 2 can draw
lines in the *transformed* space, which lets it carve out curved or
complex-shaped regions that layer 1 could never make.

This is why we say a network **learns features** and then **learns how to
combine them**. Each layer can draw more complex boundaries than the last.
"""
    ),
    code(
        """
# The geometrical picture, made concrete.
# One neuron = one line. Let's draw it and shade the two sides.
import numpy as np
import matplotlib.pyplot as plt

w1, w2, b = 1.0, 1.0, -0.5   # z = x + y - 0.5

xx, yy = np.meshgrid(np.linspace(-2, 2, 200), np.linspace(-2, 2, 200))
z = w1 * xx + w2 * yy + b

fig, ax = plt.subplots(figsize=(6.5, 5))
ax.contourf(xx, yy, z, levels=[-10, 0, 10], colors=["#e8eef5", "#fdf0dd"], alpha=0.9)
ax.contour(xx, yy, z, levels=[0], colors=["#2f6fb2"], linewidths=2.5)
ax.set_xlabel("x₁")
ax.set_ylabel("x₂")
ax.set_title("One neuron = one line, splitting the plane in two")
ax.set_xlim(-2, 2)
ax.set_ylim(-2, 2)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    code(
        """
# Two neurons = two lines = the corners of a region.
# This is how a network carves out shapes like "cat" vs "not cat".
import numpy as np
import matplotlib.pyplot as plt

def neuron_boundary(w, b, x1=1.0, x2=1.0):
    '''Return the line w1*x1 + w2*x2 + b = 0 as (slope, intercept).'''
    return -w2 / w1, -b / w1

fig, ax = plt.subplots(figsize=(6.5, 5))

for (wa, ba, col) in [(1, -0.6, "#2f6fb2"), (-1, -0.4, "#e08b2f")]:
    m, c = neuron_boundary([wa, 1.0], ba)
    xs = np.linspace(-2, 2, 10)
    ax.plot(xs, m * xs + c, color=col, linewidth=2.5)

ax.fill_between([-2, 2], -2, 2, color="#fdf0dd", alpha=0.35)
ax.set_xlabel("x₁")
ax.set_ylabel("x₂")
ax.set_title("Two neurons = two lines = a region between them")
ax.set_xlim(-2, 2)
ax.set_ylim(-2, 2)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 3.5 Forward propagation in Keras

In practice you never write the matrix maths by hand. Keras does it for you.
This is what a 2-layer network looks like:

```python
model = keras.Sequential([
    keras.layers.Dense(64, activation=\"relu\"),
    keras.layers.Dense(1),      # no activation on the output
])
```

Two things to notice:

1. **`Dense(64)`** — 64 neurons in this layer, each with its own weights.
2. **No activation on the output layer.** This is a very common beginner
   mistake. The output activation must match the *task*:
   - **Regression** (predict a number) → no activation (or linear).
   - **Classification** (predict a label) → `softmax` for many classes,
     `sigmoid` for one.

We will use this in the next notebooks for real.
"""
    ),
    code(
        """
# A real Keras network, doing forward propagation on some data.
rng = np.random.default_rng(0)

# Make a simple dataset: y = 3x + 1 with a bit of noise.
x_train = rng.normal(size=(200, 1)) * 3
y_train = 3 * x_train + 1 + rng.normal(size=(200, 1)) * 0.2

model = keras.Sequential([
    keras.layers.Input(shape=(1,)),
    keras.layers.Dense(8, activation=\"relu\"),
    keras.layers.Dense(1),          # linear output for regression
])
model.compile(optimizer=\"adam\", loss=\"mse\")
model.fit(x_train, y_train, epochs=200, verbose=0)

preds = model.predict(x_train[:5], verbose=0).flatten()
truth = y_train[:5].flatten()

print(\"True values:     \", np.round(truth, 2))
print(\"Predicted values:\", np.round(preds, 2))
print()
print(\"The network learned the line y = 3x + 1 from the examples alone.\")
"""
    ),
    md(
        """
## 3.6 Summary

- **Forward propagation** = data flows forward through the layers to give an answer.
- For one neuron: `z = x·w + b`, then `y = activation(z)`.
- Shapes: `(N, F) @ (F, H) -> (N, H)`. The inner numbers must match.
- **Without a non-linear activation, layers collapse into one.** This is why
  activations matter.
- Geometrically: each neuron draws a line; a layer draws many; the next layer
  works in the transformed space, so it can carve more complex shapes.

**Next up (Notebook 4):** activation functions in detail — what each one is
good for, and when to use which.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 04 — Activation functions
# ==========================================================================

NB04 = [
    code(SETUP),
    md(
        """
# 4. Activation Functions

An activation function decides what a neuron outputs. We've already met the
sigmoid; now let's meet the whole family and learn when to use which.
"""
    ),
    md(
        """
## 4.1 The four you need to know

| Function | Formula | Range | Where it's used |
|---|---|---|---|
| **Sigmoid** | σ(z) = 1 / (1 + e⁻ᶻ) | 0 to 1 | output layer, 1 class |
| **Tanh** | tanh(z) | −1 to 1 | output layer, regression |
| **ReLU** | max(0, z) | 0 to ∞ | hidden layers (the default) |
| **Leaky ReLU** | z if z>0 else 0.01·z | −∞ to ∞ | hidden layers, avoids dead units |

**The rule of thumb:**
- **Hidden layers** → ReLU (fast, no vanishing gradient on the positive side).
- **Output layer** → depends on the task.

Let's look at the shapes.
"""
    ),
    diagram("draw_activation_curves"),
    md(
        """
## 4.2 Sigmoid: the one that started it all

Sigmoid squashes any number into 0–1. That makes it perfect for
**"what's the probability?"** questions — and for a single output where you
want a probability.

**The problem:** as we saw in Notebook 2, the sigmoid's curve goes flat at
both ends. Flat curve = tiny slope = vanishing gradient. The network learns
nothing there.

**Also worth knowing:** sigmoid is *not* zero-centred. Its output is always
positive, which makes the next layer's gradients all point the same way.
That's a subtle inefficiency that tanh fixes.

## 4.3 Tanh: sigmoid's better-behaved cousin

Tanh squashes into −1 to 1, and unlike sigmoid it *is* zero-centred — it can
output negative values, which means the next layer can push weights in either
direction. That's better for hidden layers.

But tanh has the same vanishing-gradient problem as sigmoid.

## 4.4 ReLU: the one that fixed deep networks

ReLU is dead simple:

```
relu(z) = z      if z > 0
          0      if z <= 0
```

**Why it works so well:**

1. **No vanishing gradient on the positive side.** For z > 0 the slope is
   exactly 1. Deep networks can actually learn.
2. **It's cheap.** Just a comparison — much cheaper than exponentials.
3. **It creates sparsity.** Negative inputs become exactly 0, so many neurons
   output nothing. That's efficient, and it's how the network decides to
   "ignore" a feature.

**The problem — dying ReLU:** if a neuron's input is always negative, its
output is always 0, and its gradient is always 0. It can never learn. It
stays dead forever. This is why **Leaky ReLU** exists.
"""
    ),
    code(
        """
# Let's compare them numerically on the same inputs.
import numpy as np

def sigmoid(x):    return 1 / (1 + np.exp(-x))
def tanh_(x):      return np.tanh(x)
def relu(x):      return np.maximum(0, x)
def leaky_relu(x): return np.where(x > 0, x, 0.01 * x)

inputs = [-5, -2, -0.5, 0, 0.5, 2, 5]

header = ("input", "sigmoid d", "tanh d", "relu d", "leaky d")
print(f"{header[0]:>8} {header[1]:>12} {header[2]:>10} {header[3]:>10} {header[4]:>10}")
for x in inputs:
    print(f"{x:>8} {sigmoid(x):>10.4f} {tanh_(x):>10.4f} "
          f"{relu(x):>10.4f} {leaky_relu(x):>12.4f}")
"""
    ),
    code(
        """
# The key property: the SLOPE (derivative).
# A large derivative means learning signals pass back easily.
def sigmoid_deriv(x):
    s = sigmoid(x)
    return s * (1 - s)

def tanh_deriv(x):
    return 1 - np.tanh(x) ** 2

def relu_deriv(x):
    # np.where works for both a single number and an array.
    return np.where(np.asarray(x) > 0, 1.0, 0.0)

def leaky_deriv(x):
    return np.where(np.asarray(x) > 0, 1.0, 0.01)

header = ("input", "sigmoid d", "tanh d", "relu d", "leaky d")
print(f"{header[0]:>8} {header[1]:>12} {header[2]:>10} {header[3]:>10} {header[4]:>10}")
for x in [-5, -2, -0.5, 0, 0.5, 2, 5]:
    print(f"{x:>8} {sigmoid_deriv(x):>12.5f} {tanh_deriv(x):>10.5f} "
          f"{relu_deriv(x):>10.5f} {leaky_deriv(x):>10.5f}")
print()
print("ReLU keeps a slope of exactly 1 for positive inputs — no vanishing.")
"""
    ),
    md(
        """
## 4.5 Choosing the output activation

This is where most beginner mistakes happen. **The output activation must
match the question you're asking.**

| Task | Output layer | Loss function |
|---|---|---|
| Regression (predict a number) | none (linear) | Mean Squared Error |
| Binary classification (yes/no) | 1 unit, `sigmoid` | Binary Cross Entropy |
| Multi-class classification (cat/dog/bird) | N units, `softmax` | Categorical Cross Entropy |

### Softmax: turning scores into probabilities

For multi-class problems, the output layer has one neuron per class. Each
produces a raw score. **Softmax** turns those scores into probabilities that
add up to 1.
"""
    ),
    diagram("draw_softmax"),
    code(
        """
# Softmax in code, and a couple of sanity checks.
import numpy as np

def softmax(scores):
    # Subtract the max first — this doesn't change the answer, but it stops
    # exp() from overflowing on large numbers.
    e = np.exp(scores - np.max(scores))
    return e / e.sum()

scores = np.array([2.0, 1.0, 0.5])
probs = softmax(scores)

print(\"Scores:\", scores)
print(\"Probabilities:\", np.round(probs, 4))
print(\"They sum to:\", probs.sum())
print()

# Sanity check 1: equal scores give equal probabilities.
print(\"Equal scores ->\", softmax(np.array([1.0, 1.0, 1.0])))
print()

# Sanity check 2: a bigger score means a bigger probability.
print(\"Big gap ->\", np.round(softmax(np.array([10.0, 0.0])), 4))
print()
print(\"Even a huge gap stays safe from overflow thanks to the max-subtraction.\")
"""
    ),
    md(
        """
## 4.6 Choosing the right activation in Keras

```python
# Hidden layers — ReLU is the default choice.
keras.layers.Dense(64, activation=\"relu\")

# Regression output — no activation.
keras.layers.Dense(1)

# Binary classification output.
keras.layers.Dense(1, activation=\"sigmoid\")

# Multi-class classification output.
keras.layers.Dense(3, activation=\"softmax\")
```

**A practical tip:** if your network won't train, check the output activation
before anything else. A `softmax` on a regression problem (or no activation
on a classification problem) will waste hours of your time.
"""
    ),
    code(
        """
# A quick experiment: can a tiny network learn the "circle" pattern?
# This is the classic XOR-like shape and shows why we need hidden layers.

rng = np.random.default_rng(42)

def make_circles(n=500):
    labels = rng.integers(0, 2, n)
    angles = rng.normal(0, 2 * np.pi, n)
    radii = 0.3 + rng.normal(0, 0.08, n)
    x = np.stack([radii * np.cos(angles), radii * np.sin(angles)], axis=1)
    return x, labels

X, y = make_circles()
X_train, X_test = X[:400], X[400:]
y_train, y_test = y[:400], y[400:]

def plot_decision_boundary(model, X, y, title):
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.scatter(X[:, 0], X[:, 1], c=y, cmap="coolwarm", s=18, edgecolors="none")
    xx, yy = np.meshgrid(np.linspace(-1.6, 1.6, 300), np.linspace(-1.6, 1.6, 300))
    grid = np.c_[xx.ravel(), yy.ravel()]
    zz = model.predict(grid, verbose=0).reshape(xx.shape)
    ax.contourf(xx, yy, zz, levels=20, cmap="coolwarm", alpha=0.28)
    ax.contour(xx, yy, zz, levels=[0.5], colors="k", linewidths=1.4)
    ax.set_title(title)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    show(fig)

# Model A: one layer, no hidden layer. It can only draw a straight line.
linear = keras.Sequential([
    keras.layers.Input(shape=(2,)),
    keras.layers.Dense(1, activation=\"sigmoid\"),
])
linear.compile(optimizer=\"adam\", loss=\"binary_crossentropy\", metrics=[\"accuracy\"])
linear.fit(X_train, y_train, epochs=300, verbose=0)
print(\"No hidden layer, test accuracy:\",
      f\"{linear.evaluate(X_test, y_test, verbose=0)[1]:.1%}\")
plot_decision_boundary(linear, X_test, y_test, \"No hidden layer (straight line)\")
"""
    ),
    code(
        """
# Model B: with hidden layers. It can draw a circle.
deep = keras.Sequential([
    keras.layers.Input(shape=(2,)),
    keras.layers.Dense(16, activation=\"relu\"),
    keras.layers.Dense(16, activation=\"relu\"),
    keras.layers.Dense(1, activation=\"sigmoid\"),
])
deep.compile(optimizer=\"adam\", loss=\"binary_crossentropy\", metrics=[\"accuracy\"])
deep.fit(X_train, y_train, epochs=300, verbose=0)
print(\"With hidden layers, test accuracy:\",
      f\"{deep.evaluate(X_test, y_test, verbose=0)[1]:.1%}\")
plot_decision_boundary(deep, X_test, y_test, \"With hidden layers (curved boundary)\")
"""
    ),
    md(
        """
## 4.7 Summary

- **Sigmoid** (0–1): output layer for binary classification. Vanishing gradient.
- **Tanh** (−1 to 1): zero-centred, better than sigmoid for hidden layers, still vanishes.
- **ReLU** (0 to ∞): the default for hidden layers. Slope of 1 on the positive side.
- **Leaky ReLU**: fixes "dying ReLU" by keeping a small slope for negatives.
- The **output activation must match the task**: none for regression, sigmoid
  for binary, softmax for multi-class.
- **Softmax** turns scores into probabilities summing to 1.
- Hidden layers let a network draw *curved* boundaries, not just straight lines.

**Next up (Notebook 5):** images — how pictures become numbers, and how to
classify them.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 05 — Representing images
# ==========================================================================

NB05 = [
    code(SETUP),
    md(
        """
# 5. How to Represent Images (and Colour Mixing)

Before a neural network can look at a picture, the picture has to become
numbers. This notebook covers exactly how.
"""
    ),
    md(
        """
## 5.1 A picture is a grid of numbers

An image is a grid of **pixels**. Each pixel holds a number saying how bright
it is.

A greyscale image is a 2D grid. A colour image is a 3D grid — three numbers
per pixel, one for each of red, green and blue.

In code, an image is a NumPy array:
- greyscale: shape `(height, width)`
- colour: shape `(height, width, 3)`
"""
    ),
    diagram("draw_pixel_grid"),
    code(
        """
# Build a tiny image by hand and look at the numbers behind it.
import numpy as np
import matplotlib.pyplot as plt

# A 3x3 image where each pixel is one of three colours.
tiny = np.array([
    [[255,   0,   0], [  0, 255,   0], [  0,   0, 255]],
    [[  0, 255,   0], [255, 255,   0], [  0,   0, 255]],
    [[  0,   0, 255], [255,   0,   0], [  0, 255,   0]],
], dtype=np.uint8)

print(\"Shape:\", tiny.shape, \"(height, width, channels)\")
print(\"One pixel's three numbers:\", tiny[0, 0], \"-> red, green, blue\")

fig, ax = plt.subplots(figsize=(4.5, 4.5))
ax.imshow(tiny)
ax.set_title(\"3x3 image, 3 colour channels\")
ax.set_xticks(range(3)); ax.set_yticks(range(3))
ax.grid(True, color=\"white\", linewidth=2)
show(fig)
"""
    ),
    md(
        """
## 5.2 Colour mixing: the clear explanation

Here is the part people get confused about, so let's do it properly.

**Each pixel has three numbers, one for each primary colour:**

- **R** (red) — how much red
- **G** (green) — how much green
- **B** (blue) — how much blue

Each number goes from **0 to 255**.

- `0` means "none of this colour"
- `255` means "as much as possible"

**How the three combine:**

```
(R, G, B)
(255,   0,   0)  ->  pure RED
(  0, 255,   0)  ->  pure GREEN
(  0,   0, 255)  ->  pure BLUE
(255, 255, 255)  ->  pure WHITE  (all the light you can make)
(  0,   0,   0)  ->  pure BLACK (no light at all)
```

**Why is white "all the light" and black "none"?**

This is the crucial bit. Screens are made of tiny lamps. A lamp that is *off*
emits nothing — you see black. A lamp turned all the way *up* emits as much
light as it can — you see its full colour.

So pixels work by **adding light**:

- All three lamps off → black
- Red lamp full, others off → red
- All three lamps full → white

And that's the answer to the classic question:
"""
    ),
    md(
        """
> **Why does mixing all the colours give you white, not a muddy brown?**

Because **light adds**. Red light + green light + blue light really does
contain all the visible wavelengths, and our eyes read that as white.

Compare with **paint**, where colours *subtract*. Blue paint + yellow paint
absorbs most wavelengths and gives you green. That works because paint works
by removing light, not adding it.

So: **light is additive (RGB), paint is subtractive (CMYK).** Screens use RGB
because they add light. Printers use CMYK because paint removes it.
"""
    ),
    code(
        """
# Let's mix some colours and see what we get.
import matplotlib.pyplot as plt
import numpy as np

def show_colour(r, g, b, label):
    fig, ax = plt.subplots(figsize=(2.6, 2.6))
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, facecolor=(r / 255, g / 255, b / 255)))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\\n({r}, {g}, {b})", fontsize=10)
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_visible(False)
    show(fig)

# The three primaries, and what happens when you mix them.
show_colour(255, 0, 0, "Red")
show_colour(0, 255, 0, "Green")
show_colour(0, 0, 255, "Blue")
show_colour(255, 255, 255, "White (all on)")
show_colour(0, 0, 0, "Black (all off)")
show_colour(255, 255, 0, "Yellow (R+G)")
"""
    ),
    code(
        """
# The full 3x3 colour grid: every combination of 0 / 128 / 255.
levels = [0, 128, 255]
fig, axes = plt.subplots(3, 3, figsize=(6.5, 6.5))
for i, r in enumerate(levels):
    for j, g in enumerate(levels):
        b = levels[(i + j) % 3]
        ax = axes[i][j]
        ax.add_patch(plt.Rectangle((0, 0), 1, 1,
                                    facecolor=(r / 255, g / 255, b / 255)))
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"R{r} G{g} B{b}", fontsize=8)
        for s in ("top", "right", "left", "bottom"):
            ax.spines[s].set_visible(False)
fig.suptitle("Mixing light: each step adds more colour", fontsize=12)
fig.tight_layout()
show(fig)
"""
    ),
    md(
        """
## 5.3 Why pixels aren't enough

Here's a problem with the "picture = grid of numbers" idea.

A 28×28 greyscale image has **784 numbers**. A 224×224 colour image has
**150,528 numbers**. If a network treats each number as its own separate
input, it has to learn everything from scratch — and it has no idea that
neighbouring pixels are related.

**Convolutions** solve this. A convolution slides a small window (say 3×3)
over the image and looks for the same pattern everywhere. It's the same
"detector" applied at every position.

- Layer 1 might detect **edges**.
- Layer 2 might combine edges into **corners**.
- Layer 3 might combine corners into **shapes**.

This is exactly the hierarchical idea from Notebook 2 — but applied to
images, and it's why convolutional networks work so well on pictures.
"""
    ),
    code(
        """
# What the raw numbers look like to a computer.
# This is the famous MNIST digit dataset.
from tensorflow.keras.datasets import mnist

(x_train, y_train), (x_test, y_test) = mnist.load_data()
print(\"Training images:\", x_train.shape, \"-> 60000 images of 28x28 pixels\")
print(\"Pixel values range from\", x_train.min(), \"to\", x_train.max())
print()

fig, axes = plt.subplots(2, 6, figsize=(11, 4))
for i in range(12):
    ax = axes[i // 6][i % 6]
    ax.imshow(x_train[i], cmap=\"gray\")
    ax.set_title(f"digit: {y_train[i]}\", fontsize=10)
    ax.set_xticks([]); ax.set_yticks([])
fig.suptitle(\"What a computer 'sees' — just numbers in a grid\", fontsize=12)
fig.tight_layout()
show(fig)
"""
    ),
    code(
        """
# And the raw numbers themselves, for one digit.
fig, ax = plt.subplots(figsize=(6, 6))
ax.imshow(x_train[0], cmap=\"gray\", interpolation=\"nearest\")
for row in range(28):
    for col in range(28):
        v = x_train[0][row, col]
        if v > 0:
            ax.text(col, row, str(v), ha=\"center\", va=\"center\", fontsize=4,
                    color=\"white\" if v < 128 else \"black\")
ax.set_title(f\"Digit {y_train[0]} as raw numbers (0=black, 255=white)\", fontsize=11)
ax.set_xticks([]); ax.set_yticks([])
fig.tight_layout()
show(fig)
"""
    ),
    md(
        """
## 5.4 Normalising the pixels

Notice the pixel values above go from 0 to 255. Neural networks prefer
**small** numbers, roughly in the range −1 to 1.

The simplest fix is to divide by 255:

```python
x = x / 255.0     # now everything is between 0.0 and 1.0
```

This is called **normalising** (or scaling), and it makes training faster and
more stable. You'll see it in almost every example in this course.

Sometimes people go further and subtract the mean too, so the data is
centred on zero.
"""
    ),
    code(
        """
# Before and after normalising.
print(\"Before:\", x_train[0].min(), \"to\", x_train[0].max())
normalised = x_train.astype(\"float32\") / 255.0
print(\"After: \", round(float(normalised.min()), 3), \"to\", round(float(normalised.max()), 3))
print()
print(\"Networks work best with small numbers, so this step matters.\")
"""
    ),
    md(
        """
## 5.5 Summary

- A picture is a **grid of numbers**: `(height, width)` for greyscale,
  `(height, width, 3)` for colour.
- Each colour pixel has **R, G, B** values from **0 to 255**.
- **Light adds**: red + green + blue = white. Screens add light; paint
  subtracts it (that's CMYK).
- Pixels alone aren't enough — **convolutions** detect the same pattern
  everywhere, building features layer by layer.
- **Normalise** pixel values to 0–1 before feeding them to a network.

**Next up (Notebook 6):** put it all together — a convolutional network that
actually classifies images.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 06 — ANN for image classification
# ==========================================================================

NB06 = [
    code(SETUP),
    md(
        """
# 6. ANN for Image Classification

Now let's build a network that actually **classifies** images, and train it on
real data.

We'll use **Fashion-MNIST** — 70,000 small greyscale pictures of clothes:
t-shirt, trouser, pullover, dress, coat, sandal, shirt, sneaker, bag, boot.
"""
    ),
    md(
        """
## 6.1 What a classifier outputs

For 10 classes, the output layer has **10 neurons**. Each one is a
"voter" for its class.

- If we use a **softmax** activation, each output is a probability and they
  sum to 1.
- The class with the highest probability is our prediction.
"""
    ),
    diagram("draw_softmax"),
    md(
        """
## 6.2 The loss function: categorical cross-entropy

When the model predicts probabilities, the natural way to score it is
**categorical cross-entropy**.

The intuition: cross-entropy measures *surprise*. If the model is certain and
wrong, the loss is huge. If the model is uncertain, the loss is small.

- Model says 90% cat, truth is cat → tiny loss, happy.
- Model says 90% cat, truth is dog → **big** loss, and a strong signal to
  adjust the weights.

We'll look at loss functions properly in Notebook 11.
"""
    ),
    code(
        """
# Load the data.
import numpy as np
import matplotlib.pyplot as plt
from tensorflow import keras
from tensorflow.keras.datasets import fashion_mnist

(x_train, y_train), (x_test, y_test) = fashion_mnist.load_data()

print(\"Train:\", x_train.shape, \" Test:\", x_test.shape)
print(\"Classes:\", np.unique(y_train))
"""
    ),
    code(
        """
# Class names so we can show real labels.
class_names = [\"T-shirt\", \"Trouser\", \"Pullover\", \"Dress\", \"Coat\",
               \"Sandal\", \"Shirt\", \"Sneaker\", \"Bag\", \"Boot\"]

fig, axes = plt.subplots(2, 6, figsize=(11, 4))
for i in range(12):
    ax = axes[i // 6][i % 6]
    ax.imshow(x_train[i], cmap=\"gray\")
    ax.set_title(class_names[y_train[i]], fontsize=10)
    ax.set_xticks([]); ax.set_yticks([])
fig.suptitle(\"Fashion-MNIST — 28x28 greyscale clothing photos\", fontsize=12)
fig.tight_layout()
show(fig)
"""
    ),
    md(
        """
## 6.3 Two ways to build the network

**Option A — plain neural network (ANN).** Flatten the image into one long
row of numbers, then use `Dense` layers.

- Simple to understand.
- But it **throws away the shape** of the image. A pixel at the top-left and
  the same pixel at the bottom-right become just two numbers in a list — the
  network has to learn that position matters from scratch.

**Option B — convolutional network (CNN).** Use `Conv2D` layers, which keep
the 2D structure and look for the same pattern everywhere.

- Much better at images. This is what you should use.
- Needs a little more explanation.

Let's build **both** and compare. Seeing the difference makes the point
better than any amount of talking about it.
"""
    ),
    code(
        """
# Prepare the data: normalise and reshape.
# Normalise pixels to 0-1.
x_train = x_train.astype(\"float32\") / 255.0
x_test = x_test.astype(\"float32\") / 255.0

# For the CNN we need a channel dimension: (batch, height, width, channels)
x_train_cnn = x_train.reshape(-1, 28, 28, 1)
x_test_cnn = x_test.reshape(-1, 28, 28, 1)

print(\"Flat shape (for ANN):\", x_train.shape)
print(\"CNN shape:            \", x_train_cnn.shape)
"""
    ),
    md(
        """
## 6.4 The CNN architecture

Let's decode it piece by piece:

```
keras.layers.Input(shape=(28, 28, 1)),
keras.layers.Conv2D(32, (3, 3), activation=\"relu\")
```
- **32 filters** — 32 different "detectors". One might spot horizontal
  edges, another vertical ones, another curves.
- **(3, 3)** — each filter is a 3×3 window.
- Output size: 28×28 → **26×26** (the window shrinks the picture by 2 each
  side).

```
keras.layers.MaxPooling2D((2, 2))
```
- Takes each 2×2 block and keeps the **largest** number.
- Halves the size: 26×26 → **13×13**.

```
keras.layers.Flatten()
```
- Turns 13×13×64 into one long row: **10,816 numbers**.

```
keras.layers.Dense(10, activation=\"softmax\")
```
- 10 outputs, one per clothing class, as probabilities.
"""
    ),
    code(
        """
# Build the CNN.
cnn = keras.Sequential([
    keras.layers.Input(shape=(28, 28, 1)),
    keras.layers.Conv2D(32, (3, 3), activation=\"relu\"),
    keras.layers.MaxPooling2D((2, 2)),
    keras.layers.Conv2D(64, (3, 3), activation=\"relu\"),
    keras.layers.MaxPooling2D((2, 2)),
    keras.layers.Flatten(),
    keras.layers.Dense(64, activation=\"relu\"),
    keras.layers.Dense(10, activation=\"softmax\"),
])

cnn.compile(
    optimizer=\"adam\",
    loss=\"sparse_categorical_crossentropy\",   # labels are 0-9 integers
    metrics=[\"accuracy\"],
)
cnn.summary()
"""
    ),
    md(
        """
## 6.5 Training it

Two arguments to `fit` matter a lot:

- **epochs** — how many times the model sees the whole training set.
- **validation_split** — a slice of the training data held back to check
  progress on unseen data during training.
"""
    ),
    code(
        """
history = cnn.fit(
    x_train_cnn, y_train,
    epochs=15,
    batch_size=64,
    validation_split=0.15,
    verbose=0,
)

print(\"Final training accuracy:\", f\"{history.history['accuracy'][-1]:.2%}\")
print(\"Final validation accuracy:\", f\"{history.history['val_accuracy'][-1]:.2%}\")
"""
    ),
    code(
        """
# Plot the learning curves.
fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(history.history[\"accuracy\"], label=\"training\", color=\"#2f6fb2\")
ax.plot(history.history[\"val_accuracy\"], label=\"validation\", color=\"#e08b2f\")
ax.set_xlabel(\"epoch\")
ax.set_ylabel(\"accuracy\")
ax.set_title(\"Learning curves — is the model overfitting?\")
ax.legend()
for s in (\"top\", \"right\"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 6.6 Let's compare with the plain ANN

Now the same task with a plain neural network that flattens the image.
"""
    ),
    code(
        """
ann = keras.Sequential([
    keras.layers.Input(shape=(28, 28)),
    keras.layers.Flatten(),
    keras.layers.Dense(128, activation=\"relu\"),
    keras.layers.Dense(64, activation=\"relu\"),
    keras.layers.Dense(10, activation=\"softmax\"),
])
ann.compile(optimizer=\"adam\",
             loss=\"sparse_categorical_crossentropy\",
             metrics=[\"accuracy\"])

hist_ann = ann.fit(x_train, y_train, epochs=15, batch_size=64,
                    validation_split=0.15, verbose=0)

cnn_acc = cnn.evaluate(x_test_cnn, y_test, verbose=0)[1]
ann_acc = ann.evaluate(x_test, y_test, verbose=0)[1]

print(f\"CNN test accuracy: {cnn_acc:.2%}\")
print(f\"ANN test accuracy: {ann_acc:.2%}\")
print()
print(\"The CNN wins — it keeps the image's 2D structure.\")
"""
    ),
    code(
        """
# Look at some predictions, including the ones we got wrong.
# NOTE: the CNN was trained on (N, 28, 28, 1), so we must predict on the
# reshaped version -- feeding the flat (N, 28, 28) gives a 3D tensor and
# the convolution layer refuses it.
preds = cnn.predict(x_test_cnn, verbose=0)
pred_classes = preds.argmax(axis=1)

fig, axes = plt.subplots(3, 6, figsize=(11, 6))
shown = 0
for i in range(len(x_test)):
    if pred_classes[i] != y_test[i] and shown < 6:
        ax = axes[shown // 6][shown % 6]
        ax.imshow(x_test[i], cmap=\"gray\")
        ax.set_title(f\"true: {class_names[y_test[i]]}\\npred: {class_names[pred_classes[i]]}\",
                     fontsize=9)
        ax.set_xticks([]); ax.set_yticks([])
        shown += 1
fig.suptitle(\"Some mistakes — these are genuinely hard cases\", fontsize=12)
fig.tight_layout()
show(fig)
"""
    ),
    md(
        """
## 6.7 Summary

- Fashion-MNIST: 70,000 28×28 greyscale clothing images, 10 classes.
- **CNN** beats a plain **ANN** on images because it keeps the 2D structure
  and reuses the same detector everywhere.
- A CNN is: `Conv2D` (find patterns) → `MaxPooling2D` (shrink) → `Flatten`
  → `Dense` (decide).
- Use `softmax` for the output layer with 10 classes, and
  `sparse_categorical_crossentropy` as the loss.
- Always look at the **validation** curve to spot overfitting.

**Next up (Notebook 7):** regression — predicting numbers instead of labels.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 07 — ANN for regression
# ==========================================================================

NB07 = [
    code(SETUP),
    md(
        """
# 7. ANN for Regression

Regression is the same idea as classification, but instead of predicting a
*label*, you predict a **number**.

- Classification: "this is a shoe" (a category)
- Regression: "this house costs 450,000" (a quantity)

The setup is almost identical — the differences are small but important.
"""
    ),
    md(
        """
## 7.1 What changes for regression

| | Classification | Regression |
|---|---|---|
| Output layer | `softmax` or `sigmoid` | **none** (linear) |
| Output per example | one per class | **one** number |
| Loss | cross-entropy | **mean squared error** |
| Output means | probability | the predicted value |

The **no activation on the output** is the crucial one. A `softmax` would
force your prediction into 0–1, which is wrong for a house price.
"""
    ),
    code(
        """
# Regression with the California housing dataset.
# It predicts the median house value (in units of $100,000) from 8 features.
import numpy as np
import matplotlib.pyplot as plt
from tensorflow import keras
from sklearn.datasets import fetch_california_housing
from sklearn.model_selection import train_test_split

housing = fetch_california_housing()
X, y = housing.data, housing.target

print(\"Data shape:\", X.shape)
print(\"Feature names:\")
for i, n in enumerate(housing.feature_names):
    print(f\"  {i}: {n}\")
print()
print(\"Target (median house value, in $100,000s):\")
print(\"  min\", round(y.min(), 2), \" max\", round(y.max(), 2), \" mean\", round(y.mean(), 2))
"""
    ),
    code(
        """
# Normalise the features — prices and room counts have wildly different scales.
# Without this the network struggles badly.
from sklearn.preprocessing import StandardScaler

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

print(\"Before scaling, feature 0 (Latitude):\")
print(\"  mean\", round(X_train[:, 0].mean(), 3), \" range\", round(X_train[:, 0].min(), 2),
      \"to\", round(X_train[:, 0].max(), 2))
print(\"After scaling:\")
print(\"  mean\", round(X_train_scaled[:, 0].mean(), 3), \" range\", round(X_train_scaled[:, 0].min(), 2),
      \"to\", round(X_train_scaled[:, 0].max(), 2))
print()
print(\"All features now sit on a similar scale. Much easier to learn from.\")
"""
    ),
    md(
        """
## 7.2 Building the regressor

Almost identical to the classifier — just different on the last layer and
different loss.
"""
    ),
    code(
        """
model = keras.Sequential([
    keras.layers.Input(shape=(X_train_scaled.shape[1],)),
    keras.layers.Dense(64, activation=\"relu\"),
    keras.layers.Dense(64, activation=\"relu\"),
    keras.layers.Dense(32, activation=\"relu\"),
    keras.layers.Dense(1),          # <-- NO activation. Linear output.
])

model.compile(optimizer=\"adam\", loss=\"mse\", metrics=[\"mae\"])
model.summary()
"""
    ),
    code(
        """
history = model.fit(
    X_train_scaled, y_train,
    epochs=30, batch_size=64, validation_split=0.15, verbose=0,
)

print(\"Final validation MAE: $%.0f\" % (history.history[\"val_mae\"][-1] * 100_000))
print(\"(that is roughly the average error per prediction)\")
"""
    ),
    code(
        """
# Plot predictions against reality.
preds = model.predict(X_test_scaled, verbose=0).flatten()

fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(y_test, preds, alpha=0.35, s=18, color=\"#2f6fb2\", edgecolors=\"none\")
lims = [min(y_test.min(), preds.min()), max(y_test.max(), preds.max())]
ax.plot(lims, lims, \"--\", color=\"#e08b2f\", linewidth=2, label=\"perfect prediction\")
ax.set_xlabel(\"actual value ($100k)\")
ax.set_ylabel(\"predicted value ($100k)\")
ax.set_title(\"Predicted vs actual\")
ax.legend()
for s in (\"top\", \"right\"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 7.3 The MSE loss, in plain words

**Mean squared error** = average of (prediction − truth)².

Two details worth understanding:

1. **Why square it?** Squaring punishes big errors much harder than small
   ones. An error of 10 counts as 100; an error of 2 counts as 4. This
   pushes the network to fix large mistakes first.

2. **Why "mean"?** We average over all examples so the loss doesn't depend
   on how many examples we have.

**Watch out:** squaring also makes the loss sensitive to **outliers** — one
crazy prediction can dominate the whole loss. When outliers are likely, use
**Mean Absolute Error** instead (which is why this model reports MAE too).
"""
    ),
    code(
        """
# Show why MSE punishes outliers harder than MAE.
import numpy as np

truth = np.array([100.0, 100.0, 100.0, 100.0])
preds = np.array([101.0,  99.0,  95.0, 150.0])   # last one is a big miss

mse = np.mean((preds - truth) ** 2)
mae = np.mean(np.abs(preds - truth))

print(\"Predictions:\", preds)
print()
print(f\"MSE (mean squared error): {mse:8.1f}   <- dominated by the 150\")
print(f\"MAE (mean absolute error): {mae:8.1f}   <- treats all errors more equally\")
print()
print(\"Notice how much bigger MSE is. One outlier took over the whole loss.\")
"""
    ),
    md(
        """
## 7.4 Regression vs classification, side by side

Let's prove the difference by trying to use the *wrong* setup and watching it
fail. This is a great way to remember which is which.
"""
    ),
    code(
        """
# WRONG: using softmax for a regression problem.
wrong = keras.Sequential([
    keras.layers.Input(shape=(X_train_scaled.shape[1],)),
    keras.layers.Dense(64, activation=\"relu\"),
    keras.layers.Dense(1, activation=\"softmax\"),   # <-- WRONG for regression
])
wrong.compile(optimizer=\"adam\", loss=\"mse\")
wrong.fit(X_train_scaled, y_train, epochs=10, batch_size=64, verbose=0)

p = wrong.predict(X_test_scaled, verbose=0).flatten()
print(\"With softmax output, every prediction is between 0 and 1:\")
print(\"  range:\", round(p.min(), 4), \"to\", round(p.max(), 4))
print(\"  but the real house prices range from\", round(y_test.min(), 2), \"to\", round(y_test.max(), 2))
print()
print(\"It literally cannot express the answer. A softmax always outputs\")
print(\"probabilities that sum to 1, so it can't output a price of 450,000.\")
"""
    ),
    code(
        """
# RIGHT: linear output. Now the predictions can be any number.
right_preds = model.predict(X_test_scaled, verbose=0).flatten()
print(\"With a linear output:\")
print(\"  range:\", round(right_preds.min(), 2), \"to\", round(right_preds.max(), 2))
print()
print(\"That matches the real range of house prices. Much better.\")
"""
    ),
    md(
        """
## 7.5 Summary

- Regression predicts a **number**: no activation on the output layer, one
  output per example, MSE loss.
- **Always normalise your features** — housing features have wildly
  different scales and the network needs them comparable.
- **MSE** punishes large errors harder than MAE (because of the square), and
  is therefore sensitive to outliers.
- Using the wrong output activation (e.g. `softmax` for regression) makes
  the task literally impossible, not just harder.

**Next up (Notebook 8):** sequence data — the moment we need a network that
remembers.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 08 — Sequence data and forecasting
# ==========================================================================

NB08 = [
    code(SETUP),
    md(
        """
# 8. Sequence Data and Forecasting

Everything so far looked at one picture at a time. Now we look at something
that has **order**: a sequence of numbers over time.

- Yesterday's temperature
- This month's sales
- The last 10 stock prices

These are called **time series** or **sequence data**.
"""
    ),
    md(
        """
## 8.1 Why order matters

Imagine two people hold the same numbers: `1, 2, 3, 4, 5`.

If they are a **temperature reading** each hour, the temperature is *rising*.

If they are a **count** of people in a room at 5-minute intervals, the room is
*filling up*.

Same numbers. Completely different meaning. **Order is the information.**

A normal neural network throws order away. It sees a bag of inputs, not a
story. For sequences, we need a network that **remembers**.
"""
    ),
    diagram("draw_sequence_series"),
    md(
        """
## 8.2 The forecasting setup

The classic forecasting task:

> Given the **last N values** in a series, predict the **next value**.

We slide a window along the series:

```
inputs  ->  [1.0, 2.0, 3.0, 4.0]  ->  predict  5.0
inputs  ->  [2.0, 3.0, 4.0, 5.0]  ->  predict  6.0
inputs  ->  [3.0, 4.0, 5.0, 6.0]  ->  predict  7.0
```

Each training example is a **window** of past values plus the answer that came
after it.

This is exactly how you turn a time series into a supervised learning
dataset — the same "features → label" trick as always.
"""
    ),
    code(
        """
# Build a synthetic series: a sine wave with a slow upward drift and noise.
rng = np.random.default_rng(42)

n = 400
t = np.arange(n)
series = (np.sin(t / 8.0) * 2.0
          + 0.01 * t
          + rng.normal(0, 0.25, n))

print("Series length:", len(series))
print("First 8 values:", np.round(series[:8], 2))
print("Last 8 values: ", np.round(series[-8:], 2))

fig, ax = plt.subplots(figsize=(10, 3.6))
ax.plot(t, series, color="#2f6fb2", linewidth=1.6)
ax.set_xlabel("time step")
ax.set_ylabel("value")
ax.set_title("A synthetic time series")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 8.3 Turning the series into a dataset

We write a small helper that does the windowing. This is the single most
important piece of code in this notebook.

- `window` = how many past values we look at.
- We walk along the series, and for each position we grab the `window`
  values *before* it and the value *at* it as the answer.
"""
    ),
    code(
        """
def make_windows(series, window):
    '''Turn a 1-D series into (X, y).

    X[i] = series[i-window : i]   (the past)
    y[i] = series[i]             (the future we want to predict)
    '''
    X = []
    y = []
    for i in range(window, len(series)):
        X.append(series[i - window : i])
        y.append(series[i])
    return np.array(X), np.array(y)


WINDOW = 20
X_seq, y_seq = make_windows(series, WINDOW)

print("X shape:", X_seq.shape, " (examples, window)")
print("y shape:", y_seq.shape, " (examples,)")
print()
print("First window (the 20 values we look back at):")
print(np.round(X_seq[0], 2))
print("The answer we want to predict:", round(y_seq[0], 2))
"""
    ),
    md(
        """
## 8.4 The simplest possible forecaster

Before jumping to fancy networks, let's ask: **how good can we do with
nothing clever at all?**

The simplest guess is: *the next value is probably the same as the last
value*. For a smooth series like this, that's a surprisingly strong baseline.

Let's measure it.
"""
    ),
    code(
        """
# Split into train and test. Important: split by TIME, not randomly.
# Randomly shuffling a time series would let the model "see the future".
split = int(len(X_seq) * 0.8)
X_train, X_test = X_seq[:split], X_seq[split:]
y_train, y_test = y_seq[:split], y_seq[split:]

print("Train examples:", len(X_train))
print("Test examples: ", len(X_test))
print()

# Baseline: predict the last value of the window.
naive = X_test[:, -1]
baseline_mse = np.mean((naive - y_test) ** 2)

print(\"Naive baseline (repeat last value) MSE:\", round(baseline_mse, 5))
print(\"Baseline MAE:\", round(np.mean(np.abs(naive - y_test)), 5))
"""
    ),
    md(
        """
## 8.5 The autoregressive linear model

Now let's do slightly better with a **linear model**.

The idea: treat each position in the window as its own input feature.
A window of 20 values becomes 20 numbers, and we predict:

```
y = w1*x1 + w2*x2 + ... + w20*x20 + b
```

This is called an **autoregressive** model because each prediction uses only
**past** values of the series to predict the **next** one.

Note: it's a linear model, so it can't capture curves... but the series is
made of a few repeating shapes, so a linear model can learn the *local*
pattern very well.
"""
    ),
    code(
        """
from sklearn.linear_model import LinearRegression

lin = LinearRegression()
lin.fit(X_train, y_train)

lin_pred = lin.predict(X_test)
lin_mse = np.mean((lin_pred - y_test) ** 2)

print(\"Linear model MSE:\", round(lin_mse, 5))
print(\"Naive baseline MSE:\", round(baseline_mse, 5))
print()
print(f\"Improvement: {(1 - lin_mse / baseline_mse):.1%} better than the baseline\")
print()
print(\"The 5 largest weights (which recent values matter most):\")
order = np.argsort(np.abs(lin.coef_))[::-1][:5]
for i in order:
    print(f\"  position {i:2d} (that is {WINDOW - i} steps back): weight {lin.coef_[i]:+.3f}\")
"""
    ),
    md(
        """
## 8.6 Proof that the linear model works

Here's the cool part: **why** does the linear model work so well on this?

Look at the sine wave. Over a window of 20 steps, the wave is roughly a
straight line going up or down. So:

```
next value  ≈  last value  +  (slope of the window)  ×  1 step
```

That's a **linear** relationship! The linear model discovers the slope on its
own.

Let's prove it by making the sine wave *much* faster, so a window of 20
covers a full wave and is no longer straight. The linear model should get
*worse*, because the assumption breaks.
"""
    ),
    code(
        """
# Same helper, but a much faster wave and a shorter window.
n2 = 600
t2 = np.arange(n2)
fast_series = np.sin(t2 / 2.0) * 2.0 + rng.normal(0, 0.1, n2)

X2, y2 = make_windows(fast_series, WINDOW)
split2 = int(len(X2) * 0.8)
X2_train, X2_test = X2[:split2], X2[split2:]
y2_train, y2_test = y2[:split2], y2[split2:]

lin2 = LinearRegression().fit(X2_train, y2_train)
pred2 = lin2.predict(X2_test)

naive2 = X2_test[:, -1]

print(\"Fast wave (no straight line inside the window):\")
print(\"  Naive baseline MSE:\", round(np.mean((naive2 - y2_test) ** 2), 5))
print(\"  Linear model MSE:   \", round(np.mean((pred2 - y2_test) ** 2), 5))
print()
print(\"Compare with the slow wave, where the linear model won easily.\")
print(\"The linear model struggles when the series curves inside the window.\")
"""
    ),
    md(
        """
## 8.7 Plot the predictions

Let's see the fit in action — the classic picture of a forecaster chasing a
wavy line.
"""
    ),
    code(
        """
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.plot(y_test, color="#8a97a6", linewidth=1.8, label=\"actual\")
ax.plot(lin_pred, color=\"#e08b2f\", linewidth=1.8, label=\"linear model\")
ax.plot(naive, color=\"#2f6fb2\", linewidth=1.2, alpha=0.8, label=\"naive baseline\")
ax.set_xlabel(\"test example\")
ax.set_ylabel(\"value\")
ax.set_title(\"Forecasting the next value in the series\")
ax.legend(fontsize=9.5)
for s in (\"top\", \"right\"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 8.8 Summary

- **Sequence data** has order, and that order carries the meaning.
- Forecasting = "given the last N values, predict the next one". We build
  that dataset by sliding a window along the series.
- **Always split time series by time**, never randomly. Random shuffling
  leaks the future into the training set.
- An **autoregressive linear model** treats each position in the window as a
  separate feature. It works brilliantly when the series looks like a straight
  line inside the window, and poorly when it curves.
- That limitation is exactly what motivates **RNNs** (Notebook 9), which learn
  a shared rule for reading a window of any length.

**Next up (Notebook 9):** building an RNN from scratch.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 09 — Recurrent Neural Networks
# ==========================================================================

NB09 = [
    code(SETUP),
    md(
        """
# 9. Recurrent Neural Networks

The linear model from Notebook 8 has one big flaw: **it only works for a
fixed-length window.** Change the window from 20 to 30 and you need 30 new
weights.

An **RNN** fixes this. It learns **one small rule** and applies that same rule
over and over, one time step at a time.
"""
    ),
    diagram("draw_rnn_unrolled"),
    md(
        """
## 9.1 The core idea: a memory that gets updated

An RNN reads the series one number at a time. At each step it keeps a
**hidden state** `h` — a little summary of everything it has seen so far.

At time `t`:

```
new_state = activation( weight_x * x_t  +  weight_h * h_{t-1}  +  bias )
output_t  = activation( weight_out * new_state  +  bias_out )
```

Three things to notice:

1. **The same weights are reused at every step.** That's the "recurrent" part.
2. **The state carries information forward**, so the network has memory.
3. The output at each step is a function of everything up to that point.
"""
    ),
    code(
        """
# A single RNN cell, written out in plain numpy.
# No TensorFlow -- we want to SEE the mechanism.

def rnn_cell(x, h_prev, params):
    '''One step of an RNN.

    x       : the current input (a vector)
    h_prev  : the previous hidden state (a vector)
    params  : dict of weights
    returns : (new hidden state, output)
    '''
    # 1. Combine the current input and the memory.
    #    Everything is kept as a COLUMN vector (shape (H, 1)) so the matrix
    #    multiplications line up: Wx is (H, 1), Wh is (H, H), and the bias
    #    is (H, 1). If h were a flat (H,) vector the two matrix products
    #    would broadcast against each other and silently produce (H, H).
    x_col = np.asarray(x, dtype=\"float64\").reshape(-1, 1)
    h_col = np.asarray(h_prev, dtype=\"float64\").reshape(-1, 1)
    z = params[\"Wx\"] @ x_col + params[\"Wh\"] @ h_col + params[\"b\"].reshape(-1, 1)
    z = z.reshape(-1)
    # 2. Apply the activation -> this is the new memory.
    h = np.tanh(z)
    # 3. Turn the memory into an output.
    y = params[\"Wo\"] @ h + params[\"bo\"]
    return h, y


def rnn_forward(x_seq, h0, params):
    '''Run the cell over a whole sequence. Returns (all hidden states, outputs).'''
    h = h0
    hs = []
    ys = []
    for x in x_seq:
        h, y = rnn_cell(x, h, params)
        hs.append(h)
        ys.append(y)
    return np.array(hs), np.array(ys)
"""
    ),
    md(
        """
## 9.2 Let's watch the memory update

Here's a tiny RNN with **one hidden unit**, running over a short sequence.
We can print the state at each step and watch it change.
"""
    ),
    code(
        """
rng = np.random.default_rng(0)

# A tiny RNN: 1 input unit, 2 hidden units, 1 output unit.
H = 2
params = {
    \"Wx\": rng.normal(size=(H, 1)) * 0.5,   # input  -> hidden
    \"Wh\": rng.normal(size=(H, H)) * 0.5,   # hidden -> hidden
    \"b\":  np.zeros(H),
    \"Wo\": rng.normal(size=(1, H)) * 0.5,   # hidden -> output
    \"bo\": np.zeros(1),
}

seq = [1.0, 2.0, -1.0, 0.5, 3.0]

h0 = np.zeros(H)
hidden_states, outputs = rnn_forward(seq, h0, params)

print(\"Step | input | hidden state            | output\")
print(\"-----+-------+-------------------------+--------\")
for i, (x, h, y) in enumerate(zip(seq, hidden_states, outputs)):
    h_str = np.array2string(np.round(h, 3), separator=\", \", suppress_small=True)
    print(f\"  {i+1}  |  {x:+.2f}  | {h_str:>23}  | {float(y[0]):+.4f}\")
print()
print(\"The hidden state is the network's memory. It carries information forward.\")
"""
    ),
    md(
        """
## 9.3 The same thing, but with shapes done properly

Now let's do it the way you'd really write it, with **batches**. This is where
"paying attention to shapes" pays off.

The key insight for RNNs in Keras:

- Input shape: `(batch, timesteps, features)`
- The RNN layer wants `(batch, timesteps, features)` and internally handles
  the time loop for you.
- Output shape (default `return_sequences=False`): `(batch, units)` — just the
  last hidden state.
- Output shape (`return_sequences=True`): `(batch, timesteps, units)` — every
  hidden state.

Let's use Keras's `SimpleRNN` on the same forecasting task from Notebook 8 and
see if it beats the linear model.
"""
    ),
    code(
        """
# Rebuild the forecasting dataset (same as Notebook 8).
rng = np.random.default_rng(42)
n = 400
t = np.arange(n)
series = (np.sin(t / 8.0) * 2.0 + 0.01 * t + rng.normal(0, 0.25, n))

WINDOW = 20


def make_windows(series, window):
    X, y = [], []
    for i in range(window, len(series)):
        X.append(series[i - window : i])
        y.append(series[i])
    return np.array(X), np.array(y)


X_seq, y_seq = make_windows(series, WINDOW)
split = int(len(X_seq) * 0.8)
X_train, X_test = X_seq[:split], X_seq[split:]
y_train, y_test = y_seq[:split], y_seq[split:]

# Keras wants (batch, timesteps, features). Our window IS the timesteps.
# A window of 20 values with 1 feature each -> (N, 20, 1).
X_train_rnn = X_train.reshape(-1, WINDOW, 1)
X_test_rnn = X_test.reshape(-1, WINDOW, 1)
y_train_rnn = y_train.reshape(-1, 1)

print("RNN input shape (batch, timesteps, features):", X_train_rnn.shape)
print("RNN target shape (batch, 1):", y_train_rnn.shape)
"""
    ),
    md(
        """
## 9.4 Building the RNN model

One `SimpleRNN` layer, one `Dense` output. Note the `return_sequences` flag —
we want the **last** hidden state, because that summarises the whole window.
"""
    ),
    code(
        """
rnn = keras.Sequential([
    keras.layers.Input(shape=(WINDOW, 1)),
    keras.layers.SimpleRNN(16, activation=\"tanh\", return_sequences=False),
    keras.layers.Dense(1),
])

rnn.compile(optimizer=\"adam\", loss=\"mse\")
rnn.summary()
"""
    ),
    code(
        """
rnn_hist = rnn.fit(
    X_train_rnn, y_train_rnn,
    epochs=40, batch_size=32, validation_split=0.15, verbose=0,
)

rnn_pred = rnn.predict(X_test_rnn, verbose=0).flatten()
rnn_mse = np.mean((rnn_pred - y_test) ** 2)

from sklearn.linear_model import LinearRegression
lin = LinearRegression().fit(X_train, y_train)
lin_pred = lin.predict(X_test)
lin_mse = np.mean((lin_pred - y_test) ** 2)

naive_mse = np.mean((X_test[:, -1] - y_test) ** 2)

print(\"Test MSE:\")
print(\"  naive baseline:  \", round(naive_mse, 5))
print(\"  linear model:    \", round(lin_mse, 5))
print(\"  RNN:             \", round(rnn_mse, 5))
"""
    ),
    md(
        """
## 9.5 Why the RNN wins here

The linear model has **20 separate weights per output** — it memorises the
shape of *this particular window*.

The RNN has a much smaller set of weights that it **reuses at every step**.
That means:

- It can handle a window of **any length**.
- It has **fewer parameters**, so it needs less data.
- It learns a *rule for reading a window*, not a *table of window contents*.

Let's actually prove the "any length" claim: train on windows of 20, then test
on windows of 40.
"""
    ),
    code(
        """
# Train on windows of 20, test on windows of 40.
X_long, y_long = make_windows(series, 40)
split_long = int(len(X_long) * 0.8)
X_long_test = X_long[split_long:]
y_long_test = y_long[split_long:]

# Same trained RNN -- we did NOT retrain it.
rnn_long_pred = rnn.predict(X_long_test.reshape(-1, 40, 1), verbose=0).flatten()
rnn_long_mse = np.mean((rnn_long_pred - y_long_test) ** 2)

# The linear model CANNOT do this -- it expects exactly 20 features.
lin_long = LinearRegression().fit(X_long[:split_long], y_long[:split_long])
lin_long_pred = lin_long.predict(X_long_test)
lin_long_mse = np.mean((lin_long_pred - y_long_test) ** 2)

print(\"Windows of 40 (model was trained on windows of 20):\")
print(\"  linear model (retrained on 40):\", round(lin_long_mse, 5))
print(\"  RNN (no retraining at all):    \", round(rnn_long_mse, 5))
print()
print(\"The RNN handled a window twice as long without changing anything.\")
"""
    ),
    md(
        """
## 9.6 The long-distance problem

Here is the catch. The memory is passed along a **chain**:

```
h1 -> h2 -> h3 -> ... -> h50
```

Each step multiplies the influence by the same matrix. If that matrix shrinks
values (which `tanh` does), then information about step 1 is **almost gone** by
step 50. This is the **vanishing gradient** problem.

The gradient we use to update the weights has to travel back through all 50
steps, and each step shrinks it.

Let's *measure* it: train an RNN on a task where the answer depends on the
**first** element of a long sequence.
"""
    ),
    code(
        """
# A task where only the FIRST value matters.
# The network must remember step 1 across many steps.
LONG = 50
rng2 = np.random.default_rng(1)

N = 4000
first = rng2.uniform(-1, 1, N)
# Build the array with the LONGEST length we will test, so that slicing
# to a shorter length always works. (Slicing a 50-column array down to
# 100 columns would silently give the wrong number of rows.)
MAX_LEN = 100
noise = rng2.normal(0, 0.3, (N, MAX_LEN))
seqs = noise.copy()
seqs[:, 0] = first          # the signal is buried in position 0
labels = (first > 0).astype(float)

print(\"Task: is the FIRST value positive? The network must carry it 50 steps.\")

for length in [5, 50]:
    X_len = seqs[:, :length].reshape(-1, length, 1)
    model = keras.Sequential([
        keras.layers.Input(shape=(length, 1)),
        keras.layers.SimpleRNN(32, activation=\"tanh\"),
        keras.layers.Dense(1, activation=\"sigmoid\"),
    ])
    model.compile(optimizer=\"adam\", loss=\"binary_crossentropy\", metrics=[\"accuracy\"])
    model.fit(X_len, labels, epochs=30, batch_size=64, verbose=0, validation_split=0.1)
    acc = model.evaluate(X_len, labels, verbose=0)[1]
    print(f\"  sequence length {length:3d}: accuracy {acc:.1%}\")
"""
    ),
    code(
        """
# The same experiment with a LONGER training run for the long sequence,
# and with the gradient clipped -- to show it is a vanishing-gradient
# problem and not a hopeless task.

def run_long_distance(length, epochs=30):
    X_len = seqs[:, :length].reshape(-1, length, 1)
    model = keras.Sequential([
        keras.layers.Input(shape=(length, 1)),
        keras.layers.SimpleRNN(64, activation=\"tanh\"),
        keras.layers.Dense(1, activation=\"sigmoid\"),
    ])
    model.compile(optimizer=\"adam\", loss=\"binary_crossentropy\", metrics=[\"accuracy\"])
    model.fit(X_len, labels, epochs=epochs, batch_size=64, verbose=0)
    return model.evaluate(X_len, labels, verbose=0)[1]


print(\"Long-distance problem, with a bigger network and more epochs:\")
for length in [10, 50, 100]:
    acc = run_long_distance(length, epochs=60)
    print(f\"  sequence length {length:3d}: accuracy {acc:.1%}\")
print()
print(\"Accuracy drops as the sequence gets longer. That is the long-distance\")
print(\"problem: the signal fades on its way down the chain.\")
"""
    ),
    md(
        """
## 9.7 The fix: gates (coming up in Notebook 10)

We saw two problems:

1. **Vanishing gradient** — the memory fades.
2. **The same rule for every time step** — sometimes you want to *forget*
   old information, sometimes you want to *keep* it.

**GRU** and **LSTM** fix both by adding **gates**: little valves that decide
what to forget, what to remember, and what to output.

That's Notebook 10.

For now, let's summarise.
"""
    ),
    code(
        """
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.plot(range(1, len(rnn_hist.history[\"loss\"]) + 1),
        rnn_hist.history[\"loss\"], color=\"#2f6fb2\", linewidth=2.4, label=\"training loss\")
ax.plot(range(1, len(rnn_hist.history[\"val_loss\"]) + 1),
        rnn_hist.history[\"val_loss\"], color=\"#e08b2f\", linewidth=2.4, label=\"validation loss\")
ax.set_xlabel(\"epoch\")
ax.set_ylabel(\"MSE loss\")
ax.set_title(\"The RNN learning to forecast\")
ax.legend(fontsize=10)
for s in (\"top\", \"right\"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 9.8 Summary

- An RNN reads a sequence **one step at a time**, keeping a **hidden state**
  (its memory) that it updates and passes forward.
- The **same weights are reused at every step** — that is what makes it
  "recurrent" and what lets it handle sequences of any length.
- In Keras, RNN input shape is `(batch, timesteps, features)`.
  `return_sequences=True` gives you every hidden state;
  `False` gives you just the last one.
- On the forecasting task the RNN beat both the naive baseline and the
  linear model, and could handle a window twice as long without retraining.
- The weakness: **vanishing gradients**. Information fades over long
  sequences, so the network can't carry a signal from step 1 to step 50.

**Next up (Notebook 10):** GRU and LSTM — the gated fix for the
long-distance problem.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 10 — GRU and LSTM
# ==========================================================================

NB10 = [
    code(SETUP),
    md(
        """
# 10. GRU and LSTM — the gated fix

In Notebook 9 we saw the RNN's weakness: **information fades**. The memory is
passed down a long chain, and each step shrinks it a little.

GRU and LSTM fix this by adding **gates** — small valves that the network
learns to open and close.
"""
    ),
    diagram("draw_lstm_gates"),
    md(
        """
## 10.1 The forget gate

Think about reading a book. When you reach the end of a chapter, you don't
carry every detail of that chapter into the next one. You **forget** most of
it and keep only what matters.

That's the **forget gate**: it decides what fraction of the old memory to
throw away.

```
forget = sigmoid(Wf·[h_prev, x] + bf)
new_memory = forget * h_prev  +  (1 - forget) * candidate
```

- `forget` close to 1 → keep the old memory.
- `forget` close to 0 → wipe it and start fresh.

## 10.2 The input gate

The input gate decides what **new** information to write into the memory.

```
input_gate = sigmoid(Wi·[h_prev, x] + bi)
```

## 10.3 The output gate

The output gate decides what part of the memory to actually **show** as the
output at this step.

```
output_gate = sigmoid(Wo·[h_prev, x] + bo)
output = output_gate * tanh(new_memory)
```

## 10.4 LSTM vs GRU

**LSTM** has three gates and keeps the cell state separate from the hidden
state. **GRU** merges them and has only two gates (update + reset).

- **GRU**: simpler, fewer weights, usually trains faster.
- **LSTM**: more knobs, often better on long sequences.

Both are in Keras, and both are drop-in replacements for `SimpleRNN`.
"""
    ),
    md(
        """
## 10.5 Let's write an LSTM cell by hand

Before using the Keras version, let's see the mechanism. This is the exact
math Keras runs for you.
"""
    ),
    code(
        """
def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def lstm_cell(x, h_prev, c_prev, params):
    '''One step of an LSTM.

    Returns (h_new, c_new).
    '''
    # Combine the previous hidden state with the current input.
    # The scalar input is reshaped into a 1-element VECTOR so that
    # Wx (shape (3H, 1)) @ x gives a flat (3H,) result -- a (1, 1)
    # column would broadcast into a 2-D array instead.
    x_vec = np.asarray(x, dtype=\"float64\").reshape(-1)
    gates_input = params[\"Wh\"] @ h_prev + params[\"Wx\"] @ x_vec + params[\"b\"]
    h_dim = params[\"Wh\"].shape[1]

    # Split into the three gates. The combined vector holds 3 blocks of
    # h_dim entries each: forget, then input, then output.
    forget = sigmoid(gates_input[:h_dim])
    input_gate = sigmoid(gates_input[h_dim : 2 * h_dim])
    output_gate = sigmoid(gates_input[2 * h_dim : 3 * h_dim])

    # The candidate -- new information that COULD be written to memory.
    candidate = np.tanh(params[\"Wc\"] @ h_prev + params[\"Wcx\"] @ x_vec + params[\"bc\"])

    # Update the cell state: forget some, add some.
    c_new = forget * c_prev + input_gate * candidate

    # The output: only part of the cell state is exposed.
    h_new = output_gate * np.tanh(c_new)

    return h_new, c_new


def lstm_forward(x_seq, h0, c0, params):
    h, c = h0, c0
    hs, cs = [], []
    for x in x_seq:
        h, c = lstm_cell(x, h, c, params)
        hs.append(h)
        cs.append(c)
    return np.array(hs), np.array(cs)
"""
    ),
    md(
        """
Now let's run it on a short sequence and watch the gates. The gates are
interesting to look at: an LSTM that is "forgetting" will show a forget value
near 0.
"""
    ),
    code(
        """
rng = np.random.default_rng(3)

H = 3
lstm_params = {
    # One big matrix producing forget + input + output gates at once.
    \"Wh\": rng.normal(size=(3 * H, H)) * 0.4,
    \"Wx\": rng.normal(size=(3 * H, 1)) * 0.4,
    \"b\":  np.zeros(3 * H),
    \"Wc\":  rng.normal(size=(H, H)) * 0.4,
    \"Wcx\": rng.normal(size=(H, 1)) * 0.4,
    \"bc\":  np.zeros(H),
}

seq = [1.0, 0.0, -1.0, -1.0, 0.0, 2.0]

h0 = np.zeros(H)
c0 = np.zeros(H)
h_states, c_states = lstm_forward(seq, h0, c0, lstm_params)

print(\"Step | input | cell state c            | hidden state h\")
print(\"-----+-------+-------------------------+-------------------------\")
for i, (x, c, h) in enumerate(zip(seq, c_states, h_states)):
    c_str = np.array2string(np.round(c, 2), separator=\", \")
    h_str = np.array2string(np.round(h, 2), separator=\", \")
    print(f\"  {i+1}  |  {x:+.2f}  | {c_str:>23}  | {h_str:>23}\")
"""
    ),
    md(
        """
## 10.6 The long-distance problem, solved

Let's redo the exact experiment from Notebook 9 — remember the first value of
a long sequence — but this time with a **GRU** and an **LSTM** instead of a
plain RNN.
"""
    ),
    code(
        """
rng3 = np.random.default_rng(1)

N = 4000
MAX_LEN = 100
first = rng3.uniform(-1, 1, N)
seqs = rng3.normal(0, 0.3, (N, MAX_LEN))
seqs[:, 0] = first
labels = (first > 0).astype(float)


def build_rnn(kind, length, units=64):
    '''Build a plain RNN, a GRU or an LSTM for the long-distance task.'''
    layer = {
        \"rnn\": keras.layers.SimpleRNN,
        \"gru\": keras.layers.GRU,
        \"lstm\": keras.layers.LSTM,
    }[kind]
    return keras.Sequential([
        keras.layers.Input(shape=(length, 1)),
        layer(units),
        keras.layers.Dense(1, activation=\"sigmoid\"),
    ])


def run(kind, length, epochs=40):
    X_len = seqs[:, :length].reshape(-1, length, 1)
    model = build_rnn(kind, length)
    model.compile(optimizer=\"adam\", loss=\"binary_crossentropy\", metrics=[\"accuracy\"])
    model.fit(X_len, labels, epochs=epochs, batch_size=64, verbose=0)
    return model.evaluate(X_len, labels, verbose=0)[1]


print(\"Accuracy on the long-distance task (is the FIRST value positive?):\")
print()
print(f\"{'length':>8} {'RNN':>10} {'GRU':>10} {'LSTM':>10}\")
for length in [10, 50, 100]:
    r = run(\"rnn\", length)
    g = run(\"gru\", length)
    l = run(\"lstm\", length)
    print(f\"{length:>8} {r:>9.1%} {g:>9.1%} {l:>9.1%}\")
"""
    ),
    md(
        """
The plain RNN degrades as the sequence gets longer. The gated versions stay
sharp.

But there's a catch with the GRU and LSTM here: they have **more parameters**
(the LSTM has 4 sets of weights instead of 1), so they take longer to train.
Sometimes a bigger learning rate helps. Let's use the **Adam** optimiser,
which we're about to meet in Notebook 12 — it adapts the step size for us.
"""
    ),
    md(
        """
## 10.7 GRU vs LSTM on the forecasting task

Let's go back to the sine-wave forecasting task from Notebooks 8 and 9 and
compare all three network types.
"""
    ),
    code(
        """
# Rebuild the forecasting dataset.
rng4 = np.random.default_rng(42)
n = 400
t = np.arange(n)
series = (np.sin(t / 8.0) * 2.0 + 0.01 * t + rng4.normal(0, 0.25, n))

WINDOW = 20


def make_windows(series, window):
    X, y = [], []
    for i in range(window, len(series)):
        X.append(series[i - window : i])
        y.append(series[i])
    return np.array(X), np.array(y)


X_seq, y_seq = make_windows(series, WINDOW)
split = int(len(X_seq) * 0.8)
X_train, X_test = X_seq[:split], X_seq[split:]
y_train, y_test = y_seq[:split], y_seq[split:]

X_train_3d = X_train.reshape(-1, WINDOW, 1)
X_test_3d = X_test.reshape(-1, WINDOW, 1)
y_train_2d = y_train.reshape(-1, 1)

results = {}

for kind in [\"rnn\", \"gru\", \"lstm\"]:
    layer = {
        \"rnn\": keras.layers.SimpleRNN,
        \"gru\": keras.layers.GRU,
        \"lstm\": keras.layers.LSTM,
    }[kind]
    model = keras.Sequential([
        keras.layers.Input(shape=(WINDOW, 1)),
        layer(32),
        keras.layers.Dense(1),
    ])
    model.compile(optimizer=\"adam\", loss=\"mse\")
    model.fit(X_train_3d, y_train_2d, epochs=60, batch_size=32,
              validation_split=0.15, verbose=0)
    pred = model.predict(X_test_3d, verbose=0).flatten()
    results[kind] = np.mean((pred - y_test) ** 2)
    print(f\"{kind.upper():>5}  MSE: {results[kind]:.5f}   params: {model.count_params():,}\")

naive_mse = np.mean((X_test[:, -1] - y_test) ** 2)
print(f\"{'naive':>5}  MSE: {naive_mse:.5f}\")
"""
    ),
    md(
        """
## 10.8 The parameter count

Notice the parameter counts above. For a hidden size of `H`:

- **RNN**: `H*(input+1) + H*H + H`
- **GRU**: roughly **3×** the RNN
- **LSTM**: roughly **4×** the RNN

More parameters means more to learn, so gated networks need more data (or
more epochs) before they beat a plain RNN. That's the trade-off.
"""
    ),
    code(
        """
def count_rnn_params(kind, input_size, hidden):
    '''Work out the parameter count by hand, to check the numbers above.'''
    # Wh: (units, hidden)   Wx: (units, input)   b: (units,)
    if kind == \"rnn\":
        units = hidden
    elif kind == \"gru\":
        units = 3 * hidden
    elif kind == \"lstm\":
        units = 4 * hidden
    return units * hidden + units * input_size + units


print(\"Parameter counts for hidden size 32, 1 input feature:\")
for kind in [\"rnn\", \"gru\", \"lstm\"]:
    print(f\"  {kind.upper():>5}: {count_rnn_params(kind, 1, 32):,}\")
print()
print(\"The gated versions really do carry more weights.\")
"""
    ),
    md(
        """
## 10.9 Stacked RNNs

One more trick: you can put an RNN **on top of** another RNN. The lower layer
learns simple patterns, the upper layer learns patterns *of* patterns.

In Keras: just add two RNN layers, with `return_sequences=True` on the first
one so the second gets a sequence to read.
"""
    ),
    code(
        """
stacked = keras.Sequential([
    keras.layers.Input(shape=(WINDOW, 1)),
    keras.layers.SimpleRNN(32, return_sequences=True),   # keep every step
    keras.layers.SimpleRNN(16),                            # now read that as a sequence
    keras.layers.Dense(1),
])
stacked.compile(optimizer=\"adam\", loss=\"mse\")
stacked.summary()
"""
    ),
    md(
        """
## 10.10 Summary

- **GRU** and **LSTM** add **gates** — learned valves that control what to
  forget, what to store, and what to output.
- The **forget gate** is the key idea: it lets the network throw away stale
  information, which is exactly what a plain RNN cannot do.
- LSTM has three gates (forget, input, output); GRU has two (update, reset).
- Gated networks solve the **vanishing gradient / long-distance problem**:
  on the "remember the first value" task they stay accurate where a plain
  RNN degrades.
- The cost: gated networks have **3–4× more parameters**, so they need more
  data or more epochs.
- In Keras they are drop-in: `keras.layers.GRU(...)` and
  `keras.layers.LSTM(...)` take the same arguments as `SimpleRNN`.

**Next up (Notebook 11):** loss functions — how we score the network.
"""
    ),
    code(SETUP),]

# ==========================================================================
# 11 — Loss functions
# ==========================================================================

NB11 = [
    code(SETUP),
    md(
        """
# 11. Loss Functions

A loss function is the score card for the network. It answers one question:

> **"How wrong is the network right now?"**

The number it returns is the **loss**. Lower is better. The optimiser then
uses that number to adjust the weights.

There are three loss functions you need to know:

| Loss | Use it for | Output activation |
|---|---|---|
| **Mean Squared Error** (MSE) | regression (numbers) | none (linear) |
| **Binary Cross Entropy** (BCE) | one-vs-all, yes/no | sigmoid |
| **Categorical Cross Entropy** (CCE) | one-of-many classes | softmax |

The choice of loss always goes hand in hand with the choice of output
activation. Getting the pair wrong makes the task **impossible**, not just
harder.
"""
    ),
    md(
        """
## 11.1 Mean Squared Error

MSE is the "distance from the truth" loss:

```
MSE = mean( (prediction - truth)^2 )
```

Two details that matter a lot:

1. **The square.** Squaring makes big mistakes *much* bigger than small
   mistakes. An error of 10 counts 100× more than an error of 1.
2. **The mean.** We average over all examples so the loss doesn't grow with
   the size of the dataset.

MSE is also what gives us a handy bonus: because we square the error, the
**derivative of MSE is just `2 * error`**. That's why gradient descent with
MSE is so clean.
"""
    ),
    code(
        """
def mse(y_true, y_pred):
    '''Mean Squared Error.'''
    return np.mean((np.asarray(y_true) - np.asarray(y_pred)) ** 2)


def mae(y_true, y_pred):
    '''Mean Absolute Error -- the no-square version.'''
    return np.mean(np.abs(np.asarray(y_true) - np.asarray(y_pred)))


print(\"How the loss changes with the size of the mistake:\")
print(f\"{'error':>8} {'MSE':>10} {'MAE':>10}\")
for err in [0.5, 1, 2, 5, 10]:
    print(f\"{err:>8} {mse([0], [err]):>10.2f} {mae([0], [err]):>10.2f}\")
print()
print(\"MSE punishes big errors far more harshly than MAE.\")
"""
    ),
    md(
        """
### MSE vs MAE: the outlier problem

Because MSE squares the error, a single wild value can dominate the whole
loss. Let's see this in action with a dataset that has one bad row.
"""
    ),
    code(
        """
rng = np.random.default_rng(0)

# 100 normal examples, all with a small error...
y_clean = rng.normal(10, 1, 100)
pred_clean = y_clean + rng.normal(0, 0.2, 100)

# ...and one example that is completely wrong.
y_out = np.append(y_clean, 50.0)
pred_out = np.append(pred_clean, 0.0)

print(f\"{'metric':>8} {'without the outlier':>22} {'with the outlier':>20}\")
print(f\"{'MSE':>8} {mse(y_clean, pred_clean):>22.4f} {mse(y_out, pred_out):>20.4f}\")
print(f\"{'MAE':>8} {mae(y_clean, pred_clean):>22.4f} {mae(y_out, pred_out):>20.4f}\")
print()
print(\"MSE exploded. One bad row dominated the whole score.\")
print(\"MAE barely moved, because it only counts HOW FAR off we were.\")
"""
    ),
    md(
        """
## 11.2 Binary Cross Entropy

BCE is for **yes/no** questions. The network has one output, squashed
between 0 and 1 by a sigmoid, and that output is the probability of "yes".

The formula looks scary but has a lovely intuition. For each example:

```
if truth is 1:  loss = -log(prediction)
if truth is 0:  loss = -log(1 - prediction)
```

In plain words:

- If the truth is **1** and you said **0.9**, the loss is tiny.
- If the truth is **1** and you said **0.01**, the loss is **huge** (≈ 4.6).
- If the truth is **0** and you said **0.99**, the loss is huge too.

BCE measures **surprise**. Being wrong with confidence is the worst
possible outcome, and BCE punishes it hardest.
"""
    ),
    code(
        """
def bce(y_true, y_pred):
    '''Binary cross entropy, computed the safe way.

    We clip the probabilities away from 0 and 1 so log() never sees
    exactly 0 or exactly 1 (which would give infinity).
    '''
    y_true = np.asarray(y_true, dtype=\"float64\")
    y_pred = np.clip(np.asarray(y_pred, dtype=\"float64\"), 1e-15, 1 - 1e-15)
    return -np.mean(y_true * np.log(y_pred) + (1 - y_true) * np.log(1 - y_pred))


print(\"Truth = 1 (it IS a cat):\")
print(f\"{'said':>8} {'loss':>12}\")
for p in [0.99, 0.9, 0.5, 0.1, 0.01]:
    print(f\"{p:>8} {bce([1], [p]):>12.4f}\")
print()
print(\"Truth = 0 (it is NOT a cat):\")
print(f\"{'said':>8} {'loss':>12}\")
for p in [0.01, 0.1, 0.5, 0.9, 0.99]:
    print(f\"{p:>8} {bce([0], [p]):>12.4f}\")
print()
print(\"Confidently wrong = huge loss. Uncertain = small loss.\")
"""
    ),
    code(
        """
# Plot the two BCE curves.
p = np.linspace(0.001, 0.999, 500)

fig, ax = plt.subplots(figsize=(7.5, 4))
ax.plot(p, [bce([1], [v]) for v in p], color=\"#2f6fb2\", linewidth=2.6,
        label=\"truth is 1\")
ax.plot(p, [bce([0], [v]) for v in p], color=\"#e08b2f\", linewidth=2.6,
        label=\"truth is 0\")
ax.axvline(0.5, color=\"#8a97a6\", linestyle=\"--\", linewidth=1.4)
ax.set_xlabel(\"predicted probability\")
ax.set_ylabel(\"loss\")
ax.set_title(\"Binary cross entropy: the cost of being wrong\")
ax.legend()
for s in (\"top\", \"right\"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 11.3 Categorical Cross Entropy

CCE is for **one-of-many** classes. The network has one output per class
(softmax probabilities that sum to 1), and the truth is a single class.

```
CCE = -sum( truth * log(prediction) )
```

Since the truth is one-hot (all zeros except a 1 at the right class), this
collapses to:

```
CCE = -log(probability the model gave to the correct class)
```

So CCE is the same idea as BCE, applied to the right class only.

**Two flavours in Keras:**

- `categorical_crossentropy` — the labels are **one-hot** rows
  (`[0, 0, 1, 0, ...]`).
- `sparse_categorical_crossentropy` — the labels are **integers** (`3`).
  Keras converts them for you. This is the one to use for Fashion-MNIST.
"""
    ),
    code(
        """
def categorical_crossentropy(y_true_onehot, y_pred):
    '''Categorical cross entropy against one-hot labels.'''
    y_true_onehot = np.asarray(y_true_onehot, dtype=\"float64\")
    y_pred = np.clip(np.asarray(y_pred, dtype=\"float64\"), 1e-15, 1.0)
    return -np.mean(np.sum(y_true_onehot * np.log(y_pred), axis=-1))


# The model is 60% sure it is a cat (index 0), and the truth IS a cat.
good = np.array([[0.6, 0.2, 0.1, 0.1]])
truth_cat = np.array([[1, 0, 0, 0]])

# Same prediction, but the truth is a dog (index 1).
truth_dog = np.array([[0, 1, 0, 0]])

print(\"Model says: 60% cat, 20% dog, 10% each of the others\")
print()
print(\"  truth is a cat -> loss\", round(float(categorical_crossentropy(truth_cat, good)), 4))
print(\"  truth is a dog -> loss\", round(float(categorical_crossentropy(truth_dog, good)), 4))
print()
print(\"The SAME prediction, scored against two different truths.\")
print(\"That gap is exactly the signal the network learns from.\")
"""
    ),
    md(
        """
## 11.4 The probability of the right class

Let's make this concrete: for each possible prediction, how much does it cost
if the truth is class 0?

This is the number the network actually minimises.
"""
    ),
    code(
        """
fig, ax = plt.subplots(figsize=(7.5, 4))
probs = np.linspace(0.001, 1.0, 500)
losses = [-np.log(v) for v in probs]
ax.plot(probs, losses, color=\"#2f6fb2\", linewidth=2.8)
ax.set_xlabel(\"probability given to the CORRECT class\")
ax.set_ylabel(\"categorical cross entropy\")
ax.set_title(\"How much it costs to be unsure\")
ax.axvline(1.0, color=\"#8a97a6\", linestyle=\"--\", linewidth=1.4)
ax.text(0.72, 3.0, \"nearly certain\\n-> almost no loss\", fontsize=10, color=\"#8a97a6")
ax.text(0.30, 1.9, \"not sure\\n-> big loss\", fontsize=10, color=\"#8a97a6")
for s in (\"top\", \"right\"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 11.5 Putting it all together

Now let's build the **same tiny network** three times, once per loss, and see
what each one does.

The task: classify points into two groups using a single input.

- **BCE** + sigmoid: "is it group 1?"
- **CCE** + softmax: "which of 3 groups?"
- **MSE** + linear: "how far along the scale?"
"""
    ),
    code(
        """
# A simple 2-class dataset: two blobs.
rng = np.random.default_rng(7)

def two_blobs(n_per_class=500, gap=4.0, spread=1.0):
    a = rng.normal(-gap / 2, spread, n_per_class)
    b = rng.normal(+gap / 2, spread, n_per_class)
    X = np.concatenate([a, b])
    y = np.concatenate([np.zeros(n_per_class), np.ones(n_per_class)])
    return X, y


X, y = two_blobs()
X_train = X[:800].reshape(-1, 1)
y_train = y[:800]
X_test = X[800:].reshape(-1, 1)
y_test = y[800:]

print(\"Training examples:\", len(X_train))
print(\"Test examples:     \", len(X_test))
"""
    ),
    code(
        """
# Model 1: BCE with a sigmoid output.
bce_model = keras.Sequential([
    keras.layers.Input(shape=(1,)),
    keras.layers.Dense(8, activation=\"relu\"),
    keras.layers.Dense(1, activation=\"sigmoid\"),
])
bce_model.compile(optimizer=\"adam\", loss=\"binary_crossentropy\", metrics=[\"accuracy\"])
bce_model.fit(X_train, y_train, epochs=60, batch_size=32, verbose=0)

# Model 2: CCE with a softmax output over 2 classes.
cce_model = keras.Sequential([
    keras.layers.Input(shape=(1,)),
    keras.layers.Dense(8, activation=\"relu\"),
    keras.layers.Dense(2, activation=\"softmax\"),
])
cce_model.compile(optimizer=\"adam\", loss=\"sparse_categorical_crossentropy\", metrics=[\"accuracy\"])
cce_model.fit(X_train, y_train.astype(int), epochs=60, batch_size=32, verbose=0)

# Model 3: MSE with a linear output, predicting the raw 0/1 value.
mse_model = keras.Sequential([
    keras.layers.Input(shape=(1,)),
    keras.layers.Dense(8, activation=\"relu\"),
    keras.layers.Dense(1),
])
mse_model.compile(optimizer=\"adam\", loss=\"mse\", metrics=[\"mae\"])
mse_model.fit(X_train, y_train, epochs=60, batch_size=32, verbose=0)

print(f\"BCE + sigmoid:  test accuracy {bce_model.evaluate(X_test, y_test, verbose=0)[1]:.2%}\")
print(f\"CCE + softmax:  test accuracy {cce_model.evaluate(X_test, y_test.astype(int), verbose=0)[1]:.2%}\")
print(f\"MSE + linear:   test MAE      {mse_model.evaluate(X_test, y_test, verbose=0)[1]:.4f}\")
"""
    ),
    md(
        """
## 11.6 The wrong pairing fails

Now the important lesson: what happens if we pair the wrong loss with the
wrong output?

Let's try **MSE + softmax** for a classification task. With a softmax output,
every prediction is a probability between 0 and 1, and they sum to 1. If the
truth is a one-hot row of 0s and 1s, the network can never get close to
matching it.
"""
    ),
    code(
        """
# WRONG: softmax output with MSE loss.
wrong = keras.Sequential([
    keras.layers.Input(shape=(1,)),
    keras.layers.Dense(8, activation=\"relu\"),
    keras.layers.Dense(2, activation=\"softmax\"),
])
wrong.compile(optimizer=\"adam\", loss=\"mse\")
wrong.fit(X_train, y_train.astype(int), epochs=60, batch_size=32, verbose=0)

wrong_pred = wrong.predict(X_test, verbose=0)
wrong_acc = np.mean(wrong_pred.argmax(axis=1) == y_test.astype(int))

print(\"Softmax + MSE:\")
print(\"  test accuracy:\", f\"{wrong_acc:.2%}\")
print(\"  predictions on the first 4 test points:\")
print(np.round(wrong_pred[:4], 3))
print()
print(\"The probabilities are squashed near 0.5 and the accuracy is poor.\")
print(\"The loss and the output activation have to agree.\")
"""
    ),
    code(
        """
# And the reverse: sigmoid output with CCE over 2 classes.
# Also wrong -- softmax is what CCE expects for multi-class.
wrong2 = keras.Sequential([
    keras.layers.Input(shape=(1,)),
    keras.layers.Dense(8, activation=\"relu\"),
    keras.layers.Dense(2, activation=\"softmax\"),
])
wrong2.compile(optimizer=\"adam\", loss=\"categorical_crossentropy\")
# CCE needs one-hot labels -- build them.
y_onehot = keras.utils.to_categorical(y_train.astype(int), num_classes=2)
wrong2.fit(X_train, y_onehot, epochs=60, batch_size=32, verbose=0)

p2 = wrong2.predict(X_test, verbose=0)
acc2 = np.mean(p2.argmax(axis=1) == y_test.astype(int))
print(\"Softmax + one-hot CCE:\")
print(\"  test accuracy:\", f\"{acc2:.2%}\")
print()
print(\"This one works fine -- softmax with CCE is the correct pairing.\")
print(\"The lesson is not that CCE is bad, but that the PAIRING matters:\")
print()
print(\"  regression      -> linear output + MSE\")
print(\"  yes/no          -> sigmoid output + BCE\")
print(\"  one-of-many     -> softmax output + CCE\")
"""
    ),
    md(
        """
## 11.7 The cheat sheet

Let's end with a summary table you can screenshot.
"""
    ),
    code(
        """
rows = [
    (\"Regression\",        \"a number\",          \"none (linear)\", \"mse\",                       \"mae\"),
    (\"Binary / yes-no\",  \"a probability\",     \"sigmoid\",       \"binary_crossentropy\",         \"accuracy\"),
    (\"Multi-class\",      \"probabilities\",     \"softmax\",       \"categorical_crossentropy\",    \"accuracy\"),
]

print(f\"{'problem':<18}{'output':<18}{'activation':<18}{'loss':<32}{'metric'}\")
print(\"-\" * 100)
for r in rows:
    print(f\"{r[0]:<18}{r[1]:<18}{r[2]:<18}{r[3]:<32}{r[4]}\")
print()
print(\"For multi-class labels that are integers (not one-hot rows),\")
print(\"use 'sparse_categorical_crossentropy' instead.\")
"""
    ),
    md(
        """
## 11.8 Summary

- The loss function is the score card. The optimiser uses it to move the
  weights.
- **MSE** (regression) squares the error, so it punishes big mistakes
  disproportionately and is sensitive to outliers. **MAE** is the robust
  alternative.
- **Binary cross entropy** measures surprise. Being confidently wrong is the
  worst thing you can do, and BCE punishes it hardest.
- **Categorical cross entropy** is BCE applied to the one-hot label. Use
  `sparse_categorical_crossentropy` when your labels are integers.
- **The loss and the output activation must agree.** Mismatching them doesn't
  just make learning harder — it makes the task impossible.

**Next up (Notebook 12):** gradient descent and the optimisers that make it
work — SGD, momentum, adaptive learning rates, and Adam.
"""
    ),
    code(SETUP),]


# ==========================================================================
# 12 — Gradient descent and Adam
# ==========================================================================

NB12 = [
    code(SETUP),
    md(
        """
# 12. Gradient Descent, SGD, Momentum and Adam

This is the notebook about **how the network actually learns**. Everything so
far built a model; this one makes it get better.

The whole idea fits in one picture: a ball rolling downhill.
"""
    ),
    diagram("draw_gradient_descent_ball"),
    md(
        """
## 12.1 The rule

**Gradient descent** says:

> Look at which way the loss goes down. Take a small step that way. Repeat.

Formally, for each weight `w`:

```
w_new = w - learning_rate * d(loss)/dw
```

The **gradient** `d(loss)/dw` tells you the slope of the loss at that point.
- If the gradient is positive, the loss rises as `w` grows -> shrink `w`.
- If the gradient is negative, the loss falls as `w` grows -> grow `w`.

The **learning rate** is the size of the step. Too small and you crawl. Too
big and you overshoot, bounce around, or diverge entirely.
"""
    ),
    md(
        """
## 12.2 Let's watch it happen

We'll use a one-dimensional loss curve so we can *see* the ball rolling. This
is `loss = (w - 3)^2`, whose minimum is at `w = 3`.
"""
    ),
    code(
        """
def loss_1d(w):
    return (w - 3.0) ** 2


# Plain gradient descent.
w = -6.0
path = [w]
for step in range(40):
    g = 2 * (w - 3.0)                # the gradient
    w = w - 0.1 * g                  # learning rate 0.1
    path.append(w)

print("Weight after each step (start at -6, optimum is 3):")
for i in range(0, len(path), 5):
    print(f"  step {i:2d}: w = {path[i]:8.4f}   loss = {loss_1d(path[i]):8.4f}")
print(f"  step {len(path)-1:2d}: w = {path[-1]:8.4f}   loss = {loss_1d(path[-1]):8.4f}")
"""
    ),
    code(
        """
fig, ax = plt.subplots(figsize=(7.5, 4))
w_line = np.linspace(-7, 7, 300)
ax.plot(w_line, loss_1d(w_line), color="#e8eef5", linewidth=5, solid_capstyle="round")
ax.plot(path, [loss_1d(v) for v in path], color="#2f6fb2", linewidth=2.6, marker="o",
        markersize=4, label="gradient descent")
ax.set_xlabel("weight")
ax.set_ylabel("loss")
ax.set_title("Gradient descent rolling downhill")
ax.legend(fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 12.3 The learning rate is everything

Let's try several learning rates on the same problem.

- **Too small** (0.001): it takes forever.
- **Just right** (0.1): smooth and quick.
- **Too big** (0.6): overshoots and oscillates.
- **Way too big** (1.5): it diverges -- the loss *grows* and the weights blow up.
"""
    ),
    code(
        """
def run_gd(lr, steps=40, start=-6.0, target=3.0):
    w = start
    path = [w]
    for _ in range(steps):
        g = 2 * (w - target)
        w = w - lr * g
        path.append(w)
    return path


print(f"{'learning rate':>16} {'final w':>12} {'final loss':>14} {'verdict'}")
print("-" * 62)
for lr in [0.001, 0.01, 0.1, 0.6, 1.0, 1.5]:
    path = run_gd(lr, steps=40)
    final_w = path[-1]
    final_loss = loss_1d(final_w)
    if not np.isfinite(final_loss):
        verdict = "DIVERGED"
    elif final_loss > 100:
        verdict = "oscillating / diverging"
    elif final_loss > 1:
        verdict = "too slow"
    else:
        verdict = "converged nicely"
    print(f"{lr:>16} {final_w:>12.4f} {final_loss:>14.4f} {verdict}")
"""
    ),
    code(
        """
fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
w_line = np.linspace(-7, 7, 300)

for ax, lr, title in [
    (axes[0], 0.01, "too small: lr = 0.01"),
    (axes[1], 0.1,  "just right: lr = 0.1"),
    (axes[2], 1.0,  "too big: lr = 1.0"),
]:
    path = run_gd(lr, steps=40)
    ax.plot(w_line, loss_1d(w_line), color="#e8eef5", linewidth=5, solid_capstyle="round")
    ax.plot(path, [loss_1d(v) for v in path], color="#2f6fb2", linewidth=2.4,
            marker="o", markersize=3)
    ax.set_title(title, fontsize=11)
    ax.set_ylim(-2, 60)
    ax.set_xlabel("weight")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
fig.suptitle("The learning rate decides everything", fontsize=13, fontweight="bold")
fig.tight_layout()
show(fig)
"""
    ),
    md(
        """
## 12.4 Batch gradient descent vs stochastic gradient descent

The gradient of the full loss is the average of the gradients of every
example. So there are two ways to compute it:

- **Batch gradient descent** -- use ALL the examples, then take one step.
  Accurate, but slow, and one bad example affects every step.
- **Stochastic gradient descent (SGD)** -- use ONE example, then take a step.
  Noisy, but very fast, and escapes bad spots.

In practice we use **mini-batches** (32 or 64 examples at a time), which
gives us most of the speed of SGD with less noise.

Keras calls this `batch_size`.
"""
    ),
    code(
        """
# A tiny dataset so the difference is quick to see.
rng = np.random.default_rng(0)
N = 2000
X = rng.normal(0, 1, N)
true_w = 3.0
y = true_w * X + rng.normal(0, 0.5, N)


def run_optimizer(optimizer, epochs=30):
    '''Train the same one-parameter model with the given Keras optimiser.'''
    model = keras.Sequential([
        keras.layers.Input(shape=(1,)),
        keras.layers.Dense(1),
    ])
    model.compile(optimizer=optimizer, loss="mse")
    model.fit(X.reshape(-1, 1), y, epochs=epochs, batch_size=1, verbose=0)
    return float(model.get_weights()[-1].flatten()[0])


print("Training the same 1-parameter model with different optimisers:")
print()
for name, opt in [
    ("SGD", keras.optimizers.SGD(learning_rate=0.01)),
    ("SGD + momentum", keras.optimizers.SGD(learning_rate=0.01, momentum=0.9)),
    ("RMSprop", keras.optimizers.RMSprop(learning_rate=0.01)),
    ("Adam", keras.optimizers.Adam(learning_rate=0.01)),
]:
    w = run_optimizer(opt, epochs=30)
    print(f"  {name:<16} learned w = {w:8.4f}   (true value: {true_w})")
print()
print("All of them find the right answer -- the difference is HOW FAST")
print("and HOW SMOOTHLY they get there.")
"""
    ),
    md(
        """
## 12.5 Momentum

**Plain SGD** is like a marble on a bumpy floor: it bounces around, gaining
and losing speed.

**Momentum** adds inertia. The update keeps a running average of the
previous steps:

```
velocity = momentum * velocity + gradient
w = w - learning_rate * velocity
```

The running average smooths out the bouncing. The ball picks up speed going
downhill and coasts through the noisy patches.

Think of it as a shopping trolley: a trolley rolling toward the edge keeps
going, while a marble dropped on the same slope stops at the first bump.
"""
    ),
    code(
        """
def run_sgd_momentum(lr, momentum, steps=60, start=-6.0, target=3.0):
    w = start
    v = 0.0
    path = [w]
    for _ in range(steps):
        g = 2 * (w - target)
        v = momentum * v + g
        w = w - lr * v
        path.append(w)
    return path


fig, ax = plt.subplots(figsize=(7.5, 4))
w_line = np.linspace(-7, 7, 300)
ax.plot(w_line, loss_1d(w_line), color="#e8eef5", linewidth=5, solid_capstyle="round")

p_plain = run_sgd_momentum(0.05, 0.0)
p_mom = run_sgd_momentum(0.05, 0.9)
ax.plot(p_plain, [loss_1d(v) for v in p_plain], color="#8a97a6", linewidth=2.2,
        marker="o", markersize=3, label="plain SGD")
ax.plot(p_mom, [loss_1d(v) for v in p_mom], color="#2f6fb2", linewidth=2.6,
        marker="o", markersize=3, label="SGD + momentum 0.9")
ax.set_xlabel("weight")
ax.set_ylabel("loss")
ax.set_title("Momentum smooths the path")
ax.legend(fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)

print("After 60 steps:")
print(f"  plain SGD:    w = {p_plain[-1]:8.4f}  loss = {loss_1d(p_plain[-1]):8.4f}")
print(f"  with momentum: w = {p_mom[-1]:8.4f}  loss = {loss_1d(p_mom[-1]):8.4f}")
"""
    ),
    md(
        """
## 12.6 Adaptive learning rates

Now for the cleverest part. So far, **every** weight uses the same learning
rate. But different weights want different step sizes:

- A weight whose gradient is large and consistent can take big steps.
- A weight whose gradient is small or noisy needs small steps.
- A weight in a region with a steep slope needs small steps; a flat region
  needs big ones.

**Adaptive** optimisers give each weight its own learning rate, updated
during training.

### RMSprop

RMSprop keeps a running average of the **squared** gradients:

```
s = decay * s + (1 - decay) * gradient^2
w = w - learning_rate * gradient / (sqrt(s) + epsilon)
```

Dividing by the square root of the average squared gradient **normalises**
each weight's step. Weights that consistently have big gradients get smaller
steps; noisy weights get bigger ones.

### Adam

**Adam** = momentum + RMSprop, with a little extra. It keeps:

- `m` -- a running average of the gradients (like momentum)
- `v` -- a running average of the squared gradients (like RMSprop)

and uses both:

```
m = beta1 * m + (1 - beta1) * gradient
v = beta2 * v + (1 - beta2) * gradient^2
m_hat = m / (1 - beta1^t)      # bias correction
v_hat = v / (1 - beta2^t)
w = w - learning_rate * m_hat / (sqrt(v_hat) + epsilon)
```

The **bias correction** matters: `m` and `v` start at zero, so in the first
few steps they'd be badly underestimated. Dividing by `1 - beta^t` fixes that
("adam" as in "adaptive moment estimation").
"""
    ),
    code(
        """
def run_rmsprop(lr, decay=0.9, eps=1e-8, steps=60, start=-6.0, target=3.0):
    w = start
    s = 0.0
    path = [w]
    for _ in range(steps):
        g = 2 * (w - target)
        s = decay * s + (1 - decay) * g ** 2
        w = w - lr * g / (np.sqrt(s) + eps)
        path.append(w)
    return path


def run_adam(lr, b1=0.9, b2=0.999, eps=1e-8, steps=60, start=-6.0, target=3.0):
    w = start
    m = 0.0
    v = 0.0
    path = [w]
    for t in range(1, steps + 1):
        g = 2 * (w - target)
        m = b1 * m + (1 - b1) * g
        v = b2 * v + (1 - b2) * g ** 2
        m_hat = m / (1 - b1 ** t)
        v_hat = v / (1 - b2 ** t)
        w = w - lr * m_hat / (np.sqrt(v_hat) + eps)
        path.append(w)
    return path


p_sgd = run_sgd_momentum(0.05, 0.0)
p_mom = run_sgd_momentum(0.05, 0.9)
p_rms = run_rmsprop(0.1)
p_adam = run_adam(0.1)

fig, ax = plt.subplots(figsize=(8, 4.2))
w_line = np.linspace(-7, 7, 300)
ax.plot(w_line, loss_1d(w_line), color="#e8eef5", linewidth=5, solid_capstyle="round")
for path, color, label in [
    (p_sgd,  "#8a97a6", "SGD"),
    (p_mom,  "#6b8f3f", "SGD + momentum"),
    (p_rms,  "#e08b2f", "RMSprop"),
    (p_adam, "#2f6fb2", "Adam"),
]:
    ax.plot(path, [loss_1d(v) for v in path], color=color, linewidth=2.4,
            marker="o", markersize=3, label=label)
ax.set_xlabel("weight")
ax.set_ylabel("loss")
ax.set_title("Same problem, four optimisers")
ax.legend(fontsize=9.5)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)

print(f"{'optimiser':<20}{'final w':>12}{'final loss':>14}")
print("-" * 46)
for name, path in [("SGD", p_sgd), ("SGD + momentum", p_mom),
                   ("RMSprop", p_rms), ("Adam", p_adam)]:
    print(f"{name:<20}{path[-1]:>12.4f}{loss_1d(path[-1]):>14.4f}")
"""
    ),
    md(
        """
## 12.7 Adam in Keras

In practice you almost always just use Adam. It converges fast, is robust to
a badly-chosen learning rate, and works well with sparse gradients (which
embeddings and word models produce).
"""
    ),
    code(
        """
# A slightly harder problem: fit a curve, not a line.
rng = np.random.default_rng(4)
N = 1500
X = rng.uniform(-3, 3, N)
y_curve = np.sin(1.4 * X) + 0.3 * X ** 2
y = y_curve + rng.normal(0, 0.08, N)

X_tr = X[:1200].reshape(-1, 1)
y_tr = y[:1200]
X_te = X[1200:].reshape(-1, 1)
y_te = y[1200:]


def make_model():
    return keras.Sequential([
        keras.layers.Input(shape=(1,)),
        keras.layers.Dense(32, activation="relu"),
        keras.layers.Dense(32, activation="relu"),
        keras.layers.Dense(1),
    ])


print(f"{'optimiser':<22}{'test MSE':>12}{'epochs to converge':>22}")
print("-" * 66)

for name, opt in [
    ("SGD", keras.optimizers.SGD(learning_rate=0.05)),
    ("SGD + momentum", keras.optimizers.SGD(learning_rate=0.01, momentum=0.9)),
    ("RMSprop", keras.optimizers.RMSprop(learning_rate=0.01)),
    ("Adam", keras.optimizers.Adam(learning_rate=0.01)),
]:
    model = make_model()
    model.compile(optimizer=opt, loss="mse")
    hist = model.fit(X_tr, y_tr, epochs=300, batch_size=64,
                     validation_split=0.15, verbose=0)

    # The first epoch where validation loss stops improving for 10 epochs.
    vl = hist.history["val_loss"]
    converged = len(vl)
    for i in range(len(vl) - 10):
        if min(vl[i : i + 10]) >= vl[i] and i > 10:
            converged = i
            break
    mse = float(model.evaluate(X_te, y_te, verbose=0))
    print(f"{name:<22}{mse:>12.5f}{converged:>22}")
"""
    ),
    code(
        """
# Show what each optimiser's loss curve looks like on the same problem.
fig, ax = plt.subplots(figsize=(8, 4.2))
colors = {"SGD": "#8a97a6", "SGD + momentum": "#6b8f3f",
          "RMSprop": "#e08b2f", "Adam": "#2f6fb2"}

for name, opt in [
    ("SGD", keras.optimizers.SGD(learning_rate=0.05)),
    ("SGD + momentum", keras.optimizers.SGD(learning_rate=0.01, momentum=0.9)),
    ("RMSprop", keras.optimizers.RMSprop(learning_rate=0.01)),
    ("Adam", keras.optimizers.Adam(learning_rate=0.01)),
]:
    model = make_model()
    model.compile(optimizer=opt, loss="mse")
    hist = model.fit(X_tr, y_tr, epochs=200, batch_size=64, verbose=0)
    ax.plot(hist.history["loss"], color=colors[name], linewidth=2.2, label=name)

ax.set_xlabel("epoch")
ax.set_ylabel("training loss")
ax.set_title("How fast each optimiser converges")
ax.legend(fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 12.8 The full recipe

Let's put it together. Adam has a slightly different default learning rate
(0.001) from SGD (0.01), and that's usually right for each.
"""
    ),
    code(
        """
print("Recommended defaults in Keras:")
print()
print(f"{'optimiser':<22}{'default lr':>12}   when to use it")
print("-" * 82)
print(f"{'SGD':<22}{'0.01':>12}   you understand the problem, want full control")
print(f"{'SGD + momentum':<22}{'0.01':>12}   SGD but noisy; try momentum=0.9")
print(f"{'RMSprop':<22}{'0.001':>12}   RNNs and other recurrent nets")
print(f"{'Adam':<22}{'0.001':>12}   the default choice for almost everything")
print(f"{'AdamW':<22}{'0.001':>12}   Adam with decoupled weight decay (regularisation)")
print()
print("Tip: when a model won't train, try lr = 0.001 before anything else.")
print("And: if the loss becomes NaN, the learning rate is too high.")
"""
    ),
    md(
        """
## 12.9 Summary

- **Gradient descent** moves the weights against the gradient of the loss:
  `w -= lr * d(loss)/dw`.
- The **learning rate** is the step size, and it's the single most important
  hyperparameter. Too small = slow. Too big = oscillation or divergence.
- **SGD** uses one example per step (noisy but fast); **mini-batch** SGD
  (32-64 examples) is the practical compromise.
- **Momentum** smooths the path by averaging recent gradients, so the ball
  keeps rolling through noisy patches.
- **RMSprop** gives each weight its own learning rate by normalising by the
  running average of squared gradients.
- **Adam** = momentum + RMSprop + bias correction. It converges fast and is
  robust, which is why it's the default choice.
- When something goes wrong: lower the learning rate first, and check for
  `NaN` in the loss.

**That's the end of the course!** You've built the whole stack: the neuron,
forward propagation, activation functions, CNNs, RNNs, GRUs, LSTMs, loss
functions, and the optimisers that tie it all together.
"""
    ),
    code(SETUP),]


# ==========================================================================
# 13 — Bidirectional RNNs
# ==========================================================================

NB13 = [
    code(SETUP),
    md(
        """
# 13. Bidirectional RNNs

Everything up to now has been **unidirectional**: the network reads the
sequence from left to right, and by the time it produces an output at step
`t`, it has seen steps 1 to `t` and *nothing after*.

Sometimes that's exactly what you want. Sometimes it's a waste.

Let's find a case where it is.
"""
    ),
    md(
        """
## 13.1 Motivation: the missing half of the picture

Consider reading a sentence and filling in a blank:

> "The **dog** chased the ball into the **___**."

When you fill in the blank, you use information from **both sides**:

- "dog" (before the blank) tells you the answer is probably an animal.
- "the ball" (after the blank) tells you it's something the ball goes *into*.

A left-to-right RNN, when it reaches the blank, has only seen "The dog chased
the ball into the". It has **no idea** what comes after.

This is the core problem: **some tasks depend on the future**, and a
unidirectional model can't see it.

## 13.2 The idea

A **bidirectional RNN** runs **two** RNNs at the same time:

- The **forward** RNN reads left to right.
- The **backward** RNN reads right to left.

At each step, we combine what both RNNs know:

```
output_t = combine(forward_t, backward_t)
```

The forward RNN has seen everything *up to and including* step `t`. The
backward RNN has seen everything *from* step `t` *to the end*. Together they
cover the whole sequence.
"""
    ),
    code(
        """
# A tiny picture of what the two directions see.
import textwrap

forward_seen = "The dog chased the ball into the"
backward_seen = "the yard"

fig, ax = plt.subplots(figsize=(9, 3.2))
ax.set_axis_off()
ax.set_xlim(0, 10)
ax.set_ylim(-2.5, 2.5)

ax.add_patch(plt.Rectangle((0.4, 0.6), 6.2, 0.9, facecolor="#e8eef5",
                            edgecolor="#2f6fb2", linewidth=2))
ax.text(3.5, 1.05, forward_seen, ha="center", va="center", fontsize=11)
ax.text(3.5, 0.25, "forward RNN sees this (left to right)", ha="center",
        va="center", fontsize=9.5, color="#8a97a6")

ax.add_patch(plt.Rectangle((6.8, 0.6), 2.8, 0.9, facecolor="#fdf0dd",
                            edgecolor="#e08b2f", linewidth=2))
ax.text(8.2, 1.05, backward_seen, ha="center", va="center", fontsize=11)
ax.text(8.2, 0.25, "backward RNN", ha="center", va="center", fontsize=9.5,
        color="#8a97a6")

ax.text(5.0, 2.05, "Bidirectional = look at both sides", ha="center",
        va="center", fontsize=13, fontweight="bold")
show(fig)
"""
    ),
    md(
        """
## 13.3 The experiment: can the network fill in the blank?

Let's build a task where the answer genuinely needs the future.

**The task:** given a sequence of numbers with one value **masked out** (set to
zero), predict the missing value.

- If the missing value is at the **end**, a left-to-right RNN can do it — it
  has seen everything.
- If the missing value is in the **middle**, a left-to-right RNN is stuck.
  When it reaches the gap, the future hasn't happened yet.

A bidirectional RNN handles both, because at the gap it can look ahead.

Let's prove this with data.
"""
    ),
    code(
        """
rng = np.random.default_rng(0)

# A smooth series, so the missing value is genuinely predictable.
N = 3000
t = np.arange(N)
base = np.sin(t / 12.0) * 2.0 + 0.005 * t

SEQ_LEN = 40


def make_gap_dataset(series, seq_len, gap_positions, gap_value=0.0):
    '''Build (X, y) where X has a masked value and y is the true value.'''
    Xs, ys = [], []
    for i in range(len(series) - seq_len):
        window = series[i : i + seq_len].copy()
        truth = window.copy()
        # Mask every gap position (leave the last position unmasked).
        mask_idx = [g for g in gap_positions if g < seq_len - 1]
        for g in mask_idx:
            window[g] = gap_value
        Xs.append(window)
        ys.append(truth[mask_idx])
    return np.array(Xs), np.array(ys)


# Two versions of the same task: gap in the MIDDLE vs gap at the END.
MIDDLE_GAP = [SEQ_LEN // 2]
END_GAP = [SEQ_LEN - 1]   # masked by construction too, we handle below

X_mid, y_mid = make_gap_dataset(base, SEQ_LEN, MIDDLE_GAP)
# For the END gap, the model predicts the final value (unmasked input).
def make_end_dataset(series, seq_len):
    Xs, ys = [], []
    for i in range(len(series) - seq_len):
        Xs.append(series[i : i + seq_len - 1])
        ys.append(series[i + seq_len - 1])
    return np.array(Xs), np.array(ys)

X_end, y_end = make_end_dataset(base, SEQ_LEN)

print("Middle-gap data:", X_mid.shape, "-> predict", y_mid.shape)
print("End-gap data:   ", X_end.shape, "-> predict", y_end.shape)
print()
print("Both tasks are the SAME amount of information for a unidirectional RNN")
print("in the middle case -- except the unidirectional one can't see ahead.")
"""
    ),
    code(
        """
def build_rnn(kind, seq_len, output_dim, bidirectional=False):
    layer = {"rnn": keras.layers.SimpleRNN,
             "gru": keras.layers.GRU,
             "lstm": keras.layers.LSTM}[kind]
    # Keras 3 removed the `bidirectional=` argument from the RNN layers.
    # You wrap the layer in keras.layers.Bidirectional instead.
    if bidirectional:
        rnn = keras.layers.Bidirectional(layer(output_dim))
    else:
        rnn = layer(output_dim)
    return keras.Sequential([
        keras.layers.Input(shape=(seq_len, 1)),
        rnn,
        keras.layers.Dense(1),
    ])


def train_and_eval(kind, X, y, bidirectional, epochs=15):
    split = int(len(X) * 0.8)
    X_tr, X_te = X[:split], X[split:]
    y_tr, y_te = y[:split], y[split:]

    model = build_rnn(kind, X.shape[1], 32, bidirectional)
    model.compile(optimizer="adam", loss="mse")
    model.fit(X_tr.reshape(-1, X.shape[1], 1), y_tr, epochs=epochs,
              batch_size=64, verbose=0)
    pred = model.predict(X_te.reshape(-1, X.shape[1], 1), verbose=0).flatten()
    return float(np.mean((pred - y_te) ** 2))


print("Test MSE (lower is better):")
print()
print(f"{'model':<28}{'gap in the MIDDLE':>20}{'gap at the END':>18}")
print("-" * 66)

for kind in ["rnn", "lstm"]:
    uni_mid = train_and_eval(kind, X_mid, y_mid, False)
    uni_end = train_and_eval(kind, X_end, y_end, False)
    bi_mid = train_and_eval(kind, X_mid, y_mid, True)
    bi_end = train_and_eval(kind, X_end, y_end, True)
    print(f"{kind.upper() + ' (one-way)':<28}{uni_mid:>20.5f}{uni_end:>18.5f}")
    print(f"{kind.upper() + ' (bidirectional)':<28}{bi_mid:>20.5f}{bi_end:>18.5f}")
    print()
"""
    ),
    md(
        """
## 13.4 Reading the results

Look at the **one-way** rows:

- **Gap at the end**: the model does well. It has seen the whole past.
- **Gap in the middle**: the model does much worse. When the RNN reaches the
  gap, the value *after* it hasn't happened yet in its forward pass.

Now look at the **bidirectional** rows: the middle-gap error drops
dramatically. The backward RNN fills in the missing context.

The end-gap task gets slightly *worse* with a bidirectional model, and that's
expected: the extra parameters cost something, and for that particular task
the future doesn't help.
"""
    ),
    code(
        """
# Make the point visually: show a one-way vs bidirectional prediction
# on the middle-gap task.

def plot_gap_predictions(X, y, kind="lstm"):
    split = int(len(X) * 0.8)
    X_tr, X_te = X[:split], X[split:]
    y_tr, y_te = y[:split], y[split:]

    models = {}
    for bidir in [False, True]:
        m = build_rnn(kind, X.shape[1], 32, bidir)
        m.compile(optimizer="adam", loss="mse")
        m.fit(X_tr.reshape(-1, X.shape[1], 1), y_tr, epochs=15,
              batch_size=64, verbose=0)
        models[bidir] = m

    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
    for ax, bidir, title in [
        (axes[0], False, "one-way RNN"),
        (axes[1], True, "bidirectional RNN"),
    ]:
        pred = models[bidir].predict(X_te[:8].reshape(-1, X.shape[1], 1),
                                     verbose=0).flatten()
        ax.scatter(range(8), y_te[:8], color="#2f6fb2", s=70, label="true value",
                   zorder=3)
        ax.scatter(range(8), pred, color="#e08b2f", s=70, marker="x",
                   label="prediction", zorder=3)
        ax.set_title(title, fontsize=12)
        ax.set_xlabel("test example")
        ax.legend(fontsize=9.5)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("value at the gap")
    fig.suptitle("Filling in a gap in the middle of the series",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    show(fig)


plot_gap_predictions(X_mid, y_mid)
"""
    ),
    md(
        """
## 13.5 The shape of a bidirectional layer

In Keras you wrap the RNN layer in `keras.layers.Bidirectional`. Internally
Keras runs two copies of the layer and concatenates their outputs.

The important shape rule:

- **Unidirectional** RNN with `units` hidden: output shape `(batch, units)`.
- **Bidirectional** RNN with `units` hidden: output shape `(batch, 2*units)` —
  because it concatenates the forward and backward passes.

So a bidirectional layer has **twice** the parameters of a one-way layer with
the same `units`.
"""
    ),
    code(
        """
uni = keras.Sequential([
    keras.layers.Input(shape=(20, 1)),
    keras.layers.SimpleRNN(16),
])
bi = keras.Sequential([
    keras.layers.Input(shape=(20, 1)),
    keras.layers.Bidirectional(keras.layers.SimpleRNN(16)),
])

print("Unidirectional SimpleRNN(16):")
uni.summary()
print()
print("Bidirectional SimpleRNN(16):")
bi.summary()
print()
print("The bidirectional layer has 2x the weights -- two passes, two sets of")
print("weights, and twice as many output numbers.")
"""
    ),
    md(
        """
## 13.6 Image classification with a bidirectional RNN

Now the fun part. Can a bidirectional RNN classify **images**?

Here's the trick: an image isn't a sequence in time, but it IS a sequence of
**rows**. Read the image from top to bottom, one row at a time:

```
row 0:  █ █ ▒ ▒ ░ ░
row 1:  █ ▒ ▒ ░ ░ ░
row 2:  ▒ ▒ ░ ░ ░ ░
...
```

Each row is a "time step" and each pixel is a "feature". So an image of
`28x28` becomes a sequence of **28 steps**, each with **28 features**.

Now the bidirectional idea pays off in a very natural way:

- A **one-way** RNN reads rows top to bottom. Its output at row 14 knows
  about rows 0-14 but nothing about rows 15-27.
- A **bidirectional** RNN reads top-to-bottom AND bottom-to-top. Its output
  in the middle knows about **both halves**.

For an object in the bottom half of the picture, the one-way RNN has to
carry that information all the way up. The bidirectional one just reads
upward and gets there directly.
"""
    ),
    code(
        """
# Load Fashion-MNIST again.
from tensorflow.keras.datasets import fashion_mnist

(x_train, y_train), (x_test, y_test) = fashion_mnist.load_data()
x_train = x_train.astype("float32") / 255.0
x_test = x_test.astype("float32") / 255.0

# Reshape (N, 28, 28) -> (N, 28 timesteps, 28 features).
# Each row of the image is one time step.
X_train_rows = x_train.reshape(-1, 28, 28)
X_test_rows = x_test.reshape(-1, 28, 28)

print("Image shape:      ", x_train.shape)
print("As a sequence:    ", X_train_rows.shape, "  -> (batch, 28 rows, 28 pixels per row)")
print()
print("So we treat each ROW as a time step. The RNN reads the image")
print("one row at a time, like reading lines of text.")
"""
    ),
    md(
        """
Let's build both models and compare them on the same data.
"""
    ),
    code(
        """
def build_row_rnn(bidirectional):
    if bidirectional:
        rnn = keras.layers.Bidirectional(keras.layers.SimpleRNN(32))
    else:
        rnn = keras.layers.SimpleRNN(32)
    return keras.Sequential([
        keras.layers.Input(shape=(28, 28)),
        rnn,
        keras.layers.Dense(64, activation="relu"),
        keras.layers.Dense(10, activation="softmax"),
    ])


results = {}

for bidir in [False, True]:
    label = "bidirectional" if bidir else "one-way"
    model = build_row_rnn(bidir)
    model.compile(optimizer="adam",
                  loss="sparse_categorical_crossentropy",
                  metrics=["accuracy"])
    hist = model.fit(X_train_rows, y_train, epochs=8, batch_size=64,
                     validation_split=0.15, verbose=0)
    acc = model.evaluate(X_test_rows, y_test, verbose=0)[1]
    results[label] = (model, hist, acc)
    print(f"{label:<16} test accuracy: {acc:.2%}   params: {model.count_params():,}")
"""
    ),
    code(
        """
# Plot the learning curves of both.
fig, ax = plt.subplots(figsize=(8, 4.2))
for label, color in [("one-way", "#8a97a6"), ("bidirectional", "#2f6fb2")]:
    _, hist, _ = results[label]
    ax.plot(hist.history["val_accuracy"], color=color, linewidth=2.4, label=label)

ax.set_xlabel("epoch")
ax.set_ylabel("validation accuracy")
ax.set_title("RNN vs bidirectional RNN on Fashion-MNIST")
ax.legend(fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
show(fig)
"""
    ),
    md(
        """
## 13.7 Comparing against a CNN

For context: a CNN is still the right tool for images. But it's interesting
to see how close a bidirectional RNN gets.

Let's also compare with a plain ANN that flattens the image (which throws
away the row structure entirely).
"""
    ),
    code(
        """
ann = keras.Sequential([
    keras.layers.Input(shape=(28, 28)),
    keras.layers.Flatten(),
    keras.layers.Dense(128, activation="relu"),
    keras.layers.Dense(64, activation="relu"),
    keras.layers.Dense(10, activation="softmax"),
])
ann.compile(optimizer="adam", loss="sparse_categorical_crossentropy",
            metrics=["accuracy"])
ann.fit(x_train, y_train, epochs=8, batch_size=64, validation_split=0.15, verbose=0)
ann_acc = ann.evaluate(x_test, y_test, verbose=0)[1]

print("Test accuracy on Fashion-MNIST:")
print(f"  plain ANN (flattens):              {ann_acc:.2%}")
for label, (_, _, acc) in results.items():
    print(f"  {label + ' RNN':<34} {acc:.2%}")
"""
    ),
    md(
        """
## 13.8 When should you use a bidirectional RNN?

Bidirectional models are **powerful but not free**. Here's the decision guide:

**Use a bidirectional RNN when:**
- The **whole input is available** before you predict (text classification,
  image classification, speech recognition, document tagging).
- The answer for position `t` depends on context on **both sides**.
- You want the best accuracy and can afford more compute.

**Do NOT use a bidirectional RNN when:**
- You're **predicting the future** (forecasting, next-token generation,
  autocomplete). Using the future would be cheating -- you'd be training on
  information that isn't available at prediction time. **This is the big one.**
- The data arrives **in real time** (live speech, streaming video).
- You care about **speed** -- you're running two RNNs instead of one.

This is a really important distinction. Forecasting (Notebook 8) is
inherently **causal**: at time `t` you only know the past. Classification
(a whole image, a whole document) is **non-causal**: you have everything
before you start.
"""
    ),
    code(
        """
# Demonstrate WHY we can't use a bidirectional model for forecasting.
# Peeking at the future would be cheating -- and the model would "learn"
# something that cannot work at prediction time.

# A tiny illustration: predict the next value.
rng = np.random.default_rng(0)
N = 500
t = np.arange(N)
series = np.sin(t / 6.0) * 2 + 0.01 * t + rng.normal(0, 0.2, N)

WINDOW = 15
X, y = [], []
for i in range(WINDOW, N - 1):
    X.append(series[i - WINDOW : i])
    y.append(series[i])
X = np.array(X)
y = np.array(y)

split = int(len(X) * 0.8)
X_tr, X_te = X[:split], X[split:]
y_tr, y_te = y[:split], y[split:]

# Honest model: only sees the past.
honest = keras.Sequential([
    keras.layers.Input(shape=(WINDOW, 1)),
    keras.layers.SimpleRNN(32),
    keras.layers.Dense(1),
])
honest.compile(optimizer="adam", loss="mse")
honest.fit(X_tr.reshape(-1, WINDOW, 1), y_tr, epochs=40, batch_size=32, verbose=0)
honest_mse = float(np.mean((honest.predict(X_te.reshape(-1, WINDOW, 1), verbose=0).flatten() - y_te) ** 2))

# Cheating model: a bidirectional RNN on the window PLUS the answer.
# It sees the future at every training step.
X_cheat = np.concatenate([X, y.reshape(-1, 1)], axis=1)
split_c = int(len(X_cheat) * 0.8)
cheat = keras.Sequential([
    keras.layers.Input(shape=(WINDOW + 1, 1)),
    keras.layers.Bidirectional(keras.layers.SimpleRNN(32)),
    keras.layers.Dense(1),
])
cheat.compile(optimizer="adam", loss="mse")
cheat.fit(X_cheat[:split_c].reshape(-1, WINDOW + 1, 1), y[:split_c],
          epochs=40, batch_size=32, verbose=0)
cheat_pred = cheat.predict(X_cheat[split_c:].reshape(-1, WINDOW + 1, 1), verbose=0).flatten()
cheat_mse = float(np.mean((cheat_pred - y[split_c:]) ** 2))

print("Forecasting the next value:")
print(f"  honest (one-way RNN, past only):     MSE {honest_mse:.5f}")
print(f"  cheating (bidirectional, sees the answer): MSE {cheat_mse:.5f}")
print()
print("The cheating model looks better -- and it is USELESS.")
print("At prediction time you don't have the answer yet, so the backward")
print("pass has nothing to read. It only worked because we leaked the")
print("future into the training data.")
"""
    ),
    md(
        """
## 13.9 Section summary

- A **unidirectional** RNN reads left to right. Its output at step `t` knows
  about the past but not the future.
- Some tasks genuinely need the future: filling in a gap in the middle of a
  sequence, classifying a whole image or document.
- A **bidirectional** RNN runs a forward pass and a backward pass and
  concatenates them, so each position sees context on **both sides**.
- In Keras it is one flag: `keras.layers.Bidirectional(layer)`. The output
  has **twice** as many numbers (`2 * units`), and the layer has twice the
  parameters.
- On the middle-gap experiment, the bidirectional model cut the error
  dramatically compared to the one-way model.
- For **image classification**, treat each image row as a time step. The
  bidirectional model reads top-to-bottom and bottom-to-top.
- **The crucial caveat:** bidirectional models are only valid when the whole
  input is available at prediction time. For **forecasting** or any
  **generative** task they would be cheating -- the backward pass would be
  reading the answer.

**Next up:** you've reached the end of the course. Put the pieces together
in a project of your own!
"""
    ),
    code(SETUP),]

if __name__ == "__main__":
    written = []
    for fname, cells in [
        ("01_ml_basics.ipynb", NB01),
        ("02_the_neuron.ipynb", NB02),
        ("03_ann_forward_propagation.ipynb", NB03),
        ("04_activation_functions.ipynb", NB04),
        ("05_images_and_colour.ipynb", NB05),
        ("06_ann_image_classification.ipynb", NB06),
        ("07_ann_regression.ipynb", NB07),
        ("08_sequence_data_and_forecasting.ipynb", NB08),
        ("09_recurrent_neural_networks.ipynb", NB09),
        ("10_gru_and_lstm.ipynb", NB10),
        ("11_loss_functions.ipynb", NB11),
        ("12_gradient_descent_and_adam.ipynb", NB12),
        ("13_bidirectional_rnns.ipynb", NB13),
    ]:
        p = build(fname, cells)
        written.append(p.name)
        print(f"wrote {p.name}")
    print()
    print(f"{len(written)} notebooks written")
