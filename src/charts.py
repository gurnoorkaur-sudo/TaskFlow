"""Matplotlib chart builders for TaskFlow.

Every chart is produced by a ``_draw_*`` helper so the same visual can be used
standalone or assembled into the combined dashboard without duplicated code.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Iterable, Optional

import matplotlib

matplotlib.use("Agg")  # headless-safe: works in CI, terminals and Streamlit

import matplotlib.pyplot as plt
import numpy as np

from . import config
from .analytics import ProductivityReport, analyze
from .models import Task

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.edgecolor": "#D0D5DD",
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "grid.color": "#E8ECF2",
        "grid.linewidth": 0.8,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    }
)

ACCENT = "#3454D1"
MUTED = "#98A2B3"
GREEN = "#2FC25B"
ORANGE = "#F6BD16"
RED = "#E8684A"


def _footer(fig: plt.Figure, report: ProductivityReport) -> None:
    fig.text(
        0.99,
        0.005,
        f"TaskFlow | generated {report.generated_on.isoformat()} | {report.totals['total']} tasks",
        ha="right",
        va="bottom",
        fontsize=7,
        color=MUTED,
    )


def _empty(ax: plt.Axes, message: str = "No data yet") -> None:
    ax.axis("off")
    ax.text(0.5, 0.5, message, ha="center", va="center", fontsize=11, color=MUTED)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------
def _draw_status(ax: plt.Axes, report: ProductivityReport) -> None:
    frame = report.by_status
    values = frame["count"].tolist()
    if sum(values) == 0:
        _empty(ax)
        return
    labels = [f"{name} ({count})" for name, count in zip(frame["status"], values) if count > 0]
    kept_values = [count for count in values if count > 0]
    colors = [
        config.STATUS_COLORS.get(name, MUTED)
        for name, count in zip(frame["status"], values)
        if count > 0
    ]
    wedges, _, autotexts = ax.pie(
        kept_values,
        labels=labels,
        colors=colors,
        autopct=lambda pct: f"{pct:.0f}%",
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.42, "edgecolor": "white", "linewidth": 1.5},
        textprops={"fontsize": 8},
    )
    for text in autotexts:
        text.set_color("white")
        text.set_fontweight("bold")
        text.set_fontsize(8)
    ax.text(0, 0, f"{sum(values)}\ntasks", ha="center", va="center", fontsize=12, fontweight="bold")
    ax.set_title("Task status distribution")


def _draw_weekly(ax: plt.Axes, report: ProductivityReport) -> None:
    weekly = report.weekly
    if weekly.empty or weekly["completed"].sum() == 0:
        _empty(ax)
        return
    x = np.arange(len(weekly))
    ax.bar(x, weekly["completed"], color="#9DB4FF", width=0.62, label="Completed tasks")
    ax.plot(x, weekly["moving_avg"], color=ORANGE, marker="o", linewidth=2, markersize=4, label="4-week average")
    for index, value in enumerate(weekly["completed"]):
        if value:
            ax.text(index, value + 0.15, str(int(value)), ha="center", fontsize=8, color="#344054")
    ax.set_xticks(x)
    ax.set_xticklabels(weekly["week_label"], rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Tasks completed")
    ax.set_title("Weekly completion trend")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_ylim(0, max(1, int(weekly["completed"].max()) + 2))
    ax.margins(x=0.02)


def _draw_category(ax: plt.Axes, report: ProductivityReport) -> None:
    frame = report.by_category
    if frame.empty:
        _empty(ax)
        return
    y = np.arange(len(frame))
    completed = frame["completed"].to_numpy()
    active = frame["active"].to_numpy()
    cancelled = (frame["total"] - completed - active).clip(lower=0).to_numpy()
    ax.barh(y, completed, color=GREEN, label="Completed")
    ax.barh(y, active, left=completed, color="#5B8FF9", label="Active")
    ax.barh(y, cancelled, left=completed + active, color="#C6CBD4", label="Cancelled")
    for index, row in frame.reset_index(drop=True).iterrows():
        ax.text(
            row["total"] + 0.25,
            index,
            f"{row['completion_rate']:.0f}%",
            va="center",
            fontsize=8,
            color="#475467",
        )
    ax.set_yticks(y)
    ax.set_yticklabels(frame["category"])
    ax.invert_yaxis()
    ax.set_xlabel("Tasks")
    ax.set_title("Category performance (label = completion rate)")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.margins(x=0.15)


def _draw_weekday(ax: plt.Axes, report: ProductivityReport) -> None:
    frame = report.by_weekday
    if frame.empty or frame["completed"].sum() == 0:
        _empty(ax)
        return
    values = frame["completed"].to_numpy()
    peak = int(values.max())
    colors = [ORANGE if value == peak and peak > 0 else "#9DB4FF" for value in values]
    bars = ax.bar(frame["weekday"], values, color=colors, width=0.65)
    for bar, value in zip(bars, values):
        if value:
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.1, str(int(value)), ha="center", fontsize=8)
    ax.set_ylabel("Tasks completed")
    ax.set_title("Most productive weekdays")
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylim(0, max(1, peak + 2))


def _draw_priority(ax: plt.Axes, report: ProductivityReport) -> None:
    frame = report.by_priority
    if frame.empty:
        _empty(ax)
        return
    x = np.arange(len(frame))
    width = 0.36
    ax.bar(x - width / 2, frame["total"], width, color="#D6DEFF", label="All tasks")
    ax.bar(x + width / 2, frame["completed"], width, color=GREEN, label="Completed")
    for index, row in frame.reset_index(drop=True).iterrows():
        ax.text(index, max(row["total"], row["completed"]) + 0.25, f"{row['completion_rate']:.0f}%", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(frame["priority"])
    ax.set_ylabel("Tasks")
    ax.set_title("Priority mix vs completion")
    ax.legend(frameon=False, fontsize=8)
    ax.set_ylim(0, max(1, int(frame["total"].max()) + 3))


def _draw_scatter(ax: plt.Axes, report: ProductivityReport, tasks: Iterable[Task]) -> None:
    completed = [
        task
        for task in tasks
        if task.status == "Completed" and task.estimated_minutes > 0 and task.actual_minutes > 0
    ]
    if not completed:
        _empty(ax)
        return
    for category in config.CATEGORIES:
        subset = [task for task in completed if task.category == category]
        if not subset:
            continue
        ax.scatter(
            [task.estimated_minutes for task in subset],
            [task.actual_minutes for task in subset],
            s=42,
            alpha=0.85,
            color=config.CATEGORY_COLORS.get(category, MUTED),
            edgecolor="white",
            linewidth=0.6,
            label=category,
        )
    highest = max(max(task.estimated_minutes, task.actual_minutes) for task in completed)
    limit = max(15, highest + 10)
    ax.plot([0, limit], [0, limit], linestyle="--", color="#667085", linewidth=1)
    ax.text(limit * 0.72, limit * 0.78, "actual = estimate", fontsize=8, color="#667085", rotation=38)
    ax.set_xlim(0, limit)
    ax.set_ylim(0, limit)
    ax.set_xlabel("Estimated minutes")
    ax.set_ylabel("Actual minutes")
    ax.set_title("Estimate vs actual effort")
    ax.legend(frameon=False, fontsize=7, loc="upper left", ncol=2)


# ---------------------------------------------------------------------------
# Standalone figures
# ---------------------------------------------------------------------------
def _figure(width: float = 8.0, height: float = 4.8) -> tuple[plt.Figure, plt.Axes]:
    fig, ax = plt.subplots(figsize=(width, height))
    return fig, ax


def status_chart(report: ProductivityReport) -> plt.Figure:
    fig, ax = _figure(6.4, 4.8)
    _draw_status(ax, report)
    _footer(fig, report)
    fig.tight_layout()
    return fig


def weekly_chart(report: ProductivityReport) -> plt.Figure:
    fig, ax = _figure(9.0, 4.8)
    _draw_weekly(ax, report)
    _footer(fig, report)
    fig.tight_layout()
    return fig


def category_chart(report: ProductivityReport) -> plt.Figure:
    fig, ax = _figure(9.0, 4.8)
    _draw_category(ax, report)
    _footer(fig, report)
    fig.tight_layout()
    return fig


def weekday_chart(report: ProductivityReport) -> plt.Figure:
    fig, ax = _figure(9.0, 4.4)
    _draw_weekday(ax, report)
    _footer(fig, report)
    fig.tight_layout()
    return fig


def priority_chart(report: ProductivityReport) -> plt.Figure:
    fig, ax = _figure(8.0, 4.4)
    _draw_priority(ax, report)
    _footer(fig, report)
    fig.tight_layout()
    return fig


def effort_chart(report: ProductivityReport, tasks: Iterable[Task]) -> plt.Figure:
    fig, ax = _figure(7.0, 5.4)
    _draw_scatter(ax, report, tasks)
    _footer(fig, report)
    fig.tight_layout()
    return fig


def dashboard_chart(report: ProductivityReport, tasks: Iterable[Task]) -> plt.Figure:
    fig, axes = plt.subplots(2, 3, figsize=(16, 9.5))
    _draw_status(axes[0][0], report)
    _draw_weekly(axes[0][1], report)
    _draw_category(axes[0][2], report)
    _draw_weekday(axes[1][0], report)
    _draw_priority(axes[1][1], report)
    _draw_scatter(axes[1][2], report, tasks)
    fig.suptitle("TaskFlow productivity dashboard", fontsize=16, fontweight="bold", y=0.985)
    _footer(fig, report)
    fig.tight_layout(rect=(0, 0.01, 1, 0.96))
    return fig


CHART_FILES = {
    "status": ("01_status_distribution.png", status_chart),
    "weekly": ("02_weekly_completion.png", weekly_chart),
    "category": ("03_category_performance.png", category_chart),
    "weekday": ("04_weekday_productivity.png", weekday_chart),
    "priority": ("05_priority_completion.png", priority_chart),
    "effort": ("06_estimate_vs_actual.png", effort_chart),
    "dashboard": ("07_dashboard.png", dashboard_chart),
}


def generate_all(
    tasks: Iterable[Task],
    out_dir: Optional[Path | str] = None,
    report: Optional[ProductivityReport] = None,
) -> dict[str, Path]:
    """Render every chart to PNG and return ``{chart_key: path}``."""
    target = Path(out_dir) if out_dir else config.PLOTS_DIR
    target.mkdir(parents=True, exist_ok=True)
    task_list = list(tasks)
    report = report or analyze(task_list)
    generated: dict[str, Path] = {}
    for key, (filename, builder) in CHART_FILES.items():
        if key in ("effort", "dashboard"):
            figure = builder(report, task_list)  # type: ignore[call-arg]
        else:
            figure = builder(report)  # type: ignore[call-arg]
        path = target / filename
        figure.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(figure)
        generated[key] = path
    return generated
