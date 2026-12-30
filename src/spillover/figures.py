"""The charts of the write-up. Each one answers a single question."""

from __future__ import annotations

import textwrap
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

INK, SOFT, GRID, PAPER = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"
TRUTH, SHARED, SPLIT, AMBER = "#6b6a65", "#cf3b3a", "#1f66bd", "#8a5a00"
NOTE, NOTE_EDGE, PENCIL = "#fff8e6", "#eadcb8", "#5f4a14"

STYLE: Any = {
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
    "savefig.facecolor": PAPER,
    "font.family": "sans-serif",
    "font.sans-serif": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 12,
    "axes.labelcolor": SOFT,
    "axes.edgecolor": GRID,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "text.color": INK,
    "xtick.color": SOFT,
    "ytick.color": SOFT,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
}


def label_line_ends(ax: Axes, labels: list[tuple[float, float, str, str]], gap: float) -> None:
    """Name each line at its right end and push labels apart until they no longer touch."""
    previous = float("-inf")
    for x, y, text, color in sorted(labels, key=lambda label: label[1]):
        previous = max(y, previous + gap)
        ax.text(x, previous, text, color=color, va="center", fontweight="bold")


def lift_by_day(results: Mapping[str, Any]) -> Figure:
    """Does the test still see the upgrade as the week goes on?"""
    daily = pd.DataFrame(results["by_day"])
    teams = pd.DataFrame(results["by_team_day"])
    fig, ax = plt.subplots(figsize=(8.4, 4.8), layout="constrained")
    series = [
        ("launch", TRUTH, "True effect of a full launch", (0, (5, 3))),
        ("split", SPLIT, "A/B test, separate notebooks", "-"),
        ("shared", SHARED, "A/B test, shared notebook", "-"),
    ]
    ends = []
    for name, color, label, dashes in series:
        if name == "shared":
            for _, team in teams.groupby("team"):
                ax.plot(team["day"], team[name], color=color, alpha=0.25, linewidth=1)
        ax.plot(daily["day"], daily[name], color=color, linewidth=3, linestyle=dashes, marker="o")
        ends.append((daily["day"].max() + 0.1, float(daily[name].iloc[-1]), label, color))
    low = min(0.0, float(teams["shared"].min()))
    high = float(max(teams["shared"].max(), daily[["launch", "split"]].to_numpy().max()))
    ax.set(
        xlim=(0.85, 5.95),
        ylim=(low - 5, high + 8),
        ylabel="Gain in accuracy from the upgrade (points)",
    )
    ax.set_xticks([1, 2, 3, 4], [f"Day {day}" for day in range(1, 5)])
    ax.grid(axis="x", visible=False)
    label_line_ends(ax, ends, gap=(high - low + 13) * 0.065)
    blind = int((teams[teams["day"] == 4]["shared"] <= 0).sum())
    if blind and results["study"] == 1:
        words = f"{blind} of {teams['team'].nunique()} teams show no effect"
        ax.text(3.0, 2, words, color=SHARED, va="bottom", fontsize=11)
    return fig


def notebook_fills(results: Mapping[str, Any]) -> Figure:
    """What did the agents without the directory know, and when?"""
    daily = pd.DataFrame(results["by_day"])
    old = pd.DataFrame(results["old_agents_on_hidden_routes"])
    shared = old[old["world"] == "ab_shared"]
    alone = old[old["world"] == "ab_split"]
    fig, ax = plt.subplots(figsize=(8.4, 4.8), layout="constrained")
    ax.bar(daily["day"], daily["given_away"] * 100, width=0.62, color="#f0dcb0", zorder=1)
    ax.plot(shared["day"], shared["correct"], color=SHARED, linewidth=3, marker="o", zorder=3)
    ax.plot(alone["day"], alone["correct"], color=SPLIT, linewidth=3, marker="o", zorder=3)
    ends = [
        (4.42, float(shared["correct"].iloc[-1]), "Control, shared notebook", SHARED),
        (4.42, float(alone["correct"].iloc[-1]), "Control, own notebook", SPLIT),
    ]
    label_line_ends(ax, ends, gap=7)
    ax.text(
        3.0,
        float(daily["given_away"].iloc[2]) * 100 - 7,
        "Written in\nthe shared\nnotebook",
        color=AMBER,
        ha="center",
        va="top",
        fontsize=10.5,
    )
    ax.set(xlim=(0.5, 6.2), ylim=(0, 106), ylabel="Share of the seven hidden routes (%)")
    ax.set_xticks([1, 2, 3, 4], [f"Day {day}" for day in range(1, 5)])
    ax.grid(axis="x", visible=False)
    return fig


