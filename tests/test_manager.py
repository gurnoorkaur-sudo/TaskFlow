"""Tests for the task manager: CRUD, search, filtering and rolling back."""

from __future__ import annotations

from datetime import date

import pytest

from src.exceptions import StorageError, TaskNotFoundError, TaskFlowError, ValidationError
from src.manager import TaskManager

TODAY = date.today().isoformat()


def test_add_assigns_sequential_ids(manager):
    first = manager.add_task("First task")
    second = manager.add_task("Second task")
    assert first.id == "T-0001"
    assert second.id == "T-0002"
    assert first.created_at == TODAY


def test_add_persists_to_repository(manager, repo):
    manager.add_task("Persisted task")
    reloaded = TaskManager(repo, today_provider=lambda: manager._today())
    assert [task.title for task in reloaded.all()] == ["Persisted task"]


def test_add_completed_task_sets_completion_date(manager):
    task = manager.add_task("Already done", status="Completed", actual_minutes=25)
    assert task.completed_at == TODAY
    assert task.is_on_time() is True


def test_update_changes_fields(manager):
    task = manager.add_task("Original")
    updated = manager.update_task(task.id, title="Renamed", priority="High", tags=["college"])
    assert updated.title == "Renamed"
    assert updated.priority == "High"
    assert updated.tags == ["college"]


def test_update_to_completed_sets_date_and_reopen_clears_it(manager):
    task = manager.add_task("Finish me")
    assert task.completed_at is None
    completed = manager.update_task(task.id, status="Completed")
    assert completed.completed_at == TODAY
    reopened = manager.update_task(task.id, status="In Progress")
    assert reopened.completed_at is None


def test_update_rejects_unknown_field(manager):
    task = manager.add_task("Task")
    with pytest.raises(ValidationError):
        manager.update_task(task.id, banana="yellow")


def test_update_does_not_change_id(manager):
    task = manager.add_task("Task")
    with pytest.raises(ValidationError):
        manager.update_task(task.id, id="T-9999")


def test_update_missing_task_raises(manager):
    with pytest.raises(TaskNotFoundError):
        manager.update_task("T-9999", title="Nope")


def test_get_is_case_insensitive(manager):
    task = manager.add_task("Task")
    assert manager.get(task.id.lower()).id == task.id


def test_delete_removes_and_persists(manager, repo):
    task = manager.add_task("Delete me")
    removed = manager.delete_task(task.id)
    assert removed.id == task.id
    assert manager.all() == []
    assert TaskManager(repo).all() == []


def test_delete_missing_task_raises(manager):
    with pytest.raises(TaskNotFoundError):
        manager.delete_task("T-0042")


def test_complete_task_twice_raises(manager):
    task = manager.add_task("Once only")
    manager.complete_task(task.id)
    with pytest.raises(TaskFlowError, match="already completed"):
        manager.complete_task(task.id)


def test_search_is_case_insensitive_across_fields(manager):
    manager.add_task("Revise SQL joins", tags=["college"], notes="Chapter four")
    manager.add_task("Buy groceries")
    assert len(manager.search("sql")) == 1
    assert len(manager.search("COLLEGE")) == 1
    assert len(manager.search("chapter")) == 1
    assert len(manager.search("missing")) == 0


def test_filter_by_category_and_status(manager):
    manager.add_task("Study task", category="Study")
    manager.add_task("Work task", category="Work", status="In Progress")
    assert len(manager.filter_tasks(category="study")) == 1
    assert len(manager.filter_tasks(status="In Progress")) == 1
    assert len(manager.filter_tasks(category=["Study", "Work"])) == 2


def test_filter_overdue_only(manager):
    manager.add_task("Overdue", created_at="2026-11-01", due_date="2026-11-10")
    manager.add_task("Upcoming", due_date="2026-12-20")
    overdue = manager.filter_tasks(overdue_only=True)
    assert [task.title for task in overdue] == ["Overdue"]


def test_filter_due_within_days(manager):
    manager.add_task("Soon", due_date="2026-12-03")
    manager.add_task("Later", due_date="2026-12-20")
    results = manager.filter_tasks(due_within_days=2)
    assert [task.title for task in results] == ["Soon"]


def test_filter_can_exclude_terminal_tasks(manager):
    manager.add_task("Open")
    manager.add_task("Done", status="Completed")
    active = manager.filter_tasks(include_terminal=False)
    assert [task.title for task in active] == ["Open"]


def test_sort_priority_uses_urgency(manager):
    manager.add_task("Low but overdue", priority="Low", created_at="2026-11-01", due_date="2026-11-10")
    manager.add_task("High later", priority="High", due_date="2026-12-20")
    ordered = manager.sort_tasks(manager.all(), "priority")
    assert ordered[0].title == "Low but overdue"


def test_focus_today_limits_and_excludes_completed(manager):
    manager.add_task("Done", status="Completed")
    for index in range(7):
        manager.add_task(f"Open {index}", due_date="2026-12-10")
    focus = manager.focus_today(limit=5)
    assert len(focus) == 5
    assert all(task.status != "Completed" for task in focus)


def test_counts_by_status(manager):
    manager.add_task("One")
    manager.add_task("Two", status="In Progress")
    manager.add_task("Three", status="Completed")
    counts = manager.counts_by_status()
    assert counts["Pending"] == 1
    assert counts["Completed"] == 1
    assert counts["Cancelled"] == 0


def test_failed_save_rolls_back_memory(manager, monkeypatch):
    manager.add_task("Existing")
    before = manager.all()

    def explode(tasks):
        raise StorageError("simulated failure")

    monkeypatch.setattr(manager.repository, "save", explode)
    with pytest.raises(StorageError):
        manager.add_task("Should roll back")
    assert [task.id for task in manager.all()] == [task.id for task in before]


def test_export_returns_csv_path(manager):
    manager.add_task("Export me")
    path = manager.export()
    assert path.exists()
    assert "Export me" in path.read_text(encoding="utf-8-sig")
