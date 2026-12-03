"""Tests for task validation, derived fields and serialisation."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from src.exceptions import ValidationError
from src.models import Task


def test_valid_task_receives_defaults(make_task):
    task = make_task()
    assert task.status == "Pending"
    assert task.tags == []
    assert task.created_at == "2026-11-01"
    assert task.due_date == "2026-11-10"


def test_title_is_trimmed(make_task):
    assert make_task(title="  Trim me  ").title == "Trim me"


@pytest.mark.parametrize("title", ["", "   ", "\t\n"])
def test_empty_title_rejected(make_task, title):
    with pytest.raises(ValidationError) as excinfo:
        make_task(title=title)
    assert excinfo.value.field == "title"


def test_title_boundary_lengths(make_task):
    assert make_task(title="x").title == "x"
    longest = "x" * 120
    assert make_task(title=longest).title == longest
    with pytest.raises(ValidationError):
        make_task(title="x" * 121)


def test_domain_values_are_case_insensitive(make_task):
    task = make_task(category="study", priority="hIgH", status="pending")
    assert (task.category, task.priority, task.status) == ("Study", "High", "Pending")


@pytest.mark.parametrize(
    "field,value",
    [("category", "Errands"), ("priority", "Urgent"), ("status", "Done"), ("category", "")],
)
def test_invalid_domain_values_rejected(make_task, field, value):
    with pytest.raises(ValidationError):
        make_task(**{field: value})


def test_due_date_cannot_precede_creation(make_task):
    with pytest.raises(ValidationError) as excinfo:
        make_task(created_at="2026-11-10", due_date="2026-11-09")
    assert excinfo.value.field == "due_date"


def test_due_date_equal_to_creation_is_allowed(make_task):
    assert make_task(created_at="2026-11-10", due_date="2026-11-10").due_date == "2026-11-10"


@pytest.mark.parametrize("value", ["not-a-date", "2026-13-01", "01-12-2026"])
def test_invalid_date_formats_rejected(make_task, value):
    with pytest.raises(ValidationError):
        make_task(due_date=value)


@pytest.mark.parametrize("minutes", [0, 1, 1439, 1440])
def test_valid_minute_boundaries(make_task, minutes):
    assert make_task(estimated_minutes=minutes).estimated_minutes == minutes


@pytest.mark.parametrize("minutes", [-1, 1441, "ten"])
def test_invalid_minutes_rejected(make_task, minutes):
    with pytest.raises(ValidationError):
        make_task(estimated_minutes=minutes)


def test_completed_requires_completed_at(make_task):
    with pytest.raises(ValidationError) as excinfo:
        make_task(status="Completed")
    assert excinfo.value.field == "completed_at"


def test_completed_at_rejected_for_open_task(make_task):
    with pytest.raises(ValidationError):
        make_task(status="Pending", completed_at="2026-11-05")


def test_completed_before_creation_rejected(make_task):
    with pytest.raises(ValidationError):
        make_task(status="Completed", completed_at="2026-10-01")


def test_tags_accept_comma_separated_string(make_task):
    task = make_task(tags="college, deadline; python, COllEGE")
    assert task.tags == ["college", "deadline", "python"]


def test_too_many_tags_rejected(make_task):
    with pytest.raises(ValidationError):
        make_task(tags=["a", "b", "c", "d", "e", "f"])


def test_tag_length_limit(make_task):
    with pytest.raises(ValidationError):
        make_task(tags=["x" * 21])


def test_effective_priority_escalates_overdue_and_due_today(make_task):
    overdue = make_task(due_date="2026-11-30", priority="Low")
    due_today = make_task(due_date="2026-12-02", priority="Low")
    assert overdue.effective_priority(date(2026, 12, 2)) == "Critical"
    assert due_today.effective_priority(date(2026, 12, 2)) == "Critical"


@pytest.mark.parametrize(
    "days,priority,expected",
    [(1, "Low", "Medium"), (2, "Medium", "High"), (3, "Low", "Low"), (1, "Critical", "Critical")],
)
def test_effective_priority_bumps_one_level(make_task, days, priority, expected):
    task = make_task(priority=priority)
    task.due_date = (date(2026, 12, 2) + timedelta(days=days)).isoformat()
    assert task.effective_priority(date(2026, 12, 2)) == expected


def test_terminal_task_priority_is_not_escalated(make_task):
    task = make_task(status="Completed", completed_at="2026-11-05", priority="Low", due_date="2026-11-10")
    assert task.effective_priority(date(2026, 12, 2)) == "Low"


def test_on_time_and_cycle_days(make_task):
    on_time = make_task(status="Completed", completed_at="2026-11-05")
    late = make_task(status="Completed", completed_at="2026-11-15")
    assert on_time.is_on_time() is True
    assert late.is_on_time() is False
    assert on_time.cycle_days() == 4
    assert make_task().cycle_days() is None


def test_from_dict_missing_title_raises():
    with pytest.raises(ValidationError):
        Task.from_dict({"id": "T-0001"})


def test_dict_roundtrip(make_task):
    task = make_task(tags=["one", "two"], description="Details", notes="Note")
    restored = Task.from_dict(task.to_dict())
    assert restored.to_dict() == task.to_dict()


def test_matches_searches_all_fields(make_task):
    task = make_task(title="Revise SQL", tags=["college"], notes="Chapter 4")
    assert task.matches("sql")
    assert task.matches("COLLEGE")
    assert task.matches("chapter")
    assert task.matches("T-0001")
    assert not task.matches("biology")