def predicted_and_measured(results: Mapping[str, Any]) -> Figure:
    """Can we tell how wrong the test is from the notebook alone?"""
    table = pd.DataFrame(results["by_team_day"])
    fig, ax = plt.subplots(figsize=(6.4, 5.6), layout="constrained")
    span = [
        float(table[["predicted", "shared"]].to_numpy().min()) - 6,
        float(table[["predicted", "shared"]].to_numpy().max()) + 6,
    ]
    ax.plot(span, span, color=TRUTH, linewidth=1.5, linestyle=(0, (5, 3)), zorder=1)
    markers = dict(zip(sorted(table["model"].unique()), "osD^", strict=False))
    for model, rows in table.groupby("model"):
        ax.scatter(
            rows["predicted"],
            rows["shared"],
            s=60,
            marker=markers[model],
            color=SHARED if markers[model] == "o" else SPLIT,
            edgecolor=PAPER,
            label=model,
            zorder=2,
        )
    ax.set(
        xlim=span,
        ylim=span,
        xlabel="Lift predicted from the notebook (points)",
        ylabel="Lift the A/B test measured (points)",
    )
    ax.legend(frameon=False, loc="upper left")
    return fig


def notebook_page(results: Mapping[str, Any], team: int = 5) -> Figure:
    """How did the directory get into the notebook? The page itself, in the agents' words."""
    shifts = {
        (shift["day"], shift["arm"]): shift
        for shift in results["replay"]
        if shift["team"] == team and shift["world"] == "ab_shared"
    }
    # The request, the two lines that answered it, and the control agent's score each day.
    entries = [
        (1, "old", "Day 1, agent without the directory", [2]),
        (2, "new", "Day 2, agent with the directory", [1, 2]),
    ]
    fig, ax = plt.subplots(figsize=(8.4, 5.3))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set(xlim=(0, 100), ylim=(63, 0))
    ax.axis("off")
    ax.add_patch(
        FancyBboxPatch(
            (3, 3), 66, 57, boxstyle="round,pad=0,rounding_size=1", fc=NOTE, ec=NOTE_EDGE
        )
    )
    ax.plot([8, 8], [3, 60], color="#e9b8a8", linewidth=1)
    y = 8.0
    for day, arm, author, picked in entries:
        ax.text(
            11, y, author, color=SHARED if arm == "old" else SPLIT, fontsize=11, fontweight="bold"
        )
        y += 4.2
        notes = shifts.get((day, arm), {"notes": []})["notes"]
        for line in (notes[index] for index in picked if index < len(notes)):
            wrapped = textwrap.wrap(line, width=57)
            ax.text(
                11,
                y,
                "\n".join(wrapped).replace("$", r"\$"),
                va="top",
                family="serif",
                fontsize=12,
                linespacing=1.4,
                color=PENCIL,
            )
            y += 3.65 * len(wrapped) + 2.4
        y += 3.2
    ax.text(73, 8, "Agent without the directory", color=SHARED, fontsize=11, fontweight="bold")
    for day in range(1, 5):
        right = sum(message["right"] for message in shifts[day, "old"]["routed"])
        top = 4 + day * 11.5
        ax.text(73, top, f"{right}", fontsize=30, fontweight="bold", va="center")
        ax.text(79, top + 0.6, f"of 9 right on day {day}", color=SOFT, fontsize=11, va="center")
    return fig


CHARTS = {
    1: {
        "notebook_page": notebook_page,
        "lift_by_day": lift_by_day,
        "notebook_fills": notebook_fills,
        "predicted_and_measured": predicted_and_measured,
    },
    2: {"lift_by_day": lift_by_day},
}


def draw_all(results: Mapping[str, Any], folder: Path) -> list[Path]:
    """Draw every chart of one study as a PNG and return the paths."""
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    with mpl.rc_context(STYLE):
        for name, draw in CHARTS[results["study"]].items():
            fig = draw(results)
            path = folder / f"{name}.png"
            fig.savefig(path, dpi=200)
            plt.close(fig)
            paths.append(path)
    return paths
