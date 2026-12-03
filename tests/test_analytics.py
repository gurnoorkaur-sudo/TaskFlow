"""Tests for Pandas metrics, trends, streaks and insight generation."""

from __future__ import annotations

from datetime import date

import pytest

from src.analytics import analyze, completion_streaks, format_minutes, summary_table, tasks_to_frame


@pytest.fixture
def sample_tasks(make_task):
    return [
        make_task(
            id="T-0001",
            title="On time A",
            category="Study",
            priority="High",
            status="Completed",
            created_at="2026-11-20",
            due_date="2026-11-25",
            completed_at="2026-11-24",
            estimated_minutes=60,
            actual_minutes=70,
        ),
        make_task(
            id="T-0002",
            title="Late B",
            category="Work",
            priority="Medium",
            status="Completed",
            created_at="2026-11-18",
            due_date="2026-11-22",
            completed_at="2026-11-25",
            estimated_minutes=30,
            actual_minutes=45,
        ),
        make_task(
            id="T-0003",
            title="Today C",
            category="Health",
            priority="Low",
            status="Completed",
            created_at="2026-11-28",
            due_date="2026-12-03",
            completed_at="2026-12-02",
            estimated_minutes=45,
            actual_minutes=40,
        ),
        make_task(
            id="T-0004",
            title="Overdue D",
            category="Study",
            priority="Critical",
            created_at="2026-11-20",
            due_date="2026-11-30",
        ),
        make_task(
            id="T-0005",
            title="Due today E",
            category="Chores",
            priority="Medium",
            status="In Progress",
            created_at="2026-11-25",
            due_date="2026-12-02",
        ),
        make_task(
            id="T-0006",
            title="Cancelled F",
            category="Personal",
            priority="Low",
            status="Cancelled",
            created_at="2026-11-01",
            due_date="2026-11-10",
        ),
        make_task(
            id="T-0007",
            title="Soon G",
            category="Work",
            priority="High",
            created_at="2026-11-29",
            due_date="2026-12-05",
        ),
    ]


def test_empty_report_is_safe():
    report = analyze([], today=date(2026, 12, 2))
    assert report.totals["total"] == 0
    assert report.rates["completion_rate"] == 0
    assert report.weekly.empty
    assert "No tasks yet" in report.insights[0]
    assert summary_table(report)[0] == ("Total tasks", "0")


def test_frame_parses_dates_and_numbers(sample_tasks):
    frame = tasks_to_frame(sample_tasks)
    assert str(frame.loc[0, "due_date"].date()) == "2026-11-25"
    assert frame.loc[0, "estimated_minutes"] == 60


def test_totals_and_rates(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    assert report.totals == {
        "total": 7,
        "considered": 6,
        "completed": 3,
        "pending": 2,
        "in_progress": 1,
        "cancelled": 1,
        "active": 3,
        "overdue": 1,
        "due_today": 1,
        "due_this_week": 2,
        "on_time": 2,
    }
    assert report.rates["completion_rate"] == pytest.approx(50.0)
    assert report.rates["overdue_rate"] == pytest.approx(33.3)
    assert report.rates["on_time_rate"] == pytest.approx(66.7)
    assert report.rates["estimate_accuracy"] == pytest.approx(74.1)


def test_time_metrics(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    assert report.time_metrics["avg_cycle_days"] == pytest.approx(5.0)
    assert report.time_metrics["total_estimated_minutes"] == 255
    assert report.time_metrics["total_actual_minutes"] == 155


def test_weekly_trend_counts(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    assert report.weekly["completed"].sum() == 3
    assert report.weekly["completed"].iloc[-1] == 1
    assert len(report.weekly) == 10
    assert report.trend_pct == 100.0


def test_category_breakdown(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    categories = report.by_category.set_index("category")
    assert categories.loc["Study", "total"] == 2
    assert categories.loc["Study", "overdue"] == 1
    assert categories.loc["Health", "completion_rate"] == pytest.approx(100.0)
    assert categories.loc["Personal", "completion_rate"] == 0.0


def test_priority_breakdown(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    priorities = report.by_priority.set_index("priority")
    assert priorities.loc["Critical", "total"] == 1
    assert priorities.loc["Critical", "completed"] == 0
    assert priorities.loc["Low", "completion_rate"] == pytest.approx(100.0)


def test_weekday_breakdown(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    weekdays = report.by_weekday.set_index("weekday")
    assert weekdays.loc["Wednesday", "completed"] == 2
    assert weekdays.loc["Tuesday", "completed"] == 1


def test_streak_calculation():
    days = [date(2026, 11, 24), date(2026, 11, 25), date(2026, 12, 2)]
    current, longest = completion_streaks(days, date(2026, 12, 2))
    assert current == 1
    assert longest == 2


def test_streak_counts_yesterday_when_today_is_empty():
    days = [date(2026, 11, 30), date(2026, 12, 1)]
    current, longest = completion_streaks(days, date(2026, 12, 2))
    assert (current, longest) == (2, 2)


def test_no_streak_for_empty_history():
    assert completion_streaks([], date(2026, 12, 2)) == (0, 0)


def test_insights_mention_deadlines(sample_tasks):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    combined = " ".join(report.insights).lower()
    assert "overdue" in combined
    assert "completion rate" in combined
    assert "streak" in combined
    assert any("focus next on" in insight.lower() for insight in report.insights)


def test_format_minutes():
    assert format_minutes(0) == "0m"
    assert format_minutes(45) == "45m"
    assert format_minutes(120) == "2h"
    assert format_minutes(135) == "2h 15m"


def test_export_summary_csv(sample_tasks, tmp_path):
    report = analyze(sample_tasks, today=date(2026, 12, 2))
    from src.analytics import export_summary_csv

    path = export_summary_csv(report, tmp_path / "reports" / "metrics_summary.csv")
    assert path.exists()
    text = path.read_text(encoding="utf-8-sig")
    assert "Completion rate" in text
    assert (tmp_path / "reports" / "category_summary.csv").exists()
    assert (tmp_path / "reports" / "weekly_trend.csv").exists()
