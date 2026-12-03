"""Shared pytest fixtures for the TaskFlow suite."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.manager import TaskManager  # noqa: E402
from src.models import Task  # noqa: E402
from src.storage import TaskRepository  # noqa: E402

FIXED_TODAY = date(2026, 12, 2)


@pytest.fixture
def today() -> date:
    return FIXED_TODAY


@pytest.fixture
def repo(tmp_path: Path) -> TaskRepository:
    return TaskRepository(
        path=tmp_path / "tasks.json",
        backup_dir=tmp_path / "backups",
        csv_path=tmp_path / "tasks.csv",
    )


@pytest.fixture
def manager(repo: TaskRepository, today: date) -> TaskManager:
    return TaskManager(repo, today_provider=lambda: today)


@pytest.fixture
def make_task():
    """Build a valid task, overriding only the fields a test cares about."""

    def factory(**overrides) -> Task:
        data = {
            "id": "T-0001",
            "title": "Sample task",
            "category": "Study",
            "priority": "Medium",
            "status": "Pending",
            "created_at": "2026-11-01",
            "due_date": "2026-11-10",
            "estimated_minutes": 30,
        }
        data.update(overrides)
        return Task(**data)

    return factory
