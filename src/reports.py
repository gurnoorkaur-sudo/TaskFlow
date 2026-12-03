"""Text and Markdown rendering shared by the CLI, dashboard and report."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

from .analytics import ProductivityReport, format_minutes, summary_table
from .models import Task


def truncate(text: object, width: int) -> str:
    value = str(text)
    if width <= 0:
        return ""
    return value if len(value) <= width else value[: max(0, width - 3)] + "..."


def format_table(headers: Sequence[str], rows: Iterable[Sequence[object]], widths: Sequence[int]) -> str:
    """Render a plain ASCII table (safe for terminals, logs and text traces)."""
    header_cells = [truncate(header, width).ljust(width) for header, width in zip(headers, widths)]
    lines = [" | ".join(header_cells), "-+-".join("-" * width for width in widths)]
    for row in rows:
        cells = [truncate(value, width).ljust(width) for value, width in zip(row, widths)]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


TASK_HEADERS = ("ID", "Title", "Category", "Priority", "Status", "Due", "Est", "Tags")
TASK_WIDTHS = (7, 34, 10, 10, 12, 11, 6, 16)


def task_rows(tasks: Iterable[Task]) -> list[tuple[object, ...]]:
    return [
        (
            task.id,
            task.title,
            task.category,
            f"{task.priority}*" if task.effective_priority() != task.priority else task.priority,
            task.status,
            task.due_date,
            f"{task.estimated_minutes}m",
            ", ".join(task.tags) if task.tags else "-",
        )
        for task in tasks
    ]


def task_table(tasks: Iterable[Task], headers: Sequence[str] = TASK_HEADERS) -> str:
    task_list = list(tasks)
    if not task_list:
        return "No tasks to display."
    return format_table(headers, task_rows(task_list), TASK_WIDTHS)


def detail_block(task: Task) -> str:
    lines = [
        f"Task {task.id}: {task.title}",
        f"  Category : {task.category}",
        f"  Priority : {task.priority} (effective: {task.effective_priority()})",
        f"  Status   : {task.status}",
        f"  Created  : {task.created_at}",
        f"  Due      : {task.due_date}",
        f"  Completed: {task.completed_at or '-'}",
        f"  Effort   : planned {format_minutes(task.estimated_minutes)}, actual {format_minutes(task.actual_minutes)}",
        f"  Tags     : {', '.join(task.tags) if task.tags else '-'}",
    ]
    if task.description:
        lines.append(f"  Details  : {task.description}")
    if task.notes:
        lines.append(f"  Notes    : {task.notes}")
    return "\n".join(lines)


def summary_markdown(report: ProductivityReport) -> str:
    """A self-contained Markdown analysis section."""
    lines = [
        f"## Productivity snapshot ({report.generated_on.isoformat()})",
        "",
        "| Metric | Value |",
        "| --- | --- |",
    ]
    lines += [f"| {label} | {value} |" for label, value in summary_table(report)]
    lines += ["", "### Key insights", ""]
    lines += [f"- {insight}" for insight in report.insights]

    if not report.by_category.empty:
        lines += [
            "",
            "### Category breakdown",
            "",
            "| Category | Total | Completed | Active | Overdue | Completion rate | Planned | Logged |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for _, row in report.by_category.iterrows():
            lines.append(
                f"| {row['category']} | {int(row['total'])} | {int(row['completed'])} | "
                f"{int(row['active'])} | {int(row['overdue'])} | {row['completion_rate']:.1f}% | "
                f"{format_minutes(row['estimated_minutes'])} | {format_minutes(row['actual_minutes'])} |"
            )

    if not report.by_priority.empty:
        lines += [
            "",
            "### Priority breakdown",
            "",
            "| Priority | Total | Completed | Completion rate |",
            "| --- | ---: | ---: | ---: |",
        ]
        for _, row in report.by_priority.iterrows():
            lines.append(
                f"| {row['priority']} | {int(row['total'])} | {int(row['completed'])} | "
                f"{row['completion_rate']:.1f}% |"
            )

    if not report.weekly.empty and report.weekly["completed"].sum() > 0:
        lines += [
            "",
            "### Weekly completion trend",
            "",
            "| Week starting | Completed | 4-week average |",
            "| --- | ---: | ---: |",
        ]
        for _, row in report.weekly.iterrows():
            lines.append(
                f"| {row['week_start'].date().isoformat()} | {int(row['completed'])} | "
                f"{row['moving_avg']:.1f} |"
            )

    return "\n".join(lines) + "\n"


def export_summary_markdown(report: ProductivityReport, path: Path | str) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(summary_markdown(report), encoding="utf-8")
    return target
