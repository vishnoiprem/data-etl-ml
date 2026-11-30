"""
course_tools.py — shared helpers for the Deep Learning course notebooks.

Every notebook in this course uses these helpers to draw the same style of
diagram. Keeping the drawing code in one place means the pictures look like
they came from one book.

The helpers all return a matplotlib Figure, which the notebooks display with
a single extra line:

    from IPython.display import display
    display(draw_neuron())

We use matplotlib rather than drawing images by hand because a diagram that
is generated from the same numbers as the code can never drift out of sync
with the explanation.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # non-interactive backend; notebooks still show the figure
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

# A calm, high-contrast palette. Colours are chosen to stay distinguishable
# on both light and dark notebook themes, and to pass common colour-blind
# checks (blue / orange / grey rather than red / green).
INK = "#1f2933"
ACCENT = "#2f6fb2"
ACCENT_2 = "#e08b2f"
MUTED = "#8a97a6"
LIGHT = "#e8eef5"
PAPER = "#ffffff"

plt.rcParams.update(
    {
        "figure.dpi": 110,
        "savefig.dpi": 110,
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "figure.facecolor": PAPER,
        "axes.facecolor": PAPER,
        "legend.frameon": False,
    }
)


def _clean(ax):
    """Strip chartjunk so the drawing carries the meaning."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(False)
    return ax


def _blank(figsize=(9, 4)):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_axis_off()
    # Fix the axes limits immediately. Without this, matplotlib picks limits
    # from the drawn artists AND the text extents, which can stretch a
    # hand-laid diagram into a very wide strip. All the hand-drawn helpers
    # below work in a 0-10 by -2.5..2.5 space.
    ax.set_xlim(0, 10)
    ax.set_ylim(-2.5, 2.5)
    return fig, ax


def _label(ax, x, y, text, **kw):
    kw.setdefault("ha", "center")
    kw.setdefault("va", "center")
    kw.setdefault("fontsize", 11)
    kw.setdefault("color", INK)
    ax.text(x, y, text, **kw)


def _circle(ax, x, y, r=0.5, fc=LIGHT, ec=ACCENT, lw=2, z=3):
    c = plt.Circle((x, y), r, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=z)
    ax.add_patch(c)
    return c


def _arrow(ax, p1, p2, color=INK, lw=2, style="-|>", rad=0.0, z=2, ls="-"):
    a = FancyArrowPatch(
        p1,
        p2,
        arrowstyle=style,
        mutation_scale=16,
        linewidth=lw,
        color=color,
        connectionstyle=f"arc3,rad={rad}",
        zorder=z,
        linestyle=ls,
    )
    ax.add_patch(a)
    return a


def _box(ax, x, y, w, h, text, fc=LIGHT, ec=ACCENT, tc=INK, fs=11, lw=2, z=1):
    p = FancyBboxPatch(
        (x - w / 2, y - h / 2),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=z,
    )
    ax.add_patch(p)
    _label(ax, x, y, text, fontsize=fs, color=tc, zorder=z + 1)
    return p


