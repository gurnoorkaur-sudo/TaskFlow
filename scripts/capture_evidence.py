"""Generate reproducible terminal transcripts for the capstone submission.

Every session runs against a temporary copy of the demo data, so capturing
evidence never mutates ``data/tasks.json``. Charts and report exports still go
to the real ``artifacts/`` folders so the screenshots and figures stay in sync
with the sample data.
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.cli import Application  # noqa: E402
from src.manager import TaskManager  # noqa: E402
from src.models import Task  # noqa: E402
from src.storage import TaskRepository  # noqa: E402


class ScriptedInput:
    def __init__(self, answers: list[str]):
        self.answers = list(answers)
        self.index = 0

    def __call__(self, prompt: str) -> str:
        if self.index >= len(self.answers):
            raise EOFError
        value = self.answers[self.index]
        self.index += 1
        return value


def load_demo_tasks() -> list[Task]:
    payload = json.loads(config.TASKS_FILE.read_text(encoding="utf-8"))
    return [Task.from_dict(record) for record in payload["tasks"]]


def run_session(answers: list[str]) -> str:
    demo = load_demo_tasks()
    with tempfile.TemporaryDirectory(prefix="taskflow_trace_") as folder:
        base = Path(folder)
        repository = TaskRepository(
            path=base / "tasks.json",
            backup_dir=base / "backups",
            csv_path=base / "tasks.csv",
        )
        repository.save(demo)
        manager = TaskManager(repository)
        lines: list[str] = []
        Application(
            manager,
            input_fn=ScriptedInput(answers),
            output_fn=lines.append,
        ).run()
        return "\n".join(lines)


def write_trace(filename: str, title: str, body: str) -> Path:
    config.TRACES_DIR.mkdir(parents=True, exist_ok=True)
    target = config.TRACES_DIR / filename
    content = (
        f"{title}\n"
        f"Captured: {date.today().isoformat()}\n"
        f"Command: python scripts/capture_evidence.py\n"
        f"Working data: temporary copy of data/tasks.json\n"
        f"{'=' * 72}\n\n"
        f"{body.rstrip()}\n"
    )
    target.write_text(content, encoding="utf-8")
    print(f"wrote {target.relative_to(config.BASE_DIR)}")
    return target


def storage_recovery_trace() -> str:
    demo = load_demo_tasks()[:2]
    lines: list[str] = []
    with tempfile.TemporaryDirectory(prefix="taskflow_recovery_") as folder:
        base = Path(folder)
        repository = TaskRepository(
            path=base / "tasks.json",
            backup_dir=base / "backups",
            csv_path=base / "tasks.csv",
        )
        repository.save([demo[0]])
        repository.save(demo)
        repository.path.write_text('{"schema_version": 1, "tasks": [ this is broken', encoding="utf-8")
        lines.append(f"Corrupted file: {repository.path.name}")
        lines.append("Calling repository.load() ...")
        recovered = repository.load()
        lines.append(f"Recovery message: {repository.last_recovery}")
        lines.append(f"Recovered tasks: {len(recovered)} -> {[task.title for task in recovered]}")
        lines.append(f"Backups available: {[backup.name for backup in repository.list_backups()]}")
        lines.append("File is valid JSON again: " + str(bool(json.loads(repository.path.read_text(encoding='utf-8')))))
    return "\n".join(lines)


def main() -> int:
    config.ensure_directories()

    write_trace(
        "01_menu_and_view.txt",
        "CLI evidence 1 - menu, task table and Focus Today",
        run_session(["2", "1", "9", "0"]),
    )
    write_trace(
        "02_add_update_complete.txt",
        "CLI evidence 2 - add, update and complete a task",
        run_session(
            [
                "1",
                "Prepare capstone demo",
                "Draft slides and rehearse the walkthrough",
                "Study",
                "High",
                (date.today() + timedelta(days=6)).isoformat(),
                "60",
                "capstone, demo",
                "Mention testing and charts",
                "6",
                "T-0061",
                "4",
                "Critical",
                "0",
                "7",
                "T-0061",
                "75",
                "2",
                "1",
                "0",
            ]
        ),
    )
    write_trace(
        "03_search_filter.txt",
        "CLI evidence 3 - search and filter",
        run_session(["3", "python", "4", "", "", "Completed", "", "", "0"]),
    )
    write_trace(
        "04_analytics.txt",
        "CLI evidence 4 - productivity analysis",
        run_session(["10", "0"]),
    )
    write_trace(
        "05_charts.txt",
        "CLI evidence 5 - chart generation",
        run_session(["11", "0"]),
    )
    write_trace(
        "06_error_handling.txt",
        "CLI evidence 6 - invalid, missing and boundary inputs handled gracefully",
        run_session(
            [
                "99",
                "5",
                "T-9999",
                "1",
                "",
                "1",
                "Error handling demo",
                "",
                "xyz",
                "Study",
                "",
                "bad-date",
                "2026-12-31",
                "abc",
                "30",
                "demo",
                "",
                "8",
                "T-9999",
                "0",
            ]
        ),
    )
    write_trace(
        "07_storage_recovery.txt",
        "Storage evidence - corrupt JSON restored from the newest backup",
        storage_recovery_trace(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
