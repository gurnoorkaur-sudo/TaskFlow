"""Streamlit dashboard for TaskFlow.

Run with::

    streamlit run dashboard.py

The dashboard reads the same ``data/tasks.json`` file as the CLI, so tasks
added from either interface appear in both.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src import config
from src.analytics import analyze, export_summary_csv, format_minutes, summary_table
from src.charts import (
    category_chart,
    dashboard_chart,
    effort_chart,
    generate_all,
    priority_chart,
    status_chart,
    weekly_chart,
    weekday_chart,
)
from src.exceptions import TaskFlowError
from src.manager import TaskManager
from src.reports import export_summary_markdown
from src.storage import TaskRepository

st.set_page_config(
    page_title="TaskFlow",
    page_icon="✅",
    layout="wide",
    initial_sidebar_state="expanded",
)

SORT_LABELS = {
    "Priority / urgency": "priority",
    "Due date": "due",
    "Newest first": "created",
    "Title A-Z": "title",
    "Category": "category",
    "Status": "status",
}


def load_manager() -> TaskManager:
    config.ensure_directories()
    repository = TaskRepository()
    if not repository.exists():
        repository.bootstrap_from_seed()
    return TaskManager(repository)


def flash(message: str, kind: str = "success") -> None:
    st.session_state["_flash"] = (kind, message)


def show_flash() -> None:
    payload = st.session_state.pop("_flash", None)
    if payload:
        kind, message = payload
        getattr(st, kind)(message)


def plot(figure, caption: str = "") -> None:
    st.pyplot(figure, use_container_width=True)
    if caption:
        st.caption(caption)
    plt.close(figure)


def show_table(headers, rows, *, height: int | None = None) -> None:
    """Render a table, falling back to HTML if Streamlit's Arrow layer is broken.

    Streamlit normally uses pyarrow for dataframes. Some locked-down Python
    installations ship an incompatible pyarrow/NumPy pair, so a styled HTML
    table keeps the dashboard usable without changing the host environment.
    """
    rows = [list(row) for row in rows]
    try:
        st.dataframe(
            pd.DataFrame(rows, columns=list(headers)),
            use_container_width=True,
            hide_index=True,
            height=height,
        )
    except Exception:
        head = "".join(f"<th>{escape(str(header))}</th>" for header in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>"
            for row in rows
        )
        st.markdown(
            """
