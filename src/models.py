"""Task domain model with validation and derived productivity fields."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Iterable, Optional

from .config import (
    CATEGORIES,
    DATE_FORMAT,
    MAX_DESCRIPTION_LENGTH,
    MAX_MINUTES,
    MAX_NOTES_LENGTH,
    MAX_TAG_LENGTH,
    MAX_TAGS,
    MAX_TITLE_LENGTH,
    PRIORITIES,
    PRIORITY_BY_WEIGHT,
    PRIORITY_WEIGHTS,
    STATUSES,
    TERMINAL_STATUSES,
)
from .exceptions import ValidationError


def today_string() -> str:
    """Return today's date in the canonical storage format."""
    return date.today().strftime(DATE_FORMAT)


def parse_date(value: Any, field_name: str) -> date:
    """Parse an ISO date (or :class:`datetime.date`) with a friendly error."""
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if text:
            try:
                return date.fromisoformat(text)
            except ValueError:
                pass
    raise ValidationError(field_name, f"expected a date in YYYY-MM-DD format, got {value!r}.")


def canonical_value(value: Any, allowed: Iterable[str], field_name: str) -> str:
    """Case-insensitively map *value* onto one of the allowed domain values."""
    allowed = tuple(allowed)
    if isinstance(value, str):
        needle = value.strip().lower()
        for option in allowed:
            if option.lower() == needle:
                return option
    options = ", ".join(allowed)
    raise ValidationError(field_name, f"must be one of: {options}. Got {value!r}.")


