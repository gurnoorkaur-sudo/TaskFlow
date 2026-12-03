"""Central configuration for TaskFlow.

All paths are resolved relative to the project root so the application works
from any working directory. Domains values (categories, priorities, statuses)
live here so the CLI, dashboard, analytics and tests share one source of truth.
"""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ARTIFACT_DIR = BASE_DIR / "artifacts"
PLOTS_DIR = ARTIFACT_DIR / "plots"
REPORTS_DIR = ARTIFACT_DIR / "reports"
BACKUP_DIR = DATA_DIR / "backups"
DOCS_DIR = BASE_DIR / "docs"
TRACES_DIR = DOCS_DIR / "traces"
SCREENSHOTS_DIR = DOCS_DIR / "screenshots"

TASKS_FILE = DATA_DIR / "tasks.json"
TASKS_CSV = DATA_DIR / "tasks.csv"
SEED_FILE = DATA_DIR / "seed_tasks.json"
LOG_FILE = BASE_DIR / "logs" / "taskflow.log"

# ---------------------------------------------------------------------------
# Domain values
# ---------------------------------------------------------------------------
CATEGORIES = ("Study", "Work", "Personal", "Health", "Finance", "Chores")
PRIORITIES = ("Critical", "High", "Medium", "Low")
STATUSES = ("Pending", "In Progress", "Completed", "Cancelled")

TERMINAL_STATUSES = frozenset({"Completed", "Cancelled"})

PRIORITY_WEIGHTS = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
PRIORITY_BY_WEIGHT = {weight: name for name, weight in PRIORITY_WEIGHTS.items()}

STATUS_COLORS = {
    "Pending": "#5B8FF9",
    "In Progress": "#F6BD16",
    "Completed": "#2FC25B",
    "Cancelled": "#B6B6B6",
}

CATEGORY_COLORS = {
    "Study": "#5B8FF9",
    "Work": "#5AD8A6",
    "Personal": "#945FB9",
    "Health": "#F6BD16",
    "Finance": "#E8684A",
    "Chores": "#6DC8EC",
}

# ---------------------------------------------------------------------------
# Validation limits
# ---------------------------------------------------------------------------
SCHEMA_VERSION = 1
DATE_FORMAT = "%Y-%m-%d"
MAX_TITLE_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 500
MAX_NOTES_LENGTH = 1000
MAX_TAGS = 5
MAX_TAG_LENGTH = 20
MAX_MINUTES = 24 * 60  # a single task cannot be planned for more than 24 hours

APP_NAME = "TaskFlow"
APP_TAGLINE = "Integrated Task & Productivity Management System"
APP_VERSION = "1.0.0"


def ensure_directories() -> None:
    """Create every directory the application writes to (idempotent)."""
    for directory in (
        DATA_DIR,
        BACKUP_DIR,
        ARTIFACT_DIR,
        PLOTS_DIR,
        REPORTS_DIR,
        DOCS_DIR,
        TRACES_DIR,
        SCREENSHOTS_DIR,
        LOG_FILE.parent,
    ):
        directory.mkdir(parents=True, exist_ok=True)
