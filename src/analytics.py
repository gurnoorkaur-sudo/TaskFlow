"""Pandas-powered productivity analytics.

The public entry point is :func:`analyze`, which turns a list of ``Task``
objects into a :class:`ProductivityReport` containing scalar KPIs, tidy
DataFrames for charting, and plain-English insights.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

import pandas as pd

from . import config
from .models import Task

WEEKDAY_ORDER = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
TREND_WINDOW = 4
CHART_WEEKS = 10


@dataclass
class ProductivityReport:
    generated_on: date
    totals: dict[str, int]
    rates: dict[str, float]
    time_metrics: dict[str, float]
    streaks: dict[str, int]
    weekly: pd.DataFrame
    by_category: pd.DataFrame
    by_priority: pd.DataFrame
    by_weekday: pd.DataFrame
    by_status: pd.DataFrame
    trend_pct: Optional[float]
    insights: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.totals["total"]


# ---------------------------------------------------------------------------
# Data preparation
# ---------------------------------------------------------------------------
def tasks_to_frame(tasks: Iterable[Task]) -> pd.DataFrame:
    """Flatten tasks into a typed DataFrame used by metrics and charts."""
    columns = [
        "id",
        "title",
        "description",
        "category",
        "priority",
        "status",
        "created_at",
        "due_date",
        "completed_at",
        "estimated_minutes",
        "actual_minutes",
        "tags",
        "notes",
    ]
    rows = [task.to_dict() for task in tasks]
    frame = pd.DataFrame(rows, columns=columns)

    for column in ("created_at", "due_date", "completed_at"):
        frame[column] = pd.to_datetime(frame[column], errors="coerce")
    for column in ("estimated_minutes", "actual_minutes"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0).astype(int)
    frame["tags"] = frame["tags"].apply(lambda value: "; ".join(value) if isinstance(value, list) else value)
    return frame


# ---------------------------------------------------------------------------
# Individual metric helpers
# ---------------------------------------------------------------------------
def completion_streaks(days: Iterable[date], today: date) -> tuple[int, int]:
    """Return ``(current_streak, longest_streak)`` of days with completions."""
    unique = sorted(set(days))
    if not unique:
        return 0, 0

    longest = run = 1
    for previous, current in zip(unique, unique[1:]):
        run = run + 1 if (current - previous).days == 1 else 1
        longest = max(longest, run)

    day_set = set(unique)
    anchor = today if today in day_set else today - timedelta(days=1)
    streak = 0
    while anchor in day_set:
        streak += 1
        anchor -= timedelta(days=1)
    return streak, longest


def _week_start(value: date) -> date:
    return value - timedelta(days=value.weekday())


def _weekly_frame(frame: pd.DataFrame, today: date) -> pd.DataFrame:
    completed = frame[frame["completed_at"].notna()].copy()
    completion_dates = completed["completed_at"].dt.date

    anchor = today
    if not completion_dates.empty:
        anchor = max(anchor, max(completion_dates))
    end_week = _week_start(anchor)
    starts = [end_week - timedelta(weeks=offset) for offset in range(CHART_WEEKS - 1, -1, -1)]

    counts = {start: 0 for start in starts}
    if not completion_dates.empty:
        for value in completion_dates:
            start = _week_start(value)
            if start in counts:
                counts[start] += 1

    if not completed.empty:
        completed["week_start"] = completed["completed_at"].dt.normalize() - pd.to_timedelta(
            completed["completed_at"].dt.weekday, unit="D"
        )
        created_weekly = (
            frame.assign(
                week_start=frame["created_at"].dt.normalize()
                - pd.to_timedelta(frame["created_at"].dt.weekday, unit="D")
            )
            .groupby("week_start")
            .size()
        )
    else:
        created_weekly = pd.Series(dtype=int)

    weekly = pd.DataFrame(
        {
            "week_start": pd.to_datetime(starts),
            "completed": [counts[start] for start in starts],
        }
    )
    weekly["created"] = weekly["week_start"].map(created_weekly).fillna(0).astype(int)
    weekly["moving_avg"] = weekly["completed"].rolling(TREND_WINDOW, min_periods=1).mean().round(2)
    weekly["week_label"] = weekly["week_start"].dt.strftime("%d %b")
    return weekly


def _category_frame(frame: pd.DataFrame, today: date) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    today_ts = pd.Timestamp(today)
    for category in config.CATEGORIES:
        subset = frame[frame["category"] == category]
        if subset.empty:
            continue
        considered = subset[subset["status"] != "Cancelled"]
        completed = subset[subset["status"] == "Completed"]
        active = subset[~subset["status"].isin(config.TERMINAL_STATUSES)]
        overdue = active[active["due_date"] < today_ts]
        rows.append(
            {
                "category": category,
                "total": int(len(subset)),
                "completed": int(len(completed)),
                "active": int(len(active)),
                "overdue": int(len(overdue)),
                "completion_rate": round(len(completed) / len(considered) * 100, 1)
                if len(considered)
                else 0.0,
                "estimated_minutes": int(subset["estimated_minutes"].sum()),
                "actual_minutes": int(completed["actual_minutes"].sum()),
                "avg_cycle_days": round(
                    (completed["completed_at"] - completed["created_at"]).dt.days.mean(), 1
                )
                if not completed.empty
                else 0.0,
            }
        )
    return pd.DataFrame(rows)


def _priority_frame(frame: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for priority in config.PRIORITIES:
        subset = frame[frame["priority"] == priority]
        if subset.empty:
            continue
        considered = subset[subset["status"] != "Cancelled"]
        completed = subset[subset["status"] == "Completed"]
        rows.append(
            {
                "priority": priority,
                "total": int(len(subset)),
                "completed": int(len(completed)),
                "completion_rate": round(len(completed) / len(considered) * 100, 1)
                if len(considered)
                else 0.0,
            }
        )
    return pd.DataFrame(rows)


def _weekday_frame(frame: pd.DataFrame) -> pd.DataFrame:
    completed = frame[frame["completed_at"].notna()].copy()
    if completed.empty:
        counts = pd.Series(0, index=WEEKDAY_ORDER)
    else:
        counts = completed["completed_at"].dt.day_name().value_counts().reindex(WEEKDAY_ORDER, fill_value=0)
    return pd.DataFrame({"weekday": WEEKDAY_ORDER, "completed": counts.astype(int).to_numpy()})


# ---------------------------------------------------------------------------
# Insights
# ---------------------------------------------------------------------------
def _build_insights(
    totals: dict[str, int],
    rates: dict[str, float],
    time_metrics: dict[str, float],
    streaks: dict[str, int],
    by_category: pd.DataFrame,
    trend_pct: Optional[float],
    focus_titles: list[str],
) -> list[str]:
    insights: list[str] = []

    if totals["total"] == 0:
        return ["No tasks yet. Add a few tasks and the analysis will appear here."]

    insights.append(
        f"Completion rate is {rates['completion_rate']:.1f}% "
        f"({totals['completed']} completed of {totals['considered']} considered tasks)."
    )

    if trend_pct is None:
        insights.append("There is not enough history for a four-week trend comparison yet.")
    elif trend_pct >= 5:
        insights.append(f"Completions are up {trend_pct:.0f}% over the last four weeks versus the previous four.")
    elif trend_pct <= -5:
        insights.append(f"Completions are down {abs(trend_pct):.0f}% over the last four weeks; consider a lighter plan.")
    else:
        insights.append("Weekly completion volume is steady (within 5% of the previous four weeks).")

    if totals["overdue"]:
        worst = ""
        if not by_category.empty:
            row = by_category.sort_values("overdue", ascending=False).iloc[0]
            if row["overdue"] > 0:
                worst = f" {row['category']} accounts for {int(row['overdue'])} of them."
        verb = "is" if totals["due_today"] == 1 else "are"
        insights.append(
            f"{totals['overdue']} active task(s) are overdue and {totals['due_today']} {verb} due today.{worst}"
        )
    else:
        insights.append("No active tasks are overdue - deadlines are under control.")

    if not by_category.empty:
        rated = by_category[by_category["total"] >= 2].sort_values("completion_rate", ascending=False)
        if not rated.empty:
            best = rated.iloc[0]
            worst_cat = rated.iloc[-1]
            if best["category"] != worst_cat["category"]:
                insights.append(
                    f"{best['category']} is the strongest category ({best['completion_rate']:.0f}% complete), "
                    f"while {worst_cat['category']} trails at {worst_cat['completion_rate']:.0f}%."
                )
            else:
                insights.append(
                    f"{best['category']} leads with a {best['completion_rate']:.0f}% completion rate."
                )

    if totals["completed"]:
        if rates["estimate_accuracy"] >= 85:
            insights.append(
                f"Estimates are reliable: actual time was within "
                f"{100 - rates['estimate_accuracy']:.0f}% of the plan."
            )
        else:
            insights.append(
                f"Estimate accuracy is {rates['estimate_accuracy']:.0f}%; "
                "tasks are taking longer than planned, so add buffer time."
            )

    if streaks["current"]:
        insights.append(
            f"Current completion streak: {streaks['current']} day(s); longest streak: {streaks['longest']} day(s)."
        )
    else:
        insights.append(f"Longest completion streak: {streaks['longest']} day(s). Complete one task today to start a new streak.")

    if focus_titles:
        insights.append(f"Focus next on: {focus_titles[0]}.")
    return insights


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def analyze(tasks: Iterable[Task], today: Optional[date] = None) -> ProductivityReport:
    """Compute the full productivity report for *tasks*."""
    task_list = list(tasks)
    reference = today or date.today()
    frame = tasks_to_frame(task_list)
    today_ts = pd.Timestamp(reference)

    total = len(task_list)
    status_counts = frame["status"].value_counts().to_dict() if total else {}
    completed_count = int(status_counts.get("Completed", 0))
    cancelled_count = int(status_counts.get("Cancelled", 0))
    pending_count = int(status_counts.get("Pending", 0))
    in_progress_count = int(status_counts.get("In Progress", 0))
    considered = total - cancelled_count

    active_mask = ~frame["status"].isin(config.TERMINAL_STATUSES) if total else pd.Series(dtype=bool)
    overdue_mask = active_mask & (frame["due_date"] < today_ts) if total else pd.Series(dtype=bool)
    due_today_mask = active_mask & (frame["due_date"] == today_ts) if total else pd.Series(dtype=bool)
    due_week_mask = (
        active_mask
        & (frame["due_date"] >= today_ts)
        & (frame["due_date"] <= today_ts + pd.Timedelta(days=6))
        if total
        else pd.Series(dtype=bool)
    )

    overdue_count = int(overdue_mask.sum())
    active_count = int(active_mask.sum())
    due_today_count = int(due_today_mask.sum())
    due_week_count = int(due_week_mask.sum())

    completed = frame[frame["completed_at"].notna()]
    on_time_count = int((completed["completed_at"] <= completed["due_date"]).sum())

    completion_rate = completed_count / considered * 100 if considered else 0.0
    overdue_rate = overdue_count / active_count * 100 if active_count else 0.0
    on_time_rate = on_time_count / completed_count * 100 if completed_count else 0.0

    cycle_days = (completed["completed_at"] - completed["created_at"]).dt.days
    avg_cycle = float(cycle_days.mean()) if not cycle_days.empty else 0.0

    total_estimated = int(frame["estimated_minutes"].sum()) if total else 0
    total_actual = int(frame["actual_minutes"].sum()) if total else 0
    timed = completed[completed["estimated_minutes"] > 0]
    if timed.empty:
        estimate_accuracy = 0.0
        avg_estimated = 0.0
        avg_actual = 0.0
    else:
        error = (timed["actual_minutes"] - timed["estimated_minutes"]).abs() / timed["estimated_minutes"]
        estimate_accuracy = max(0.0, 100.0 - float(error.mean() * 100))
        avg_estimated = float(timed["estimated_minutes"].mean())
        avg_actual = float(timed["actual_minutes"].mean())

    completion_days = [value.date() for value in completed["completed_at"].dropna()]
    current_streak, longest_streak = completion_streaks(completion_days, reference)

    weekly = _weekly_frame(frame, reference) if total else _empty_weekly()
    by_category = _category_frame(frame, reference) if total else pd.DataFrame()
    by_priority = _priority_frame(frame) if total else pd.DataFrame()
    by_weekday = _weekday_frame(frame) if total else pd.DataFrame(
        {"weekday": list(WEEKDAY_ORDER), "completed": [0] * len(WEEKDAY_ORDER)}
    )
    by_status = pd.DataFrame(
        {
            "status": list(config.STATUSES),
            "count": [int(status_counts.get(name, 0)) for name in config.STATUSES],
        }
    )

    trend_pct: Optional[float] = None
    if len(weekly) >= TREND_WINDOW * 2:
        last = float(weekly["completed"].iloc[-TREND_WINDOW:].sum())
        previous = float(weekly["completed"].iloc[-TREND_WINDOW * 2 : -TREND_WINDOW].sum())
        if previous > 0:
            trend_pct = round((last - previous) / previous * 100, 1)
        elif last > 0:
            trend_pct = 100.0
        else:
            trend_pct = 0.0

    totals = {
        "total": total,
        "considered": considered,
        "completed": completed_count,
        "pending": pending_count,
        "in_progress": in_progress_count,
        "cancelled": cancelled_count,
        "active": active_count,
        "overdue": overdue_count,
        "due_today": due_today_count,
        "due_this_week": due_week_count,
        "on_time": on_time_count,
    }
    rates = {
        "completion_rate": round(completion_rate, 1),
        "overdue_rate": round(overdue_rate, 1),
        "on_time_rate": round(on_time_rate, 1),
        "estimate_accuracy": round(estimate_accuracy, 1),
    }
    time_metrics = {
        "avg_cycle_days": round(avg_cycle, 1),
        "total_estimated_minutes": total_estimated,
        "total_actual_minutes": total_actual,
        "avg_estimated_minutes": round(avg_estimated, 1),
        "avg_actual_minutes": round(avg_actual, 1),
    }
    streaks = {"current": current_streak, "longest": longest_streak}

    focus = sorted(
        [task for task in task_list if not task.is_terminal],
        key=lambda item: (-item.effective_score(reference), item.due_on),
    )
    insights = _build_insights(
        totals, rates, time_metrics, streaks, by_category, trend_pct, [task.title for task in focus[:3]]
    )

    return ProductivityReport(
        generated_on=reference,
        totals=totals,
        rates=rates,
        time_metrics=time_metrics,
        streaks=streaks,
        weekly=weekly,
        by_category=by_category,
        by_priority=by_priority,
        by_weekday=by_weekday,
        by_status=by_status,
        trend_pct=trend_pct,
        insights=insights,
    )


def _empty_weekly() -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "week_start": pd.to_datetime([]),
            "completed": pd.Series(dtype=int),
            "created": pd.Series(dtype=int),
            "moving_avg": pd.Series(dtype=float),
            "week_label": pd.Series(dtype=str),
        }
    )
    return frame


def format_minutes(minutes: float) -> str:
    """Render minutes as ``2h 15m`` for reports and the CLI."""
    total = int(round(minutes))
    hours, mins = divmod(total, 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


def summary_table(report: ProductivityReport) -> list[tuple[str, str]]:
    """A stable ``(label, value)`` list used by the CLI and the report."""
    totals = report.totals
    rates = report.rates
    time_metrics = report.time_metrics
    return [
        ("Total tasks", str(totals["total"])),
        ("Completed", str(totals["completed"])),
        ("Active", str(totals["active"])),
        ("Overdue", str(totals["overdue"])),
        ("Due today", str(totals["due_today"])),
        ("Due this week", str(totals["due_this_week"])),
        ("Completion rate", f"{rates['completion_rate']:.1f}%"),
        ("On-time rate", f"{rates['on_time_rate']:.1f}%"),
        ("Overdue rate", f"{rates['overdue_rate']:.1f}%"),
        ("Estimate accuracy", f"{rates['estimate_accuracy']:.1f}%"),
        ("Average cycle time", f"{time_metrics['avg_cycle_days']:.1f} days"),
        ("Planned time", format_minutes(time_metrics["total_estimated_minutes"])),
        ("Logged time", format_minutes(time_metrics["total_actual_minutes"])),
        ("Current streak", f"{report.streaks['current']} day(s)"),
        ("Longest streak", f"{report.streaks['longest']} day(s)"),
    ]


def export_summary_csv(report: ProductivityReport, path) -> "Path":
    """Write scalar KPIs plus the category and weekly tables for evidence."""
    from pathlib import Path

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    metrics = pd.DataFrame(summary_table(report), columns=["metric", "value"])
    metrics.to_csv(target, index=False, encoding="utf-8-sig")

    tables_dir = target.parent
    if not report.by_category.empty:
        report.by_category.to_csv(tables_dir / "category_summary.csv", index=False, encoding="utf-8-sig")
    if not report.weekly.empty:
        report.weekly.drop(columns=["week_start"]).to_csv(
            tables_dir / "weekly_trend.csv", index=False, encoding="utf-8-sig"
        )
    if not report.by_priority.empty:
        report.by_priority.to_csv(tables_dir / "priority_summary.csv", index=False, encoding="utf-8-sig")
    return target
