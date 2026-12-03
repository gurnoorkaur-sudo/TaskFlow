"""Tests for the shared table, detail and Markdown renderers."""

from __future__ import annotations

from datetime import date

from src.analytics import analyze
from src.reports import (
    detail_block,
    export_summary_markdown,
    format_table,
    summary_markdown,
    task_table,
)


def test_format_table_truncates_long_cells():
    rendered = format_table(("Name", "Value"), [("a very long label", 10)], (8, 5))
    assert "a ver..." in rendered
    assert "Name" in rendered


def test_task_table_contains_task_fields(make_task):
    task = make_task(title="Read chapter", tags=["study"])
    rendered = task_table([task])
    assert "Read chapter" in rendered
    assert "Study" in rendered
    assert "study" in rendered


def test_task_table_empty_message():
    assert task_table([]) == "No tasks to display."


def test_detail_block_lists_metadata(make_task):
    task = make_task(title="Detailed", description="Some details", notes="A note")
    rendered = detail_block(task)
    assert "Detailed" in rendered
    assert "Some details" in rendered
    assert "A note" in rendered
    assert "effective:" in rendered


def test_summary_markdown_has_kpis_and_insights(make_task):
    tasks = [
        make_task(
            status="Completed",
            completed_at="2026-11-05",
            actual_minutes=30,
        )
    ]
    report = analyze(tasks, today=date(2026, 12, 2))
    markdown = summary_markdown(report)
    assert "Productivity snapshot" in markdown
    assert "Completion rate" in markdown
    assert "Key insights" in markdown
    assert "Category breakdown" in markdown


def test_export_summary_markdown(make_task, tmp_path):
    report = analyze([make_task()], today=date(2026, 12, 2))
    target = export_summary_markdown(report, tmp_path / "summary.md")
    assert target.exists()
    assert "Total tasks" in target.read_text(encoding="utf-8")