def _normalise_minutes(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or value is None:
        raise ValidationError(field_name, "must be a whole number of minutes.")
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        raise ValidationError(field_name, f"must be a whole number of minutes. Got {value!r}.") from None
    if isinstance(value, float) and not value.is_integer():
        raise ValidationError(field_name, "must be a whole number of minutes.")
    if minutes < 0:
        raise ValidationError(field_name, "cannot be negative.")
    if minutes > MAX_MINUTES:
        raise ValidationError(field_name, f"cannot exceed {MAX_MINUTES} minutes (24 hours).")
    return minutes


def _normalise_tags(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw = [part for part in value.replace(";", ",").split(",")]
    elif isinstance(value, (list, tuple, set)):
        raw = list(value)
    else:
        raise ValidationError("tags", "must be a list of short labels or a comma-separated string.")

    tags: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str):
            raise ValidationError("tags", "every tag must be text.")
        tag = item.strip()
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            raise ValidationError("tags", f"each tag must be at most {MAX_TAG_LENGTH} characters.")
        key = tag.lower()
        if key in seen:
            continue
        seen.add(key)
        tags.append(tag)
    if len(tags) > MAX_TAGS:
        raise ValidationError("tags", f"at most {MAX_TAGS} tags are allowed.")
    return tags


def _normalise_text(value: Any, field_name: str, max_length: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(field_name, "must be text.")
    text = value.strip()
    if len(text) > max_length:
        raise ValidationError(field_name, f"must be at most {max_length} characters.")
    return text


@dataclass
class Task:
    """A single trackable task.

    Dates are stored as ISO strings (``YYYY-MM-DD``) which keeps the JSON file
    human-readable and CSV exports spreadsheet-friendly.
    """

    title: str
    category: str = "Study"
    priority: str = "Medium"
    status: str = "Pending"
    due_date: Optional[str] = None
    id: str = ""
    description: str = ""
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    estimated_minutes: int = 30
    actual_minutes: int = 0
    tags: list[str] = field(default_factory=list)
    notes: str = ""

    # -- validation ---------------------------------------------------------
    def __post_init__(self) -> None:
        if not isinstance(self.title, str):
            raise ValidationError("title", "must be text.")
        self.title = self.title.strip()
        if not self.title:
            raise ValidationError("title", "cannot be empty.")
        if len(self.title) > MAX_TITLE_LENGTH:
            raise ValidationError(
                "title", f"must be at most {MAX_TITLE_LENGTH} characters (got {len(self.title)})."
            )

        self.description = _normalise_text(self.description, "description", MAX_DESCRIPTION_LENGTH)
        self.notes = _normalise_text(self.notes, "notes", MAX_NOTES_LENGTH)
        self.category = canonical_value(self.category, CATEGORIES, "category")
        self.priority = canonical_value(self.priority, PRIORITIES, "priority")
        self.status = canonical_value(self.status, STATUSES, "status")
        self.tags = _normalise_tags(self.tags)

        self.estimated_minutes = _normalise_minutes(self.estimated_minutes, "estimated_minutes")
        self.actual_minutes = _normalise_minutes(self.actual_minutes, "actual_minutes")

        if self.id is None:
            self.id = ""
        if not isinstance(self.id, str):
            raise ValidationError("id", "must be text.")
        self.id = self.id.strip().upper()
        if self.id and not (self.id.startswith("T-") and self.id[2:].isdigit()):
            raise ValidationError("id", "must look like T-0001 (letter T, dash, digits).")

        created = parse_date(self.created_at or today_string(), "created_at")
        self.created_at = created.strftime(DATE_FORMAT)

        if self.due_date is None:
            self.due_date = (created + timedelta(days=7)).strftime(DATE_FORMAT)
        due = parse_date(self.due_date, "due_date")
        self.due_date = due.strftime(DATE_FORMAT)
        if due < created:
            raise ValidationError("due_date", "cannot be earlier than the creation date.")

        if self.completed_at is not None and not str(self.completed_at).strip():
            self.completed_at = None
        if self.status == "Completed":
            if not self.completed_at:
                raise ValidationError("completed_at", "is required when the status is Completed.")
            completed = parse_date(self.completed_at, "completed_at")
            self.completed_at = completed.strftime(DATE_FORMAT)
            if completed < created:
                raise ValidationError("completed_at", "cannot be earlier than the creation date.")
        else:
            if self.completed_at:
                raise ValidationError(
                    "completed_at",
                    "should be empty unless the status is Completed (use the complete action).",
                )
            self.completed_at = None

    # -- derived fields -----------------------------------------------------
    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES

    @property
    def due_on(self) -> date:
        return date.fromisoformat(self.due_date)  # type: ignore[arg-type]

    @property
    def created_on(self) -> date:
        return date.fromisoformat(self.created_at)  # type: ignore[arg-type]

    def days_until_due(self, today: Optional[date] = None) -> int:
        reference = today or date.today()
        return (self.due_on - reference).days

    def is_overdue(self, today: Optional[date] = None) -> bool:
        return not self.is_terminal and self.days_until_due(today) < 0

    def effective_priority(self, today: Optional[date] = None) -> str:
        """Return the priority after applying due-date urgency rules.

        * overdue or due today -> Critical
        * due within two days -> one level higher (capped at Critical)
        * otherwise -> the priority chosen by the user
        """
        if self.is_terminal:
            return self.priority
        days = self.days_until_due(today)
        base = PRIORITY_WEIGHTS[self.priority]
        if days <= 0:
            return "Critical"
        bump = 1 if days <= 2 and self.priority != "Critical" else 0
        return PRIORITY_BY_WEIGHT[min(4, base + bump)]

    def effective_score(self, today: Optional[date] = None) -> int:
        return PRIORITY_WEIGHTS[self.effective_priority(today)]

    def cycle_days(self) -> Optional[int]:
        """Calendar days between creation and completion (``None`` if open)."""
        if not self.completed_at:
            return None
        return (date.fromisoformat(self.completed_at) - self.created_on).days

    def is_on_time(self) -> bool:
        return bool(self.completed_at) and date.fromisoformat(self.completed_at) <= self.due_on

    # -- serialisation ------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "created_at": self.created_at,
            "due_date": self.due_date,
            "completed_at": self.completed_at,
            "estimated_minutes": self.estimated_minutes,
            "actual_minutes": self.actual_minutes,
            "tags": list(self.tags),
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Task":
        if not isinstance(data, dict):
            raise ValidationError("record", "each task must be a JSON object.")
        if "title" not in data:
            raise ValidationError("title", "is required for every task.")
        fields = {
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
        }
        kwargs = {key: data[key] for key in fields if key in data}
        return cls(**kwargs)

    def matches(self, query: str) -> bool:
        """Case-insensitive search across all human-readable fields."""
        needle = query.strip().lower()
        if not needle:
            return True
        haystack = " ".join(
            [
                self.id,
                self.title,
                self.description,
                self.category,
                self.priority,
                self.status,
                " ".join(self.tags),
                self.notes,
            ]
        ).lower()
        return needle in haystack
