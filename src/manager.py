"""Task business logic: CRUD, search, filtering, sorting and focus lists."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterable, Optional

from . import config
from .exceptions import TaskNotFoundError, TaskFlowError, ValidationError
from .models import Task, canonical_value, parse_date, today_string
from .storage import TaskRepository

logger = logging.getLogger(__name__)

STATUS_SORT_ORDER = {name: index for index, name in enumerate(config.STATUSES)}


class TaskManager:
    """Coordinates validation, persistence and derived views for tasks."""

    def __init__(
        self,
        repository: Optional[TaskRepository] = None,
        today_provider: Optional[Callable[[], date]] = None,
    ) -> None:
        self.repository = repository or TaskRepository()
        self._today_provider = today_provider or date.today
        self._tasks: list[Task] = self.repository.load()

    # -- helpers ------------------------------------------------------------
    def _today(self) -> date:
        return self._today_provider()

    def _commit(self, new_tasks: list[Task]) -> None:
        """Replace the in-memory list and persist, rolling back on failure."""
        previous = self._tasks
        self._tasks = new_tasks
        try:
            self.repository.save(self._tasks)
        except Exception:
            self._tasks = previous
            raise

    def get(self, task_id: str) -> Task:
        needle = (task_id or "").strip().upper()
        for task in self._tasks:
            if task.id.upper() == needle:
                return task
        raise TaskNotFoundError(task_id)

    def all(self) -> list[Task]:
        return list(self._tasks)

    def reload(self) -> list[Task]:
        self._tasks = self.repository.load()
        return self.all()

    def next_id(self) -> str:
        highest = 0
        for task in self._tasks:
            if task.id.startswith("T-") and task.id[2:].isdigit():
                highest = max(highest, int(task.id[2:]))
        return f"T-{highest + 1:04d}"

    # -- Create -------------------------------------------------------------
    def add_task(
        self,
        title: str,
        description: str = "",
        category: str = "Study",
        priority: str = "Medium",
        status: str = "Pending",
        due_date: Optional[str] = None,
        estimated_minutes: int = 30,
        actual_minutes: int = 0,
        tags: Optional[Iterable[str]] = None,
        notes: str = "",
        created_at: Optional[str] = None,
        completed_at: Optional[str] = None,
    ) -> Task:
        """Validate and store a new task, assigning the next sequential id."""
        created = parse_date(created_at or today_string(), "created_at")
        if due_date is None:
            due_date = (created + timedelta(days=7)).strftime(config.DATE_FORMAT)
        task_status = canonical_value(status, config.STATUSES, "status")
        if task_status == "Completed" and not completed_at:
            completed_at = today_string()

        task = Task(
            id=self.next_id(),
            title=title,
            description=description,
            category=category,
            priority=priority,
            status=task_status,
            created_at=created.strftime(config.DATE_FORMAT),
            due_date=due_date,
            completed_at=completed_at,
            estimated_minutes=estimated_minutes,
            actual_minutes=actual_minutes,
            tags=tags or [],
            notes=notes,
        )
        self._commit([*self._tasks, task])
        logger.info("Added task %s (%s)", task.id, task.title)
        return task

    # -- Update -------------------------------------------------------------
    def update_task(self, task_id: str, **changes: object) -> Task:
        """Apply validated changes to a task. Unknown fields are rejected."""
        task = self.get(task_id)
        allowed = {
            "title",
            "description",
            "category",
            "priority",
            "status",
            "due_date",
            "completed_at",
            "estimated_minutes",
            "actual_minutes",
            "tags",
            "notes",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise ValidationError("field", f"cannot update unknown field(s): {', '.join(sorted(unknown))}.")
        if not changes:
            return task

        data = task.to_dict()
        data.update(changes)

        if "status" in changes:
            data["status"] = canonical_value(changes["status"], config.STATUSES, "status")
            if data["status"] == "Completed":
                if not data.get("completed_at"):
                    data["completed_at"] = today_string()
            else:
                data["completed_at"] = None
        elif data.get("status") != "Completed" and data.get("completed_at"):
            # Defensive: a completed_at without the Completed status is invalid.
            data["completed_at"] = None

        updated = Task.from_dict(data)
        new_tasks = [updated if item.id == task.id else item for item in self._tasks]
        self._commit(new_tasks)
        logger.info("Updated task %s", updated.id)
        return updated

    def complete_task(self, task_id: str, actual_minutes: Optional[int] = None) -> Task:
        task = self.get(task_id)
        if task.status == "Completed":
            raise TaskFlowError(f"Task {task.id} is already completed.")
        minutes = actual_minutes
        if minutes is None:
            minutes = task.actual_minutes or task.estimated_minutes
        return self.update_task(
            task.id,
            status="Completed",
            completed_at=today_string(),
            actual_minutes=minutes,
        )

    # -- Delete -------------------------------------------------------------
    def delete_task(self, task_id: str) -> Task:
        task = self.get(task_id)
        remaining = [item for item in self._tasks if item.id != task.id]
        self._commit(remaining)
        logger.info("Deleted task %s", task.id)
        return task

    # -- Search / filter / sort --------------------------------------------
    def search(self, query: str) -> list[Task]:
        return [task for task in self._tasks if task.matches(query)]

    def filter_tasks(
        self,
        category: Optional[str | Iterable[str]] = None,
        priority: Optional[str | Iterable[str]] = None,
        status: Optional[str | Iterable[str]] = None,
        overdue_only: bool = False,
        due_within_days: Optional[int] = None,
        include_terminal: bool = True,
    ) -> list[Task]:
        categories = self._canonical_set(category, config.CATEGORIES, "category")
        priorities = self._canonical_set(priority, config.PRIORITIES, "priority")
        statuses = self._canonical_set(status, config.STATUSES, "status")
        today = self._today()

        results: list[Task] = []
        for task in self._tasks:
            if not include_terminal and task.is_terminal:
                continue
            if categories and task.category not in categories:
                continue
            if priorities and task.priority not in priorities:
                continue
            if statuses and task.status not in statuses:
                continue
            if overdue_only and not task.is_overdue(today):
                continue
            if due_within_days is not None:
                days = task.days_until_due(today)
                if not (0 <= days <= due_within_days):
                    continue
            results.append(task)
        return results

    @staticmethod
    def _canonical_set(
        value: Optional[str | Iterable[str]], allowed: Iterable[str], field: str
    ) -> set[str]:
        if value is None:
            return set()
        values = [value] if isinstance(value, str) else list(value)
        return {canonical_value(item, allowed, field) for item in values}

    def sort_tasks(self, tasks: Iterable[Task], key: str = "priority") -> list[Task]:
        items = list(tasks)
        today = self._today()
        if key == "priority":
            return sorted(items, key=lambda t: (-t.effective_score(today), t.due_on, t.title.lower()))
        if key == "due":
            return sorted(items, key=lambda t: (t.due_on, -t.effective_score(today)))
        if key == "created":
            return sorted(items, key=lambda t: (t.created_on, t.id), reverse=True)
        if key == "title":
            return sorted(items, key=lambda t: t.title.lower())
        if key == "category":
            return sorted(items, key=lambda t: (t.category, t.due_on))
        if key == "status":
            return sorted(items, key=lambda t: (STATUS_SORT_ORDER.get(t.status, 99), t.due_on))
        raise ValidationError("sort", "key must be one of: priority, due, created, title, category, status.")

    # -- Views --------------------------------------------------------------
    def focus_today(self, limit: int = 5) -> list[Task]:
        """The highest-urgency open tasks, using the documented priority rules."""
        active = [task for task in self._tasks if not task.is_terminal]
        ranked = self.sort_tasks(active, key="priority")
        return ranked[: max(0, limit)]

    def counts_by_status(self) -> dict[str, int]:
        counts = {status: 0 for status in config.STATUSES}
        for task in self._tasks:
            counts[task.status] += 1
        return counts

    def export(self, path: Optional[Path | str] = None) -> Path:
        return self.repository.export_csv(self._tasks, path)
