"""Shared helpers for the notebooks.

Every notebook in this course starts with the same four lines: make
`supplier_ai` importable, silence the noise, import the plotting
libraries, and define `show`.

Having that in one place means a reader of any single notebook sees
only what that notebook is about, and a change to the plotting style
lands in every notebook at once.

The plotting style is deliberately plain. The charts here are doing a
job — showing that a model's probabilities line up with reality, that
a drift check fires when it should — and a chart that is trying to be
beautiful is a chart that is harder to read.
"""

from __future__ import annotations

import os
import sys
import warnings

warnings.filterwarnings("ignore")

HERE = os.path.abspath(".")
SRC = os.path.join(HERE, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

#: A palette that survives being printed in greyscale.
PALETTE = [
    "#2E5E8C",  # deep blue
    "#C75B39",  # burnt orange
    "#4C8C5A",  # muted green
    "#8B5E9E",  # plum
    "#B08A2E",  # ochre
    "#5B6B7A",  # slate
]

#: The risk bands, in the order they get worse.
BAND_COLOURS = {
    "Healthy": "#4C8C5A",
    "Elevated": "#B08A2E",
    "Critical": "#C75B39",
}


def show(fig, width: int = 88):
    """Display a figure and close it.

    Without the close, a long notebook accumulates hundreds of open
    figures and the memory goes up until the kernel is killed.
    """
    fig.set_size_inches(width / 10, 5.2)
    display(fig)
    plt.close(fig)


def style_axis(ax, title: str = "", xlabel: str = "", ylabel: str = "") -> None:
    """The house style for an axis: no top or right spine, soft grid."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#B8B8B8")
    ax.spines["bottom"].set_color("#B8B8B8")
    ax.grid(True, axis="y", color="#E6E6E6", linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, loc="left", fontsize=13, fontweight="bold", pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=10, color="#555555")
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=10, color="#555555")
    ax.tick_params(colors="#555555", labelsize=9)


def bar_labels(ax, bars, fmt: str = "{:.0f}", padding: int = 3):
    """Write the value above each bar."""
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            fmt.format(height),
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, padding),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8,
            color="#555555",
        )


def money(value: float) -> str:
    """Format a number as money, compactly."""
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.1f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.0f}k"
    return f"${value:,.0f}"


def band_colour(band: str) -> str:
    """The colour for a risk band name."""
    return BAND_COLOURS.get(band, PALETTE[0])


def banner(title: str, subtitle: str = "") -> None:
    """Print a section banner in a notebook cell."""
    line = "=" * 78
    print(line)
    print(f"  {title}")
    if subtitle:
        print(f"  {subtitle}")
    print(line)


from IPython.display import display  # noqa: E402