def draw_neuron(figsize=(9, 4.6)):
    """A single neuron: inputs, weights, sum, activation, output."""
    fig, ax = _blank(figsize)
    # Three input circles stacked vertically on the left.
    inputs = [("x₁ = 3", 1.2), ("x₂ = 2", 0.0), ("x₃ = 1", -1.2)]
    weights = ["0.5", "0.8", "−0.2"]
    for (lab, y), w in zip(inputs, weights):
        _circle(ax, 1.1, y, r=0.40, fc=PAPER, ec=MUTED, lw=1.8)
        _label(ax, 1.1, y, lab, fontsize=10)
        # Arrow from each input into the summing circle.
        _arrow(ax, (1.55, y), (3.45, 0), color=MUTED, lw=1.8, style="->", rad=0.12)
        _label(ax, 2.45, y * 0.55 + 0.16, f"×{w}", fontsize=10.5, color=ACCENT_2)

    _circle(ax, 4.0, 0, r=0.60, fc=LIGHT, ec=ACCENT, lw=2.6)
    _label(ax, 4.0, 0, "Σ", fontsize=22, color=ACCENT)

    _arrow(ax, (4.65, 0), (5.6, 0), color=INK, lw=2)
    _label(ax, 5.1, 0.34, "z", fontsize=13, color=ACCENT_2)

    _box(ax, 6.6, 0, 1.7, 1.0, "activation\n(sigmoid)", fc=PAPER, ec=ACCENT, fs=10)
    _arrow(ax, (7.5, 0), (8.5, 0), color=INK, lw=2)
    _label(ax, 9.2, 0, "output\n0.94", fontsize=11)

    _label(ax, 5.0, 2.05, "One neuron: multiply, add, activate", fontsize=13)
    _label(
        ax,
        5.0,
        -1.85,
        "z = (3×0.5) + (2×0.8) + (1×−0.2) = 2.7   →   sigmoid(2.7) ≈ 0.94",
        fontsize=10,
        color=MUTED,
    )
    return fig


def draw_network(layers=None, figsize=(9, 4.5), title="A tiny neural network"):
    """Draw a feed-forward network.

    layers: list of lists, each inner list is the labels for that layer.
    Example: [[3, 4, 2], [4, 3], [1]] -> 3 inputs, 4 hidden, 3 hidden, 1 output.
    """
    fig, ax = _blank(figsize)
    # A network diagram needs more vertical room than the default.
    ylim = 3.1
    ax.set_ylim(-ylim, ylim)
    if layers is None:
        layers = [3, 4, 2, 1]  # 3 inputs, 4 hidden, 2 hidden, 1 output
    # Each layer may be given as a count (int) or as a list of labels.
    # Normalise to a list of labels either way. Labels are made unique so a
    # reader can tell one neuron from another in the picture.
    norm = []
    for li, layer in enumerate(layers):
        if isinstance(layer, (int, np.integer)):
            items = [str(i + 1) for i in range(int(layer))]
        else:
            items = [str(v) for v in layer]
        # Prefix with the layer number unless the caller already gave
        # distinctive names.
        norm.append([f"{li}.{t}" for t in items])
    layers = norm
    n = len(layers)
    # Leave room at both ends so the first and last circles are not clipped.
    xs = np.linspace(1.6, 8.4, n)
    ys = []
    # Equal aspect so circles stay round. Without this, matplotlib stretches
    # them into ellipses and the layout math above is meaningless.
    ax.set_aspect("equal", adjustable="datalim")

    # Work out a vertical spread that fits the tallest layer inside the
    # available height. Circles have radius 0.42, so adjacent centres need
    # at least ~1.05 between them. With k nodes the outermost centres sit
    # at +/- spread, and the gap between neighbours is 2*spread/(k-1), so
    # the minimum spread that avoids overlap is (k-1)*1.05/2.
    max_k = max(len(l) for l in layers)
    budget = ylim - 0.75          # leave room for the circle radius
    min_spread = (max_k - 1) * 1.05 / 2 if max_k > 1 else 0.0
    spread = min(budget, max(min_spread, 0.0))

    for li, layer in enumerate(layers):
        k = len(layer)
        if k == 1:
            offset = np.zeros(1)
        else:
            offset = np.linspace(-spread, spread, k)
        # Every node in this layer shares the layer's x position.
        ys.append([(xs[li], off) for off in offset])

    # edges: every neuron in layer i connects to every neuron in layer i+1
    for i in range(n - 1):
        for (x1, y1) in ys[i]:
            for (x2, y2) in ys[i + 1]:
                ax.plot(
                    [x1, x2], [y1, y2], color=LIGHT, linewidth=1.4, zorder=1, solid_capstyle="round"
                )

    for i, layer in enumerate(layers):
        for j, (x, y) in enumerate(ys[i]):
            is_out = i == n - 1
            fc = "#fdf0dd" if is_out else LIGHT
            ec = ACCENT_2 if is_out else ACCENT
            _circle(ax, x, y, r=0.42, fc=fc, ec=ec, lw=2.2)
            _label(ax, x, y, str(layer[j]), fontsize=11)

    names = ["inputs"] + [f"hidden {i}" for i in range(1, n - 1)] + ["output"]
    for x, nm in zip(xs, names):
        _label(ax, x, -2.45, nm, fontsize=11, color=MUTED)
    _label(ax, 5, 2.75, title, fontsize=13)
    return fig


