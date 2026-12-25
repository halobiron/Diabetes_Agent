"""Chart style shared by the training notebooks: the model in use is purple, the others grey."""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MaxNLocator

CHOSEN, OTHER = "#6a4ce2", "#8b8b93"
SECOND, THIRD = "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update(
    {
        "figure.dpi": 130,
        "figure.facecolor": "white",
        "font.size": 9,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.edgecolor": GRID,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "legend.frameon": False,
    }
)


def vn(value, digits=3):
    return f"{value:.{digits}f}".replace(".", ",")


def comma_axis(axis, digits):
    axis.set_major_locator(MaxNLocator(4))
    axis.set_major_formatter(FuncFormatter(lambda value, _: vn(value, digits)))


def dot_panels(names, chosen, panels, caption, columns=None):
    """One row per model and one panel per metric, each with its own scale.

    A panel is (title, values, error, digits); error is None, one half-width per model, or
    the lower and upper half-widths.
    """
    columns = columns or len(panels)
    rows = -(-len(panels) // columns)
    fig, axes = plt.subplots(
        rows,
        columns,
        figsize=(1.6 + 2.6 * columns, rows * (0.8 + 0.36 * len(names))),
        sharey=True,
        squeeze=False,
        layout="constrained",
    )
    for ax, (title, values, error, digits) in zip(axes.flat, panels):
        spread = (
            np.zeros((2, len(names))) if error is None else np.broadcast_to(error, (2, len(names)))
        )
        for row, (name, value) in enumerate(zip(names, values)):
            color = CHOSEN if name == chosen else OTHER
            ax.errorbar(value, row, xerr=spread[:, [row]], fmt="o", ms=6, lw=1.6, color=color)
            ax.annotate(
                vn(value, digits),
                (value, row),
                xytext=(0, 6),
                textcoords="offset points",
                ha="center",
                fontsize=8,
                fontweight="bold" if name == chosen else "normal",
            )
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
        ax.spines["left"].set_visible(False)
        ax.margins(x=0.18)
        ax.set_ylim(len(names) - 0.6, -0.7)
        comma_axis(ax.xaxis, digits)
    for ax in axes[:, 0]:
        ax.set_yticks(range(len(names)), names)
        for label, name in zip(ax.get_yticklabels(), names):
            label.set_fontweight("bold" if name == chosen else "normal")
    fig.supxlabel(caption, fontsize=8, color=MUTED)
    plt.show()
