"""Generate reproducible, realistic sample data for TaskFlow.

Usage
-----
    python scripts/generate_seed.py            # write data/seed_tasks.json
    python scripts/generate_seed.py --reset    # also overwrite data/tasks.json

The generator is deterministic (fixed random seed) and dates are relative to
the day it is run, so the trend charts always look current.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402
from src.models import Task  # noqa: E402
from src.storage import TaskRepository  # noqa: E402

RANDOM_SEED = 20261202

# (title, category, estimated minutes, tags)
TASKS: list[tuple[str, str, int, list[str]]] = [
    ("Finish DBMS normalization assignment", "Study", 90, ["deadline", "college"]),
    ("Revise Python decorators and generators", "Study", 60, ["python", "revision"]),
    ("Complete statistics problem set 4", "Study", 75, ["maths", "deadline"]),
    ("Read Operating Systems chapter 6", "Study", 50, ["reading", "college"]),
    ("Prepare data structures viva notes", "Study", 80, ["exam", "notes"]),
    ("Submit machine learning lab report", "Study", 120, ["deadline", "ml"]),
    ("Practice SQL joins on sample database", "Study", 45, ["sql", "practice"]),
    ("Review discrete mathematics proofs", "Study", 55, ["maths", "revision"]),
    ("Build capstone project outline", "Study", 70, ["capstone", "planning"]),
    ("Watch linear algebra lecture recording", "Study", 40, ["lecture", "maths"]),
    ("Create flashcards for computer networks", "Study", 35, ["revision", "notes"]),
    ("Solve previous-year Java paper", "Study", 90, ["exam", "java"]),
    ("Update internship portfolio", "Study", 60, ["career", "writing"]),
    ("Debug the productivity capstone CLI", "Study", 100, ["capstone", "python"]),
    ("Write unit tests for the task manager", "Study", 85, ["testing", "python"]),
    ("Practise pandas groupby exercises", "Study", 50, ["pandas", "practice"]),
    ("Summarise research paper on productivity", "Study", 45, ["reading", "research"]),
    ("Attend Python workshop", "Study", 120, ["workshop", "python"]),
    ("Draft weekly project status email", "Work", 20, ["email", "weekly"]),
    ("Prepare slides for client review", "Work", 90, ["slides", "client"]),
    ("Update sprint board and estimates", "Work", 30, ["planning", "agile"]),
    ("Attend product sync meeting", "Work", 45, ["meeting", "team"]),
    ("Review pull request for login module", "Work", 40, ["review", "code"]),
    ("Fix responsive layout bug on dashboard", "Work", 75, ["bug", "frontend"]),
    ("Write documentation for API endpoints", "Work", 60, ["docs", "api"]),
    ("Plan next sprint backlog", "Work", 50, ["planning", "agile"]),
    ("Respond to recruiter follow-up email", "Work", 15, ["email", "career"]),
    ("Record demo video for capstone", "Work", 60, ["capstone", "demo"]),
    ("Update resume with new projects", "Work", 45, ["career", "writing"]),
    ("Book dentist appointment", "Personal", 10, ["health", "errand"]),
    ("Call parents and catch up", "Personal", 30, ["family"]),
    ("Plan weekend trip itinerary", "Personal", 40, ["travel", "planning"]),
    ("Organize photo backups", "Personal", 45, ["digital", "organise"]),
    ("Renew library membership", "Personal", 15, ["errand"]),
    ("Write journal reflection for the week", "Personal", 25, ["reflection", "journal"]),
    ("Buy birthday gift for friend", "Personal", 40, ["shopping", "friend"]),
    ("Sort old clothes for donation", "Personal", 50, ["declutter"]),
    ("Renew gym membership", "Personal", 15, ["fitness", "errand"]),
    ("Clean email inbox", "Personal", 35, ["digital", "declutter"]),
    ("Buy stationery for exams", "Personal", 25, ["shopping", "college"]),
    ("Morning run - 5 km", "Health", 35, ["fitness", "cardio"]),
    ("Gym strength session", "Health", 60, ["fitness", "strength"]),
    ("Meal prep for three days", "Health", 75, ["nutrition", "cooking"]),
    ("Evening yoga and stretching", "Health", 30, ["fitness", "recovery"]),
    ("Track water intake for the day", "Health", 5, ["habit", "nutrition"]),
    ("Doctor check-up", "Health", 60, ["appointment", "health"]),
    ("Sleep before 11 pm for three nights", "Health", 0, ["habit", "sleep"]),
    ("Pay electricity bill", "Finance", 10, ["bill", "deadline"]),
    ("Review monthly budget", "Finance", 40, ["budget", "planning"]),
    ("Transfer savings to recurring deposit", "Finance", 15, ["savings", "banking"]),
    ("Compare student credit card offers", "Finance", 35, ["research", "banking"]),
    ("File reimbursement claim", "Finance", 25, ["claim", "deadline"]),
    ("Track daily expenses", "Finance", 10, ["habit", "budget"]),
    ("Deep clean study desk", "Chores", 45, ["cleaning", "desk"]),
    ("Laundry and fold clothes", "Chores", 50, ["laundry", "home"]),
    ("Grocery run for the week", "Chores", 60, ["shopping", "home"]),
    ("Water the balcony plants", "Chores", 15, ["plants", "home"]),
    ("Fix squeaky door hinge", "Chores", 20, ["repair", "home"]),
    ("Backup laptop to external drive", "Chores", 30, ["digital", "backup"]),
    ("Take out recycling", "Chores", 10, ["cleaning", "home"]),
]

# Exactly 60 statuses: 36 completed, 8 pending, 6 in progress, 10 cancelled.
STATUS_PLAN = (
    ["Completed"] * 36 + ["Pending"] * 8 + ["In Progress"] * 6 + ["Cancelled"] * 10
)
assert len(TASKS) == len(STATUS_PLAN) == 60, f"expected 60 sample tasks, got {len(TASKS)}"


def build_tasks(today: date | None = None, seed: int = RANDOM_SEED) -> list[Task]:
    reference = today or date.today()
    rng = random.Random(seed)
    statuses = STATUS_PLAN[:]
    rng.shuffle(statuses)

    tasks: list[Task] = []
    for index, (title, category, estimate, tags) in enumerate(TASKS):
        status = statuses[index]
        created = reference - timedelta(days=rng.randint(3, 70))
        horizon = rng.randint(2, 15)
        due = created + timedelta(days=horizon)

        priority = rng.choices(
            config.PRIORITIES, weights=(10, 28, 42, 20), k=1
        )[0]

        completed_at = None
        actual = 0
        if status == "Completed":
            if rng.random() < 0.76:
                offset = rng.randint(0, max(0, horizon))
                completed = created + timedelta(days=offset)
            else:
                completed = due + timedelta(days=rng.randint(1, 4))
            if completed > reference:
                completed = reference
            if completed < created:
                completed = created
            completed_at = completed.isoformat()
            actual = max(5, round(estimate * rng.uniform(0.65, 1.6)))
        elif status == "Cancelled":
            due = created + timedelta(days=rng.randint(1, 20))
        elif status in ("Pending", "In Progress"):
            # Half of the open tasks are intentionally overdue so the
            # dashboard has realistic risk signals to show.
            if rng.random() < 0.45:
                due = reference - timedelta(days=rng.randint(1, 12))
            else:
                due = reference + timedelta(days=rng.randint(0, 13))

        task = Task(
            id=f"T-{index + 1:04d}",
            title=title,
            description=f"Work block for {title.lower()}.",
            category=category,
            priority=priority,
            status=status,
            created_at=created.isoformat(),
            due_date=due.isoformat(),
            completed_at=completed_at,
            estimated_minutes=estimate,
            actual_minutes=actual,
            tags=tags,
            notes="",
        )
        tasks.append(task)
    return tasks


def write_seed(
    seed_path: Path | None = None,
    tasks_path: Path | None = None,
    reset: bool = False,
) -> tuple[Path, Path | None]:
    config.ensure_directories()
    tasks = build_tasks()
    seed_target = Path(seed_path) if seed_path else config.SEED_FILE
    payload = {
        "schema_version": config.SCHEMA_VERSION,
        "generated_on": date.today().isoformat(),
        "task_count": len(tasks),
        "tasks": [task.to_dict() for task in tasks],
    }
    seed_target.parent.mkdir(parents=True, exist_ok=True)
    seed_target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    written: Path | None = None
    target = Path(tasks_path) if tasks_path else config.TASKS_FILE
    if reset or not target.exists():
        repository = TaskRepository(path=target)
        repository.save(tasks)
        written = target
    return seed_target, written


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate TaskFlow sample data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="overwrite data/tasks.json (existing user data is backed up first)",
    )
    args = parser.parse_args()

    seed_path, tasks_path = write_seed(reset=args.reset)
    print(f"Seed file: {seed_path} ({len(TASKS)} tasks)")
    if tasks_path:
        print(f"Live data: {tasks_path}")
    else:
        print("Live data already exists; use --reset to overwrite it.")
    completed = sum(1 for task in build_tasks() if task.status == "Completed")
    print(f"Status mix: {completed} completed, {len(TASKS) - completed} open or cancelled.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