def draw_activation_curves():
    """The four activation functions side by side."""
    fig, axes = plt.subplots(2, 2, figsize=(9, 6.2))
    x = np.linspace(-6, 6, 400)
    sig = 1 / (1 + np.exp(-x))
    tanh = np.tanh(x)
    relu = np.maximum(0, x)
    leaky = np.where(x > 0, x, 0.01 * x)

    for ax, y, name, color, note in [
        (axes[0][0], sig, "Sigmoid", ACCENT, "squashes to 0–1"),
        (axes[0][1], tanh, "Tanh", ACCENT, "squashes to −1–1"),
        (axes[1][0], relu, "ReLU", ACCENT_2, "0 for negatives"),
        (axes[1][1], leaky, "Leaky ReLU", ACCENT_2, "tiny slope for negatives"),
    ]:
        ax.plot(x, y, color=color, linewidth=2.6)
        ax.axhline(0, color=MUTED, linewidth=0.9)
        ax.axvline(0, color=MUTED, linewidth=0.9)
        ax.set_title(name)
        ax.set_xlabel("input")
        ax.set_ylabel("output")
        ax.text(
            0.02,
            0.06,
            note,
            transform=ax.transAxes,
            fontsize=9.5,
            color=MUTED,
        )
        _clean(ax)
    fig.suptitle(
        "Activation functions: one shape, four rules",
        fontsize=13,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout()
    return fig


def draw_gradient_descent_ball():
    """A ball rolling down a hill — the classic picture of gradient descent."""
    fig, ax = _blank((8, 4.6))
    x = np.linspace(-3.2, 3.2, 300)
    y = 0.6 * x**2 + 0.4 * x - 1.2
    ax.plot(x, y, color=LIGHT, linewidth=4, solid_capstyle="round", zorder=1)
    ax.fill_between(x, y, -4, color="#f4f8fc", zorder=0)

    points = [-2.8, -1.9, -1.1, -0.45, 0.0]
    for i, px in enumerate(points):
        py = 0.6 * px**2 + 0.4 * px - 1.2
        ax.scatter([px], [py], s=110, color=ACCENT if i < len(points) - 1 else ACCENT_2, zorder=5)
        if i < len(points) - 1:
            nx = points[i + 1]
            ny = 0.6 * nx**2 + 0.4 * nx - 1.2
            _arrow(ax, (px, py), (nx, ny), color=ACCENT, lw=2, rad=-0.25, z=4)
            # slope line
            slope = 1.2 * px + 0.4
            ax.plot([px - 0.5, px + 0.5], [py - 0.5 * slope, py + 0.5 * slope],
                    color=MUTED, linewidth=1.4, linestyle="--", zorder=3)

    _label(ax, 0.0, -0.55, "minimum", fontsize=11, color=ACCENT_2)
    _label(ax, -2.2, 2.35, "start", fontsize=10, color=MUTED)
    _label(ax, 4.2, 3.3, "Gradient descent:\ntake small steps downhill", fontsize=12)
    ax.set_xlim(-3.6, 6.2)
    ax.set_ylim(-2.6, 3.4)
    return fig


def draw_rnn_unrolled():
    """An RNN unrolled over time — the same cell reused at every step."""
    fig, ax = _blank((9.5, 3.8))
    steps = 4
    xs = np.linspace(2.1, 7.4, steps)
    for i, x in enumerate(xs):
        _box(ax, x, 0, 1.45, 1.05, "same cell\n(shared weights)", fc=LIGHT, ec=ACCENT, fs=9.5)
        _label(ax, x, -1.05, f"t = {i + 1}", fontsize=10, color=MUTED)
        if i < steps - 1:
            _arrow(ax, (x + 0.75, 0), (xs[i + 1] - 0.75, 0), color=ACCENT_2, lw=2.4)
            # Put the h label above the arrow, clear of the boxes.
            _label(ax, (x + xs[i + 1]) / 2, 0.78, "h", fontsize=12, color=ACCENT_2)
    # Input on the left, output on the right.
    _label(ax, 0.9, 0, "x₁", fontsize=12)
    _arrow(ax, (1.1, 0), (xs[0] - 0.75, 0), color=INK, lw=2)
    _label(ax, 8.5, 0, "y", fontsize=12)
    _arrow(ax, (xs[-1] + 0.75, 0), (8.3, 0), color=INK, lw=2)
    _label(ax, 5.0, 1.9, "The same cell is reused — that is what makes it 'recurrent'", fontsize=12)
    return fig


def draw_lstm_gates():
    """The three gates of an LSTM as simple boxes."""
    fig, ax = _blank((9, 3.6))
    gates = [
        (1.9, "forget gate", "what to throw away", ACCENT),
        (4.9, "input gate", "what to store", ACCENT_2),
        (7.9, "output gate", "what to show", "#6b8f3f"),
    ]
    for x, name, desc, color in gates:
        _box(ax, x, 0, 2.3, 1.05, name, fc=PAPER, ec=color, fs=11, lw=2.4)
        _label(ax, x, -1.0, desc, fontsize=10, color=MUTED)
    _label(ax, 4.9, 1.5, "LSTM = a cell with three decisions", fontsize=13)
    return fig


def draw_sequence_series():
    """A time series with a window sliding along it."""
    fig, ax = plt.subplots(figsize=(9, 3.6))
    t = np.arange(60)
    y = np.sin(t / 4.0) * 2 + 0.02 * t + np.random.RandomState(0).normal(0, 0.25, 60)
    ax.plot(t, y, color=MUTED, linewidth=1.8, label="the series")
    win = 10
    ax.axvspan(t[20], t[20 + win], color=LIGHT, alpha=0.95, zorder=0)
    ax.axvspan(t[21], t[21 + win], color="#fdf0dd", alpha=0.95, zorder=0)
    ax.plot(t[20 : 21 + win], y[20 : 21 + win], color=ACCENT, linewidth=3.2, marker="o",
            markersize=3.5, label="window of past values")
    ax.plot([t[21 + win]], [y[21 + win]], marker="*", markersize=16, color=ACCENT_2,
            linestyle="none", label="what we predict next")
    ax.set_xlabel("time")
    ax.set_ylabel("value")
    ax.set_title("Forecasting: look at the past window, guess the next value")
    ax.legend(loc="upper left", fontsize=9.5)
    _clean(ax)
    return fig


def draw_embedding_space():
    """Words as points in space, with 'king' near 'queen'."""
    fig, ax = _blank((8.6, 5.4))
    ax.set_ylim(-2.6, 2.6)
    # Words sit inside the 0-10 x range so nothing is clipped.
    words = {
        "king": (2.6, 1.1, ACCENT),
        "queen": (3.9, 0.7, ACCENT),
        "man": (2.2, -0.3, ACCENT_2),
        "woman": (3.7, -0.7, ACCENT_2),
        "cat": (6.6, -1.3, MUTED),
        "dog": (7.6, -1.9, MUTED),
        "pizza": (8.7, -0.6, MUTED),
    }
    for w, (x, y, c) in words.items():
        ax.scatter([x], [y], s=1100, color=c, alpha=0.9, zorder=3)
        _label(ax, x, y, w, fontsize=9, color=PAPER, zorder=4)
    # Arrow from king to queen showing they are neighbours.
    _arrow(ax, (3.1, 1.05), (3.6, 0.8), color=INK, lw=1.8, style="->", rad=0.25)
    _label(ax, 6.6, 1.55, "similar words\nend up close together", fontsize=11)
    _label(ax, 5.0, 2.3, "Embeddings turn words into numbers", fontsize=13)
    return fig


def draw_loss_curves():
    """Training vs validation loss — the classic overfitting picture."""
    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    ep = np.arange(1, 31)
    train = 1.4 * np.exp(-0.16 * ep) + 0.06
    val = 1.4 * np.exp(-0.15 * ep) + 0.06 + 0.055 * np.maximum(0, ep - 12) ** 1.55
    ax.plot(ep, train, color=ACCENT, linewidth=2.6, label="training loss")
    ax.plot(ep, val, color=ACCENT_2, linewidth=2.6, label="validation loss")
    ax.axvline(12, color=MUTED, linewidth=1.4, linestyle="--")
    _label(ax, 12.6, 0.82, "overfitting starts", fontsize=10, color=MUTED)
    ax.set_xlabel("epoch")
    ax.set_ylabel("loss")
    ax.set_title("Training loss vs validation loss")
    ax.legend(fontsize=10)
    _clean(ax)
    return fig


def draw_pixel_grid():
    """A tiny 3x3 image as coloured squares — what a computer really sees."""
    fig, ax = _blank((5.2, 5.2))
    grid = [
        [(0.90, 0.20, 0.20), (0.20, 0.20, 0.20), (0.20, 0.20, 0.90)],
        [(0.20, 0.90, 0.20), (0.20, 0.20, 0.20), (0.90, 0.90, 0.20)],
        [(0.20, 0.20, 0.90), (0.90, 0.20, 0.20), (0.20, 0.20, 0.20)],
    ]
    for i in range(3):
        for j in range(3):
            ax.add_patch(
                plt.Rectangle((j, 2 - i), 1, 1, facecolor=grid[i][j], edgecolor=PAPER, linewidth=2)
            )
    ax.set_xlim(-0.3, 3.3)
    ax.set_ylim(-0.3, 3.3)
    _label(ax, 1.5, -0.75, "a picture is just a grid of numbers", fontsize=12)
    return fig


def draw_softmax():
    """Softmax turning scores into probabilities."""
    fig, ax = _blank((8.4, 3.8))
    scores = [2.0, 1.0, 0.5]
    names = ["cat", "dog", "bird"]
    exps = np.exp(np.array(scores) - max(scores))
    probs = exps / exps.sum()
    for i, (nm, s, p) in enumerate(zip(names, scores, probs)):
        y = 1.4 - i * 0.9
        _label(ax, -2.5, y, f"{nm}", fontsize=11)
        ax.plot([-1.6, 3.6], [y, y], color=LIGHT, linewidth=12, solid_capstyle="round", zorder=1)
        ax.plot([-1.6, -1.6 + 5.2 * p], [y, y], color=ACCENT, linewidth=12,
                solid_capstyle="round", zorder=2)
        _label(ax, -2.5, y - 0.3, f"score {s}", fontsize=9.5, color=MUTED)
        _label(ax, 4.1, y, f"{p:.1%}", fontsize=11, color=ACCENT)
    _label(ax, 1.0, 2.3, "Softmax: scores become probabilities that add up to 1", fontsize=12)
    return fig


def draw_optimizer_paths():
    """Different optimisers take different paths down the same hill."""
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    x = np.linspace(-3, 3, 300)
    y = 0.55 * x**2 + 0.3 * x - 1.1
    ax.plot(x, y, color=LIGHT, linewidth=4, solid_capstyle="round", zorder=1)

    paths = {
        "SGD": ([-2.9, -2.0, -1.1, -0.35], ACCENT, "-"),
        "Momentum": ([-2.9, -1.55, -0.6, -0.12], "#6b8f3f", "-"),
        "Adam": ([-2.9, -1.15, -0.32, -0.06], ACCENT_2, "-"),
    }
    for name, (xs, color, ls) in paths.items():
        ys = [0.55 * px**2 + 0.3 * px - 1.1 for px in xs]
        ax.plot(xs, ys, color=color, linewidth=2.6, marker="o", markersize=6,
                linestyle=ls, label=name, zorder=4)
    ax.legend(fontsize=10, loc="upper right")
    ax.set_title("Optimisers: same goal, different route")
    ax.set_xlabel("weight")
    ax.set_ylabel("loss")
    ax.set_ylim(-2.4, 1.2)
    _clean(ax)
    return fig


def draw_stock_price():
    """A share price over time with the daily return highlighted underneath."""
    rng = np.random.RandomState(7)
    n = 120
    steps = rng.normal(0.0004, 0.011, n)
    price = 100 * np.exp(np.cumsum(steps))
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(9, 5.2), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    ax1.plot(np.arange(n), price, color=ACCENT, linewidth=2.2)
    ax1.set_ylabel("price ($)")
    ax1.set_title("A share price, and the day-to-day change beneath it")
    _clean(ax1)
    returns = np.diff(price) / price[:-1]
    ax2.bar(np.arange(1, n), returns, color=ACCENT_2, width=0.7)
    ax2.axhline(0, color=MUTED, linewidth=1)
    ax2.set_xlabel("day")
    ax2.set_ylabel("return")
    ax2.set_title("return = (today - yesterday) / yesterday", fontsize=10, color=MUTED)
    _clean(ax2)
    fig.tight_layout()
    return fig


def draw_forecasting_methods():
    """Four ways to forecast, as four boxes with the question each one asks."""
    fig, ax = _blank((9.6, 4.4))
    methods = [
        (1.4, "Naive", '"what was the\nlast value?"', ACCENT),
        (3.8, "Moving\naverage", '"what was the\nrecent average?"', ACCENT_2),
        (6.2, "Exponential\nsmoothing", '"recent values,\nweighted more?"', "#6b8f3f"),
        (8.6, "ARIMA", '"what happened\nbefore, and\nhow far back?"', "#8a5ba6"),
    ]
    for x, name, question, color in methods:
        _box(ax, x, 0.45, 1.95, 1.0, name, fc=PAPER, ec=color, fs=11, lw=2.4)
        _label(ax, x, -0.55, question, fontsize=9.5, color=MUTED)
    _label(ax, 5.0, 1.85, "Four forecasts, four different assumptions", fontsize=13)
    _label(ax, 5.0, -1.75, "The simplest one that works is often the right one", fontsize=10.5,
           color=MUTED)
    return fig


def draw_one_hot_vs_embedding():
    """One-hot vectors compared with dense embedding vectors."""
    fig, ax = _blank((9.6, 4.6))
    # Left: one-hot.
    _label(ax, 2.4, 2.0, "One-hot", fontsize=12.5)
    words = ["cat", "dog", "car"]
    for i, w in enumerate(words):
        y = 1.0 - i * 0.75
        _label(ax, 0.45, y, w, fontsize=9.5, ha="right")
        for j in range(3):
            on = j == i
            ax.add_patch(
                plt.Rectangle(
                    (1.05 + j * 0.46, y - 0.16),
                    0.4,
                    0.32,
                    facecolor=ACCENT if on else LIGHT,
                    edgecolor=MUTED,
                    linewidth=1,
                )
            )
    _label(ax, 1.7, -1.35, "cat = [1,0,0]  dog = [0,1,0]", fontsize=9.5, color=MUTED)
    _label(ax, 2.4, -1.95, "every word is far from\nevery other word", fontsize=10,
           color=MUTED)

    # Right: embedding.
    _label(ax, 7.4, 2.0, "Embedding", fontsize=12.5)
    pts = {"cat": (6.4, 1.0), "dog": (7.4, 0.75), "car": (8.6, -0.2)}
    for w, (x, y) in pts.items():
        ax.scatter([x], [y], s=900, color=ACCENT, alpha=0.9, zorder=3)
        _label(ax, x, y, w, fontsize=9, color=PAPER, zorder=4)
    _arrow(ax, (6.6, 0.9), (7.2, 0.82), color=ACCENT_2, lw=1.8, style="->", rad=0.3)
    _label(ax, 8.9, 1.15, "cat and dog are close", fontsize=9.5, color=MUTED, ha="center")
    _label(ax, 7.4, -1.35, "cat = [0.8, 0.2, ...]", fontsize=9.5, color=MUTED)
    _label(ax, 7.4, -1.95, "similar words end up\nclose together", fontsize=10, color=MUTED)
    return fig


def draw_text_pipeline():
    """The steps that turn a raw sentence into numbers an LSTM can read."""
    fig, ax = _blank((9.8, 4.0))
    steps = [
        (1.1, "Raw text", '"the movie WAS\ngreat!!"', ACCENT),
        (3.1, "Clean it", "lowercase,\nstrip noise", ACCENT_2),
        (5.1, "Split", "the movie\nwas great", "#6b8f3f"),
        (7.1, "To numbers", "the=4 movie=17\nwas=22 great=31", "#8a5ba6"),
        (9.0, "Pad", "[0, 0, 4, 17,\n22, 31, 0]", "#c0562f"),
    ]
    for x, name, example, color in steps:
        _box(ax, x, 0.55, 1.65, 0.95, name, fc=PAPER, ec=color, fs=10.5, lw=2.3)
        _label(ax, x, -0.45, example, fontsize=8.5, color=MUTED)
        if x < 8.5:
            _arrow(ax, (x + 0.85, 0.55), (x + 1.0, 0.55), color=MUTED, lw=1.8)
    _label(ax, 5.0, 1.75, "Text preprocessing: sentence -> numbers", fontsize=13)
    return fig


def draw_text_classifier():
    """Embedding -> LSTM -> dense -> sentiment."""
    fig, ax = _blank((9.6, 4.2))
    _box(ax, 1.1, 0, 1.7, 1.0, "text\n(tokens)", fc=LIGHT, ec=ACCENT, fs=10.5)
    _box(ax, 3.2, 0, 1.7, 1.0, "embedding\nlayer", fc=PAPER, ec=ACCENT_2, fs=10.5)
    _box(ax, 5.4, 0, 1.7, 1.0, "LSTM", fc=PAPER, ec="#6b8f3f", fs=11)
    _box(ax, 7.5, 0, 1.7, 1.0, "dense\n(1 neuron)", fc=PAPER, ec="#8a5ba6", fs=10.5)
    _box(ax, 9.2, 0, 1.3, 1.0, "sigmoid\n0..1", fc=PAPER, ec="#c0562f", fs=10)
    _arrow(ax, (1.95, 0), (2.35, 0), color=INK, lw=2)
    _arrow(ax, (4.05, 0), (4.55, 0), color=INK, lw=2)
    _arrow(ax, (6.25, 0), (6.65, 0), color=INK, lw=2)
    _arrow(ax, (8.35, 0), (8.55, 0), color=INK, lw=2)
    _label(ax, 5.0, 1.6, "A text classifier reads the whole sentence", fontsize=13)
    _label(ax, 5.0, -1.5, "0.0 = negative    0.5 = unsure    1.0 = positive", fontsize=10.5,
           color=MUTED)
    return fig


__all__ = [
    "draw_neuron",
    "draw_network",
    "draw_activation_curves",
    "draw_gradient_descent_ball",
    "draw_rnn_unrolled",
    "draw_lstm_gates",
    "draw_sequence_series",
    "draw_embedding_space",
    "draw_loss_curves",
    "draw_pixel_grid",
    "draw_softmax",
    "draw_optimizer_paths",
    "draw_stock_price",
    "draw_forecasting_methods",
    "draw_one_hot_vs_embedding",
    "draw_text_pipeline",
    "draw_text_classifier",
]
