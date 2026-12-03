"""Custom exception hierarchy used across TaskFlow.

Keeping domain errors separate from generic ``ValueError``/``OSError`` lets the
CLI and the dashboard show friendly messages instead of tracebacks.
"""

from __future__ import annotations


class TaskFlowError(Exception):
    """Base class for every expected, user-facing application error."""


class ValidationError(TaskFlowError):
    """Raised when a task field fails validation."""

    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")


class TaskNotFoundError(TaskFlowError):
    """Raised when a task id does not exist in the repository."""

    def __init__(self, task_id: str):
        self.task_id = task_id
        super().__init__(f"No task found with id '{task_id}'.")


class StorageError(TaskFlowError):
    """Raised when the JSON/CSV layer cannot read or write data safely."""


class DuplicateTaskError(TaskFlowError):
    """Reserved for callers that enforce unique titles."""
