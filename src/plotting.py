# Decisions made:
    # Every chart in the notebook and slides uses this styling, so they all match.
    # Blue is the main series, orange the comparison series and gray is for context.
    # Blue and orange were checked for color-blind separation. Orange is below 3:1 contrast on white,
    # so bars always carry visible value labels.
    # Chart titles state the takeaway. Subtitles say what is plotted.

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

from src import config

# Colors ------------------------------------------------------------------------------

BLUE = "#257de0"
ORANGE = "#f47230"
GRAY = "#c2c2c2"
INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"

FIGURE_DIR = config.FIGURE_DIR


# Styling -----------------------------------------------------------------------------

def apply_style() -> None:
    # Set the shared look for every chart: light grid, no top or right border, left-aligned titles.
    plt.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
        "font.family": ["Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": INK_SECONDARY,
        "axes.edgecolor": GRAY,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": INK_SECONDARY,
        "ytick.color": INK_SECONDARY,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "legend.frameon": False,
    })


def add_title(ax, title: str, subtitle: str | None = None) -> None:
    # Add a bold title with the takeaway, and an optional gray subtitle saying what is plotted.
    ax.set_title(title, pad=24 if subtitle else 10)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, color=INK_SECONDARY, fontsize=10)


def label_bars(ax, bars, fmt: str = "{:.0%}", tops=None, offset: float = 0.015) -> None:
    # Write each bar's value above it.
    # Pass tops (such as the upper confidence limits) to place labels above error bars instead.
    tops = [bar.get_height() for bar in bars] if tops is None else list(tops)
    for bar, top in zip(bars, tops):
        ax.text(bar.get_x() + bar.get_width() / 2, top + offset, fmt.format(bar.get_height()),
                ha="center", va="bottom", fontsize=10, color=INK)


def percent_axis(ax, axis: str = "y") -> None:
    # Show an axis as percentages. Values are expected as rates between 0 and 1.
    from matplotlib.ticker import PercentFormatter
    getattr(ax, f"{axis}axis").set_major_formatter(PercentFormatter(1.0, decimals=0))


# Saving ------------------------------------------------------------------------------

def save(fig, name: str) -> Path:
    # Save a chart to figures/<name>.png for the slides.
    FIGURE_DIR.mkdir(exist_ok=True)
    path = FIGURE_DIR / f"{name}.png"
    fig.savefig(path)
    return path
