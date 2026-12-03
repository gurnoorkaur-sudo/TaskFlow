"""End-to-end tests that drive the CLI with scripted keystrokes."""

from __future__ import annotations

from src.cli import Application


class ScriptedInput:
    """Feeds a fixed list of answers and raises EOFError when exhausted."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.index = 0
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.index >= len(self.answers):
            raise EOFError
        value = self.answers[self.index]
        self.index += 1
        return value


def run_cli(manager, answers):
    output: list[str] = []
    app = Application(manager, input_fn=ScriptedInput(answers), output_fn=output.append)
    app.run()
    return "\n".join(output)


def test_invalid_menu_option_is_reported(manager):
    output = run_cli(manager, ["99", "0"])
    assert "Invalid option" in output
    assert "Goodbye" in output


def test_add_task_with_defaults(manager):
    output = run_cli(
        manager,
        ["1", "Write tests", "Details", "", "", "", "", "college, exam", "", "0"],
    )
    assert "Added T-0001" in output
    task = manager.all()[0]
    assert task.title == "Write tests"
    assert task.category == "Study"
    assert task.priority == "Medium"
    assert task.estimated_minutes == 30
    assert task.tags == ["college", "exam"]


def test_add_task_rejects_empty_title(manager):
    output = run_cli(manager, ["1", "", "0"])
    assert "title: cannot be empty" in output
    assert manager.all() == []


def test_invalid_date_is_retried(manager):
    output = run_cli(
        manager,
        ["1", "Bad date task", "", "", "", "31-12-2026", "2026-12-31", "", "", "", "0"],
    )
    assert "ERROR" in output
    assert manager.all()[0].due_date == "2026-12-31"


def test_update_task_from_menu(manager):
    manager.add_task("Original title")
    output = run_cli(manager, ["6", "T-0001", "1", "Renamed title", "0", "0"])
    assert "Updated T-0001" in output
    assert manager.all()[0].title == "Renamed title"


def test_complete_task_from_menu(manager):
    task = manager.add_task("Finish me", estimated_minutes=45)
    output = run_cli(manager, ["7", task.id, "", "0"])
    assert "Completed T-0001" in output
    assert manager.all()[0].status == "Completed"
    assert manager.all()[0].actual_minutes == 45


def test_delete_requires_confirmation(manager):
    manager.add_task("Keep me")
    output = run_cli(manager, ["8", "T-0001", "n", "0"])
    assert "Deletion cancelled" in output
    assert len(manager.all()) == 1

    output = run_cli(manager, ["8", "T-0001", "y", "0"])
    assert "Deleted T-0001" in output
    assert manager.all() == []


def test_search_reports_no_matches(manager):
    manager.add_task("Existing task")
    output = run_cli(manager, ["3", "zzzzz", "0"])
    assert "0 match(es)" in output


def test_unknown_task_id_is_handled(manager):
    output = run_cli(manager, ["5", "T-9999", "0"])
    assert "No task found with id 'T-9999'" in output


def test_filter_completed_tasks(manager):
    manager.add_task("Open task")
    manager.add_task("Finished task", status="Completed")
    output = run_cli(manager, ["4", "", "", "Completed", "", "", "0"])
    assert "1 task(s) match the filters" in output
    assert "Finished task" in output
    assert "Open task" not in output


def test_focus_list_renders(manager):
    manager.add_task("Urgent task", created_at="2026-11-01", due_date="2026-11-10")
    output = run_cli(manager, ["9", "0"])
    assert "Focus today" in output
    assert "Urgent task" in output
    assert "overdue" in output


def test_exhausted_input_exits_cleanly(manager):
    output = run_cli(manager, [])
    assert "Input closed" in output


def test_view_tasks_table(manager):
    manager.add_task("Visible task")
    output = run_cli(manager, ["2", "4", "0"])
    assert "Visible task" in output
    assert "sorted by Title A-Z" in output
