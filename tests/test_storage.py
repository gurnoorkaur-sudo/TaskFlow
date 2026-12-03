"""Tests for atomic JSON persistence, backups and CSV export."""

from __future__ import annotations

import csv
import json

import pytest

from src.exceptions import StorageError
from src.storage import TaskRepository


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_load_missing_file_is_empty(repo):
    assert repo.load() == []


def test_save_and_load_roundtrip(repo, make_task):
    tasks = [
        make_task(id="T-0001", title="First", tags=["a", "b"]),
        make_task(id="T-0002", title="Second", priority="High"),
    ]
    repo.save(tasks)
    loaded = repo.load()
    assert [task.title for task in loaded] == ["First", "Second"]
    assert loaded[0].tags == ["a", "b"]
    assert loaded[1].priority == "High"


def test_saved_json_is_versioned(repo, make_task):
    repo.save([make_task()])
    payload = json.loads(repo.path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["task_count"] == 1
    assert payload["tasks"][0]["id"] == "T-0001"


def test_csv_export_includes_all_and_completed_only(repo, make_task):
    tasks = [
        make_task(id="T-0001", title="Open", tags=["college"]),
        make_task(
            id="T-0002",
            title="Done",
            status="Completed",
            completed_at="2026-11-05",
            actual_minutes=40,
        ),
    ]
    repo.save(tasks)
    rows = read_csv(repo.csv_path)
    assert len(rows) == 2
    assert rows[0]["tags"] == "college"
    completed_rows = read_csv(repo.csv_path.with_name("tasks_completed.csv"))
    assert len(completed_rows) == 1
    assert completed_rows[0]["title"] == "Done"


def test_atomic_save_leaves_no_temp_files(repo, make_task):
    repo.save([make_task()])
    assert list(repo.path.parent.glob("*.tmp")) == []


def test_backup_created_on_overwrite(repo, make_task):
    repo.save([make_task(title="Version one")])
    repo.save([make_task(title="Version two")])
    backups = repo.list_backups()
    assert len(backups) == 1
    payload = json.loads(backups[0].read_text(encoding="utf-8"))
    assert payload["tasks"][0]["title"] == "Version one"


def test_corrupt_json_recovers_newest_backup(repo, make_task):
    first = make_task(title="First")
    repo.save([first])
    repo.save([first, make_task(id="T-0002", title="Second")])
    repo.path.write_text("{ this is not json", encoding="utf-8")

    recovered = repo.load()
    assert [task.title for task in recovered] == ["First"]
    assert repo.last_recovery is not None
    # The corrupt file must be replaced with a valid document.
    assert json.loads(repo.path.read_text(encoding="utf-8"))["tasks"][0]["title"] == "First"


def test_corrupt_json_without_backup_raises(repo):
    repo.path.parent.mkdir(parents=True, exist_ok=True)
    repo.path.write_text("not json at all", encoding="utf-8")
    with pytest.raises(StorageError, match="no backup"):
        repo.load()


def test_newer_schema_version_is_rejected(repo):
    repo.path.parent.mkdir(parents=True, exist_ok=True)
    repo.path.write_text(json.dumps({"schema_version": 99, "tasks": []}), encoding="utf-8")
    with pytest.raises(StorageError, match="newer"):
        repo.load()


def test_invalid_record_is_rejected(repo):
    repo.path.parent.mkdir(parents=True, exist_ok=True)
    repo.path.write_text(
        json.dumps({"schema_version": 1, "tasks": [{"id": "T-0001", "title": ""}]}),
        encoding="utf-8",
    )
    with pytest.raises(StorageError, match="invalid task"):
        repo.load()


def test_legacy_flat_list_is_supported(repo, make_task):
    repo.path.parent.mkdir(parents=True, exist_ok=True)
    repo.path.write_text(json.dumps([make_task().to_dict()]), encoding="utf-8")
    loaded = repo.load()
    assert len(loaded) == 1


def test_bootstrap_from_seed(repo, make_task, tmp_path):
    seed = tmp_path / "seed.json"
    payload = {
        "schema_version": 1,
        "tasks": [
            make_task(id="T-0001", title="Seeded one").to_dict(),
            make_task(id="T-0002", title="Seeded two").to_dict(),
        ],
    }
    seed.write_text(json.dumps(payload), encoding="utf-8")
    tasks = repo.bootstrap_from_seed(seed)
    assert len(tasks) == 2
    assert repo.path.exists()
    assert len(repo.load()) == 2


def test_backup_pruning(tmp_path):
    repository = TaskRepository(
        path=tmp_path / "tasks.json",
        backup_dir=tmp_path / "backups",
        csv_path=tmp_path / "tasks.csv",
        max_backups=2,
    )
    from src.models import Task

    for index in range(1, 6):
        task = Task(id=f"T-{index:04d}", title=f"Task {index}", created_at="2026-11-01", due_date="2026-11-10")
        repository.save([task])
    assert len(repository.list_backups()) <= 2


def test_save_failure_does_not_leave_partial_json(repo, make_task, monkeypatch):
    repo.save([make_task()])
    original = repo.path.read_text(encoding="utf-8")

    def explode(*args, **kwargs):
        raise StorageError("simulated disk failure")

    monkeypatch.setattr(repo, "export_csv", explode)
    # CSV errors are swallowed by design; JSON must still be written.
    repo.save([make_task(title="Changed")])
    assert "Changed" in repo.path.read_text(encoding="utf-8")
    assert original != repo.path.read_text(encoding="utf-8")
