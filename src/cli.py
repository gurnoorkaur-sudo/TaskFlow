"""Menu-driven command-line interface for TaskFlow."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterable, Optional

from . import config
from .analytics import analyze, export_summary_csv, format_minutes, summary_table
from .charts import generate_all
from .exceptions import TaskFlowError, ValidationError
from .manager import TaskManager
from .models import Task, parse_date
from .reports import detail_block, export_summary_markdown, format_table, task_table
from .storage import TaskRepository

logger = logging.getLogger(__name__)

MENU = """
+------------------------------------------------------------------+
|  1. Add a task            7. Complete a task                     |
|  2. View tasks            8. Delete a task                       |
|  3. Search tasks          9. Focus today (top 5)                 |
|  4. Filter tasks         10. Productivity analysis               |
|  5. Task details         11. Generate charts                     |
|  6. Update a task        12. Export reports                      |
|                                                                  |
|  0. Exit                                                         |
+------------------------------------------------------------------+"""

SORT_OPTIONS = {
    "1": ("priority", "Priority / urgency"),
    "2": ("due", "Due date"),
    "3": ("created", "Newest first"),
    "4": ("title", "Title A-Z"),
    "5": ("category", "Category"),
    "6": ("status", "Status"),
}


class Application:
    """Interactive application, injectable for automated transcript tests."""

    def __init__(
        self,
        manager: Optional[TaskManager] = None,
        input_fn: Optional[Callable[[str], str]] = None,
        output_fn: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.manager = manager or TaskManager()
        self._input = input_fn or input
        self._output = output_fn or print
        self.running = True

    # -- I/O helpers --------------------------------------------------------
    def write(self, text: str = "") -> None:
        self._output(text)

    def ask(self, prompt: str) -> str:
        return self._input(prompt).strip()

    def ask_choice(
        self, prompt: str, options: Iterable[str], default: Optional[str] = None
    ) -> str:
        options = tuple(options)
        self.write("  options: " + " / ".join(options) + (f"  [default: {default}]" if default else ""))
        while True:
            raw = self.ask(prompt)
            if not raw and default is not None:
                return default
            if raw.isdigit() and 1 <= int(raw) <= len(options):
                return options[int(raw) - 1]
            for option in options:
                if option.lower() == raw.lower():
                    return option
            self.write(f"  [ERROR] '{raw}' is not a valid choice.")

    def ask_optional_choice(self, prompt: str, options: Iterable[str]) -> Optional[str]:
        options = tuple(options)
        raw = self.ask(prompt)
        if not raw:
            return None
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        for option in options:
            if option.lower() == raw.lower():
                return option
        self.write(f"  [ERROR] '{raw}' is not a valid choice; filter ignored.")
        return None

    def ask_date(self, prompt: str, default: Optional[str] = None) -> Optional[str]:
        while True:
            raw = self.ask(prompt)
            if not raw:
                return default
            try:
                return parse_date(raw, "date").isoformat()
            except ValidationError as exc:
                self.write(f"  [ERROR] {exc.message} Try again (e.g. 2026-12-31).")

    def ask_int(
        self, prompt: str, default: Optional[int] = None, minimum: int = 0, maximum: int = config.MAX_MINUTES
    ) -> int:
        while True:
            raw = self.ask(prompt)
            if not raw and default is not None:
                return default
            try:
                value = int(raw)
            except ValueError:
                self.write("  [ERROR] Please enter a whole number.")
                continue
            if not minimum <= value <= maximum:
                self.write(f"  [ERROR] Value must be between {minimum} and {maximum}.")
                continue
            return value

    def ask_yes_no(self, prompt: str, default: bool = False) -> bool:
        while True:
            raw = self.ask(prompt).lower()
            if not raw:
                return default
            if raw in ("y", "yes"):
                return True
            if raw in ("n", "no"):
                return False
            self.write("  [ERROR] Please answer y or n.")

    # -- lifecycle ----------------------------------------------------------
    def run(self) -> None:
        self.write("=" * 68)
        self.write(f" {config.APP_NAME} v{config.APP_VERSION} - {config.APP_TAGLINE}")
        self.write(f" Today: {date.today().isoformat()} | tasks on file: {len(self.manager.all())}")
        self.write("=" * 68)
        if self.manager.repository.last_recovery:
            self.write(f"  [RECOVERED] {self.manager.repository.last_recovery}")

        while self.running:
            self.write(MENU)
            try:
                choice = self.ask("Select an option: ")
                self.dispatch(choice)
            except (KeyboardInterrupt, EOFError):
                self.write("")
                self.write("Input closed. Goodbye.")
                break
            except TaskFlowError as exc:
                self.write(f"  [ERROR] {exc}")
            except Exception as exc:  # defensive: never show a raw traceback to a user
                logger.exception("Unexpected CLI error")
                self.write(f"  [ERROR] Unexpected problem: {exc}")

    def dispatch(self, choice: str) -> None:
        actions = {
            "1": self.action_add,
            "2": self.action_view,
            "3": self.action_search,
            "4": self.action_filter,
            "5": self.action_details,
            "6": self.action_update,
            "7": self.action_complete,
            "8": self.action_delete,
            "9": self.action_focus,
            "10": self.action_analytics,
            "11": self.action_charts,
            "12": self.action_export,
            "0": self.action_exit,
        }
        action = actions.get(choice)
        if action is None:
            self.write("  [ERROR] Invalid option. Choose a number from the menu.")
            return
        action()

    def action_exit(self) -> None:
        self.write("Goodbye - keep the momentum going.")
        self.running = False

    # -- actions ------------------------------------------------------------
    def action_add(self) -> None:
        self.write("\n-- Add a task --")
        title = self.ask("Title (required): ")
        if not title:
            self.write("  [ERROR] title: cannot be empty.")
            return
        description = self.ask("Description (optional): ")
        category = self.ask_choice("Category", config.CATEGORIES, default="Study")
        priority = self.ask_choice("Priority", config.PRIORITIES, default="Medium")
        default_due = (date.today() + timedelta(days=7)).isoformat()
        due_date = self.ask_date(f"Due date YYYY-MM-DD [{default_due}]: ", default=default_due)
        estimated = self.ask_int("Estimated minutes [30]: ", default=30, maximum=config.MAX_MINUTES)
        tags = self.ask("Tags (comma-separated, optional): ")
        notes = self.ask("Notes (optional): ")

        task = self.manager.add_task(
            title=title,
            description=description,
            category=category,
            priority=priority,
            due_date=due_date,
            estimated_minutes=estimated,
            tags=tags,
            notes=notes,
        )
        self.write(f"  [OK] Added {task.id}: {task.title} (due {task.due_date}, {task.priority}).")

    def action_view(self) -> None:
        self.write("\n-- View tasks --")
        self.write("  sort by: 1 priority  2 due date  3 newest  4 title  5 category  6 status")
        raw = self.ask("Sort [1]: ") or "1"
        key, label = SORT_OPTIONS.get(raw, ("priority", "Priority / urgency"))
        tasks = self.manager.sort_tasks(self.manager.all(), key)
        self.write(f"\n{len(tasks)} task(s), sorted by {label}. * = urgency escalated by due date")
        self.write(task_table(tasks))

    def action_search(self) -> None:
        self.write("\n-- Search tasks --")
        query = self.ask("Search text: ")
        if not query:
            self.write("  [ERROR] Enter at least one character to search.")
            return
        results = self.manager.sort_tasks(self.manager.search(query), "priority")
        self.write(f"  {len(results)} match(es) for '{query}'.")
        self.write(task_table(results))

    def action_filter(self) -> None:
        self.write("\n-- Filter tasks (blank = any) --")
        category = self.ask_optional_choice("Category", config.CATEGORIES)
        priority = self.ask_optional_choice("Priority", config.PRIORITIES)
        status = self.ask_optional_choice("Status", config.STATUSES)
        overdue_only = self.ask_yes_no("Only overdue? [y/N]: ")
        within = self.ask_int("Due within how many days? [blank = any]: ", default=-1, minimum=-1, maximum=365)
        due_within = None if within < 0 else within
        results = self.manager.filter_tasks(
            category=category,
            priority=priority,
            status=status,
            overdue_only=overdue_only,
            due_within_days=due_within,
        )
        results = self.manager.sort_tasks(results, "priority")
        self.write(f"  {len(results)} task(s) match the filters.")
        self.write(task_table(results))

    def action_details(self) -> None:
        self.write("\n-- Task details --")
        task_id = self.ask("Task ID (e.g. T-0001): ")
        task = self.manager.get(task_id)
        self.write("")
        self.write(detail_block(task))

    def action_update(self) -> None:
        self.write("\n-- Update a task --")
        task = self.manager.get(self.ask("Task ID: "))
        self.write("")
        self.write(detail_block(task))
        self.write(
            "\nFields: 1 title  2 description  3 category  4 priority  5 status  "
            "6 due date  7 estimated minutes  8 actual minutes  9 tags  10 notes  0 done"
        )
        changes: dict[str, object] = {}
        while True:
            field_choice = self.ask("Field to change [0]: ")
            if field_choice in ("", "0"):
                break
            if field_choice == "1":
                changes["title"] = self.ask("New title: ")
            elif field_choice == "2":
                changes["description"] = self.ask("New description: ")
            elif field_choice == "3":
                changes["category"] = self.ask_choice("New category", config.CATEGORIES, default=task.category)
            elif field_choice == "4":
                changes["priority"] = self.ask_choice("New priority", config.PRIORITIES, default=task.priority)
            elif field_choice == "5":
                changes["status"] = self.ask_choice("New status", config.STATUSES, default=task.status)
            elif field_choice == "6":
                updated = self.ask_date(f"New due date [{task.due_date}]: ", default=task.due_date)
                changes["due_date"] = updated
            elif field_choice == "7":
                changes["estimated_minutes"] = self.ask_int(
                    f"New estimate [{task.estimated_minutes}]: ", default=task.estimated_minutes
                )
            elif field_choice == "8":
                changes["actual_minutes"] = self.ask_int(
                    f"Actual minutes [{task.actual_minutes}]: ", default=task.actual_minutes
                )
            elif field_choice == "9":
                changes["tags"] = self.ask("New tags (comma-separated): ")
            elif field_choice == "10":
                changes["notes"] = self.ask("New notes: ")
            else:
                self.write("  [ERROR] Unknown field number.")

        if not changes:
            self.write("  No changes made.")
            return
        updated = self.manager.update_task(task.id, **changes)
        self.write(f"  [OK] Updated {updated.id}. Effective priority: {updated.effective_priority()}.")

    def action_complete(self) -> None:
        self.write("\n-- Complete a task --")
        task = self.manager.get(self.ask("Task ID: "))
        self.write(f"  {task.id}: {task.title} (planned {format_minutes(task.estimated_minutes)})")
        minutes = self.ask_int(
            f"Actual minutes [{task.actual_minutes or task.estimated_minutes}]: ",
            default=task.actual_minutes or task.estimated_minutes,
        )
        completed = self.manager.complete_task(task.id, actual_minutes=minutes)
        self.write(
            f"  [OK] Completed {completed.id} on {completed.completed_at} "
            f"({'on time' if completed.is_on_time() else 'late'})."
        )

    def action_delete(self) -> None:
        self.write("\n-- Delete a task --")
        task = self.manager.get(self.ask("Task ID: "))
        self.write(f"  {task.id}: {task.title} (due {task.due_date}, {task.status})")
        if not self.ask_yes_no("Delete permanently? [y/N]: "):
            self.write("  Deletion cancelled.")
            return
        removed = self.manager.delete_task(task.id)
        self.write(f"  [OK] Deleted {removed.id}: {removed.title}.")

    def action_focus(self) -> None:
        self.write("\n-- Focus today --")
        focus = self.manager.focus_today(limit=5)
        if not focus:
            self.write("  Nothing active - add a task or enjoy the free time.")
            return
        self.write("  Top 5 open tasks by urgency (due date can escalate priority):")
        for position, task in enumerate(focus, start=1):
            due_note = f"due {task.due_date}"
            days = task.days_until_due()
            if days < 0:
                due_note += f" ({abs(days)} day(s) overdue)"
            elif days == 0:
                due_note += " (today)"
            else:
                due_note += f" (in {days} day(s))"
            self.write(
                f"  {position}. [{task.id}] {task.title} — {task.category}, "
                f"{task.effective_priority()} priority, {due_note}"
            )

    def action_analytics(self) -> None:
        self.write("\n-- Productivity analysis --")
        report = analyze(self.manager.all())
        self.write(format_table(("Metric", "Value"), summary_table(report), (26, 24)))
        self.write("\nInsights:")
        for insight in report.insights:
            self.write(f"  * {insight}")
        if not report.by_category.empty:
            self.write("\nCategory breakdown:")
            rows = [
                (
                    row["category"],
                    int(row["total"]),
                    int(row["completed"]),
                    int(row["overdue"]),
                    f"{row['completion_rate']:.1f}%",
                )
                for _, row in report.by_category.iterrows()
            ]
            self.write(
                format_table(
                    ("Category", "Total", "Done", "Overdue", "Rate"),
                    rows,
                    (12, 7, 7, 9, 7),
                )
            )
        export_summary_csv(report, config.REPORTS_DIR / "metrics_summary.csv")
        export_summary_markdown(report, config.REPORTS_DIR / "productivity_summary.md")
        self.write(
            f"\n  [OK] Saved {config.REPORTS_DIR / 'metrics_summary.csv'} "
            "and productivity_summary.md."
        )

    def action_charts(self) -> None:
        self.write("\n-- Generate charts --")
        report = analyze(self.manager.all())
        generated = generate_all(self.manager.all(), config.PLOTS_DIR, report=report)
        for path in generated.values():
            self.write(f"  [OK] {path.relative_to(config.BASE_DIR)}")
        self.write(f"  {len(generated)} chart(s) written to {config.PLOTS_DIR}.")

    def action_export(self) -> None:
        self.write("\n-- Export reports --")
        report = analyze(self.manager.all())
        csv_path = self.manager.export()
        summary_csv = export_summary_csv(report, config.REPORTS_DIR / "metrics_summary.csv")
        summary_md = export_summary_markdown(report, config.REPORTS_DIR / "productivity_summary.md")
        self.write(f"  [OK] {csv_path.relative_to(config.BASE_DIR)}")
        self.write(f"  [OK] {summary_csv.relative_to(config.BASE_DIR)}")
        self.write(f"  [OK] {summary_md.relative_to(config.BASE_DIR)}")
        self.write("  Charts: use option 11 to refresh PNG figures.")


def configure_logging() -> None:
    config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(config.LOG_FILE),
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        encoding="utf-8",
    )


def main(argv: Optional[list[str]] = None) -> int:
    """Application entry point used by ``app.py`` and tests."""
    config.ensure_directories()
    configure_logging()
    repository = TaskRepository()
    try:
        if not repository.exists():
            seeded = repository.bootstrap_from_seed()
            if seeded:
                print(f"Loaded {len(seeded)} sample tasks from {config.SEED_FILE.name}.")
        manager = TaskManager(repository)
        Application(manager).run()
        return 0
    except TaskFlowError as exc:
        print(f"[FATAL] {exc}")
        return 1
    except KeyboardInterrupt:
        print("\nGoodbye.")
        return 0