<style>
.tp-table-wrap { overflow-x: auto; border: 1px solid #E4E7EC; border-radius: 10px; }
.tp-table { border-collapse: collapse; width: 100%; font-size: 0.86rem; }
.tp-table th { background: #F2F4F7; text-align: left; padding: 0.55rem 0.7rem;
  border-bottom: 1px solid #D0D5DD; white-space: nowrap; }
.tp-table td { padding: 0.45rem 0.7rem; border-bottom: 1px solid #EAECF0;
  vertical-align: top; }
.tp-table tr:last-child td { border-bottom: none; }
</style>
""",
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="tp-table-wrap"><table class="tp-table"><thead><tr>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>",
            unsafe_allow_html=True,
        )


try:
    manager = load_manager()
except TaskFlowError as exc:
    st.error(f"Could not load tasks: {exc}")
    st.stop()

report = analyze(manager.all())

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("TaskFlow")
    st.caption("Integrated task & productivity management")
    st.divider()
    search_text = st.text_input("Search", placeholder="title, tag, note...")
    selected_categories = st.multiselect("Category", config.CATEGORIES)
    selected_priorities = st.multiselect("Priority", config.PRIORITIES)
    selected_statuses = st.multiselect("Status", config.STATUSES)
    sort_label = st.selectbox("Sort task table by", list(SORT_LABELS))
    st.divider()
    if st.button("Reload from disk", use_container_width=True):
        st.rerun()
    st.caption(f"Source: `{config.TASKS_FILE.relative_to(config.BASE_DIR)}`")
    st.caption(f"{len(manager.all())} tasks on file")

# ---------------------------------------------------------------------------
# Header and KPIs
# ---------------------------------------------------------------------------
st.title("TaskFlow")
st.caption(
    f"Productivity overview for {date.today().strftime('%d %B %Y')} · "
    f"{report.totals['total']} tasks tracked · data refreshes on every interaction"
)
show_flash()

kpi = st.columns(6)
kpi[0].metric("Total tasks", report.totals["total"])
kpi[1].metric("Completion rate", f"{report.rates['completion_rate']:.0f}%", f"{report.totals['completed']} done")
kpi[2].metric("Overdue", report.totals["overdue"], f"{report.rates['overdue_rate']:.0f}% of active", delta_color="inverse")
kpi[3].metric("Due this week", report.totals["due_this_week"])
kpi[4].metric("On-time rate", f"{report.rates['on_time_rate']:.0f}%")
kpi[5].metric("Current streak", f"{report.streaks['current']} d", f"best {report.streaks['longest']} d")

overview_tab, tasks_tab, add_tab, analytics_tab, about_tab = st.tabs(
    ["Overview", "Tasks", "Add task", "Analytics", "About"]
)

# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
with overview_tab:
    left, right = st.columns([1.7, 1])
    with left:
        plot(weekly_chart(report), "Completed tasks per week with a four-week moving average.")
    with right:
        plot(status_chart(report), "Current status mix.")

    focus_col, insight_col = st.columns([1, 1.2])
    with focus_col:
        st.subheader("Focus today")
        focus = manager.focus_today(limit=5)
        if not focus:
            st.info("Nothing active. Add a task or enjoy the free time.")
        for position, task in enumerate(focus, start=1):
            days = task.days_until_due()
            if days < 0:
                timing = f"{abs(days)} day(s) overdue"
            elif days == 0:
                timing = "due today"
            else:
                timing = f"due in {days} day(s)"
            st.markdown(
                f"**{position}. {task.title}**  \n"
                f"`{task.id}` · {task.category} · {task.effective_priority()} · {timing}"
            )
    with insight_col:
        st.subheader("What the data says")
        for insight in report.insights:
            st.markdown(f"- {insight}")

    st.subheader("Full dashboard")
    plot(dashboard_chart(report, manager.all()), "All six views in one image (also exported as 07_dashboard.png).")

# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------
with tasks_tab:
    filtered = manager.filter_tasks(
        category=selected_categories or None,
        priority=selected_priorities or None,
        status=selected_statuses or None,
    )
    if search_text:
        filtered = [task for task in filtered if task.matches(search_text)]
    filtered = manager.sort_tasks(filtered, SORT_LABELS[sort_label])

    st.subheader(f"Task list ({len(filtered)} of {len(manager.all())})")
    if filtered:
        rows = [
            [
                task.id,
                task.title,
                task.category,
                task.effective_priority(),
                task.status,
                task.created_at,
                task.due_date,
                "yes" if task.is_overdue() else "no",
                task.estimated_minutes,
                task.actual_minutes,
                ", ".join(task.tags),
            ]
            for task in filtered
        ]
        show_table(
            (
                "ID",
                "Title",
                "Category",
                "Effective priority",
                "Status",
                "Created",
                "Due",
                "Overdue",
                "Planned (min)",
                "Actual (min)",
                "Tags",
            ),
            rows,
        )
    else:
        st.info("No tasks match the current filters.")

    st.divider()
    action_col, delete_col = st.columns(2)

    with action_col:
        st.markdown("#### Complete a task")
        open_tasks = [task for task in manager.all() if not task.is_terminal]
        if open_tasks:
            chosen = st.selectbox(
                "Open task",
                [task.id for task in open_tasks],
                format_func=lambda task_id: f"{task_id} - {manager.get(task_id).title}",
                key="complete_select",
            )
            chosen_task = manager.get(chosen)
            minutes = st.number_input(
                "Actual minutes spent",
                min_value=0,
                max_value=config.MAX_MINUTES,
                value=chosen_task.actual_minutes or chosen_task.estimated_minutes,
                step=5,
                key="complete_minutes",
            )
            if st.button("Mark as completed", type="primary", use_container_width=True):
                try:
                    done = manager.complete_task(chosen, actual_minutes=int(minutes))
                    flash(f"{done.id} completed ({'on time' if done.is_on_time() else 'late'}).")
                    st.rerun()
                except TaskFlowError as exc:
                    st.error(str(exc))
        else:
            st.info("No open tasks to complete.")

    with delete_col:
        st.markdown("#### Delete a task")
        all_ids = [task.id for task in manager.all()]
        if all_ids:
            doomed = st.selectbox(
                "Task to delete",
                all_ids,
                format_func=lambda task_id: f"{task_id} - {manager.get(task_id).title}",
                key="delete_select",
            )
            confirm = st.checkbox("I understand this cannot be undone", key="delete_confirm")
            if st.button("Delete permanently", disabled=not confirm, use_container_width=True):
                try:
                    removed = manager.delete_task(doomed)
                    flash(f"Deleted {removed.id}: {removed.title}.")
                    st.rerun()
                except TaskFlowError as exc:
                    st.error(str(exc))
        else:
            st.info("There are no tasks to delete.")

# ---------------------------------------------------------------------------
# Add task
# ---------------------------------------------------------------------------
with add_tab:
    st.subheader("Add a task")
    st.caption("Fields marked * are required. Validation is shared with the CLI.")
    with st.form("add_task_form", clear_on_submit=True):
        title = st.text_input("Title *", max_chars=config.MAX_TITLE_LENGTH)
        description = st.text_area("Description", max_chars=config.MAX_DESCRIPTION_LENGTH, height=80)
        row = st.columns(4)
        category = row[0].selectbox("Category", config.CATEGORIES)
        priority = row[1].selectbox("Priority", config.PRIORITIES, index=2)
        due_date = row[2].date_input("Due date", value=date.today() + timedelta(days=7))
        estimate = row[3].number_input(
            "Estimated minutes", min_value=0, max_value=config.MAX_MINUTES, value=30, step=5
        )
        tags = st.text_input("Tags", placeholder="comma separated, e.g. college, deadline")
        notes = st.text_area("Notes", max_chars=config.MAX_NOTES_LENGTH, height=70)
        submitted = st.form_submit_button("Add task", type="primary")

    if submitted:
        try:
            task = manager.add_task(
                title=title,
                description=description,
                category=category,
                priority=priority,
                due_date=due_date.isoformat(),
                estimated_minutes=int(estimate),
                tags=tags,
                notes=notes,
            )
            flash(f"Added {task.id}: {task.title} (due {task.due_date}).")
            st.rerun()
        except TaskFlowError as exc:
            st.error(str(exc))

# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
with analytics_tab:
    st.subheader("Productivity metrics")
    show_table(("Metric", "Value"), summary_table(report))

    st.markdown("**Insights**")
    for insight in report.insights:
        st.markdown(f"- {insight}")

    if not report.by_category.empty:
        st.subheader("Category breakdown")
        category_rows = []
        for _, row in report.by_category.iterrows():
            category_rows.append(
                [
                    row["category"],
                    int(row["total"]),
                    int(row["completed"]),
                    int(row["active"]),
                    int(row["overdue"]),
                    f"{row['completion_rate']:.1f}%",
                    format_minutes(row["estimated_minutes"]),
                    format_minutes(row["actual_minutes"]),
                    f"{row['avg_cycle_days']:.1f}",
                ]
            )
        show_table(
            (
                "Category",
                "Total",
                "Completed",
                "Active",
                "Overdue",
                "Completion %",
                "Planned",
                "Logged",
                "Avg cycle (days)",
            ),
            category_rows,
        )

    chart_left, chart_right = st.columns(2)
    with chart_left:
        plot(category_chart(report))
        plot(weekday_chart(report))
    with chart_right:
        plot(priority_chart(report))
        plot(effort_chart(report, manager.all()))

    st.divider()
    st.subheader("Export evidence")
    if st.button("Regenerate PNG charts in artifacts/plots", use_container_width=True):
        try:
            generated = generate_all(manager.all(), report=report)
            flash(f"Generated {len(generated)} charts in {config.PLOTS_DIR}.")
            st.rerun()
        except Exception as exc:  # pragma: no cover - filesystem issue
            st.error(f"Could not generate charts: {exc}")

    export_col, download_col = st.columns(2)
    with export_col:
        if st.button("Write CSV + Markdown summary to artifacts/reports", use_container_width=True):
            try:
                export_summary_csv(report, config.REPORTS_DIR / "metrics_summary.csv")
                export_summary_markdown(report, config.REPORTS_DIR / "productivity_summary.md")
                flash("Reports written to artifacts/reports.")
                st.rerun()
            except Exception as exc:  # pragma: no cover - filesystem issue
                st.error(f"Could not export reports: {exc}")
    with download_col:
        if config.TASKS_CSV.exists():
            st.download_button(
                "Download tasks.csv",
                data=config.TASKS_CSV.read_bytes(),
                file_name="tasks.csv",
                mime="text/csv",
                use_container_width=True,
            )

# ---------------------------------------------------------------------------
# About
# ---------------------------------------------------------------------------
with about_tab:
    st.subheader("How TaskFlow works")
    st.markdown(
        """
TaskFlow is one application with two interfaces over the same service layer:

| Layer | File | Responsibility |
| --- | --- | --- |
| Domain model | `src/models.py` | Task fields, validation, deadline-aware priority |
| Persistence | `src/storage.py` | Atomic JSON writes, backups, CSV export |
| Business logic | `src/manager.py` | Add / update / delete / search / filter / focus |
| Analytics | `src/analytics.py` | KPI calculations, trends, written insights |
| Visuals | `src/charts.py` | Six Matplotlib charts + combined dashboard |
| Interfaces | `src/cli.py`, `dashboard.py` | Terminal menu and this web app |

**Priority rule:** overdue or due today becomes Critical; due within two days is
raised one level (capped at Critical); otherwise the chosen priority applies.
The task table shows the *effective* priority.

**Data files:** `data/tasks.json` is the source of truth, `data/tasks.csv` and
`data/tasks_completed.csv` are derived exports, and `data/backups/` keeps the
last 10 versions.

**Evidence:** charts are in `artifacts/plots/`, metrics in
`artifacts/reports/`, documentation in `docs/`, and tests in `tests/`.
        """
    )
    st.info("Run the test suite with: `python -m pytest -q`")
