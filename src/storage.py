"""File-based persistence: atomic JSON storage, backups and CSV export."""

from __future__ import annotations

import csv
import json
import logging
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from . import config
from .exceptions import StorageError, ValidationError
from .models import Task

logger = logging.getLogger(__name__)

CSV_COLUMNS = [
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


class TaskRepository:
    """Read and write tasks as an atomic, versioned JSON document.

    Design goals
    ------------
    * The JSON file is the single source of truth; CSV is a derived export.
    * Writes go to a temporary file first and then replace the original, so a
      crash cannot leave a half-written data file.
    * Every overwrite keeps a timestamped backup; a corrupt file is restored
      automatically from the newest readable backup.
    """

    def __init__(
        self,
        path: Optional[Path | str] = None,
        backup_dir: Optional[Path | str] = None,
        csv_path: Optional[Path | str] = None,
        max_backups: int = 10,
    ) -> None:
        self.path = Path(path) if path else config.TASKS_FILE
        self.backup_dir = Path(backup_dir) if backup_dir else config.BACKUP_DIR
        self.csv_path = Path(csv_path) if csv_path else self.path.with_suffix(".csv")
        self.max_backups = max_backups
        self.last_recovery: Optional[str] = None

    # -- reading ------------------------------------------------------------
    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> list[Task]:
        """Return all tasks, recovering from the newest backup if needed."""
        self.last_recovery = None
        if not self.path.exists():
            return []

        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Could not read {self.path}: {exc}") from exc

        try:
            payload = json.loads(text)
        except (json.JSONDecodeError, ValueError) as exc:
            return self._recover(f"invalid JSON ({exc.msg if hasattr(exc, 'msg') else exc})")

        return self._parse_payload(payload, source=self.path)

    def _parse_payload(self, payload: object, source: Path) -> list[Task]:
        if isinstance(payload, list):
            records = payload  # legacy flat list
            version = 1
        elif isinstance(payload, dict):
            version = payload.get("schema_version", 1)
            records = payload.get("tasks", [])
            if not isinstance(records, list):
                if source == self.path:
                    return self._recover("'tasks' is not a list")
                raise StorageError(f"{source.name}: 'tasks' must be a list.")
        else:
            if source == self.path:
                return self._recover("top-level value is not a JSON object")
            raise StorageError(f"{source.name}: expected a JSON object or list.")

        if not isinstance(version, int) or version < 1:
            raise StorageError(f"{source.name}: unsupported schema version {version!r}.")
        if version > config.SCHEMA_VERSION:
            raise StorageError(
                f"{source.name}: schema version {version} is newer than this application "
                f"(supports {config.SCHEMA_VERSION}). Please update TaskFlow."
            )

        tasks: list[Task] = []
        for index, record in enumerate(records, start=1):
            try:
                tasks.append(Task.from_dict(record))
            except ValidationError as exc:
                label = record.get("id") if isinstance(record, dict) else None
                label = label or f"row {index}"
                raise StorageError(f"{source.name}: invalid task {label} -> {exc}") from exc
        return tasks

    def _recover(self, reason: str) -> list[Task]:
        """Restore the newest readable backup and report what happened."""
        backups = self.list_backups()
        if not backups:
            raise StorageError(
                f"{self.path.name} is unreadable ({reason}) and no backup exists. "
                "Fix the file or run 'python scripts/generate_seed.py --reset'."
            )

        for backup in backups:
            try:
                payload = json.loads(backup.read_text(encoding="utf-8"))
                tasks = self._parse_payload(payload, source=backup)
            except (OSError, json.JSONDecodeError, ValueError, StorageError) as exc:
                logger.warning("Skipping unreadable backup %s: %s", backup.name, exc)
                continue

            try:
                shutil.copy2(backup, self.path)
            except OSError as exc:
                raise StorageError(
                    f"Recovered data from {backup.name} but could not restore {self.path.name}: {exc}"
                ) from exc

            self.last_recovery = f"{self.path.name} was corrupt ({reason}); restored {backup.name}."
            logger.warning(self.last_recovery)
            return tasks

        raise StorageError(
            f"{self.path.name} is unreadable ({reason}) and every backup failed validation."
        )

    def list_backups(self) -> list[Path]:
        """Newest backup first."""
        if not self.backup_dir.exists():
            return []
        backups = [p for p in self.backup_dir.glob(f"{self.path.stem}_*.json") if p.is_file()]
        return sorted(backups, key=lambda p: p.stat().st_mtime, reverse=True)

    # -- writing ------------------------------------------------------------
    def save(self, tasks: Iterable[Task]) -> None:
        """Atomically persist *tasks* and refresh the CSV export."""
        task_list = list(tasks)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        if self.path.exists() and self.path.stat().st_size > 0:
            self._create_backup()

        payload = {
            "schema_version": config.SCHEMA_VERSION,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "task_count": len(task_list),
            "tasks": [task.to_dict() for task in task_list],
        }

        temp_path: Optional[Path] = None
        try:
            fd, temp_name = tempfile.mkstemp(
                dir=str(self.path.parent), prefix=f".{self.path.stem}_", suffix=".tmp"
            )
            temp_path = Path(temp_name)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self.path)
        except OSError as exc:
            raise StorageError(f"Could not save tasks to {self.path}: {exc}") from exc
        finally:
            if temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass

        try:
            self.export_csv(task_list)
        except (OSError, StorageError) as exc:
            # CSV is a convenience export: never lose the JSON write over it.
            logger.warning("Could not export CSV: %s", exc)

    def _create_backup(self) -> None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        target = self.backup_dir / f"{self.path.stem}_{stamp}.json"
        try:
            shutil.copy2(self.path, target)
        except OSError as exc:
            logger.warning("Could not create backup before save: %s", exc)
            return
        self._prune_backups()

    def _prune_backups(self) -> None:
        backups = self.list_backups()
        for old in backups[self.max_backups :]:
            try:
                old.unlink()
            except OSError:
                pass

    # -- CSV ---------------------------------------------------------------
    def export_csv(self, tasks: Iterable[Task], path: Optional[Path | str] = None) -> Path:
        target = Path(path) if path else self.csv_path
        target.parent.mkdir(parents=True, exist_ok=True)
        task_list = list(tasks)

        try:
            with target.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                for task in task_list:
                    record = task.to_dict()
                    record["tags"] = "; ".join(task.tags)
                    writer.writerow({column: record.get(column, "") for column in CSV_COLUMNS})
        except OSError as exc:
            raise StorageError(f"Could not export CSV to {target}: {exc}") from exc

        completed = [task for task in task_list if task.completed_at]
        completed_path = target.with_name(f"{target.stem}_completed{target.suffix}")
        try:
            with completed_path.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                for task in sorted(completed, key=lambda item: item.completed_at or ""):
                    record = task.to_dict()
                    record["tags"] = "; ".join(task.tags)
                    writer.writerow({column: record.get(column, "") for column in CSV_COLUMNS})
        except OSError as exc:
            raise StorageError(f"Could not export completed log to {completed_path}: {exc}") from exc

        return target

    # -- bootstrap ---------------------------------------------------------
    def bootstrap_from_seed(self, seed_path: Optional[Path | str] = None) -> list[Task]:
        """Populate the main file from the bundled sample data when it is absent."""
        if self.path.exists():
            return self.load()
        seed = Path(seed_path) if seed_path else config.SEED_FILE
        if not seed.exists():
            return []
        try:
            payload = json.loads(seed.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read seed data {seed}: {exc}") from exc
        tasks = self._parse_payload(payload, source=seed)
        self.save(tasks)
        logger.info("Bootstrapped %s tasks from %s", len(tasks), seed.name)
        return tasks
