# Demo script — TaskFlow (5–7 minutes)

Use this order so the demo proves the five phases quickly. Keep the CLI open in
one terminal and the Streamlit dashboard open in a browser.

## Before the demo

```powershell
python scripts/generate_seed.py --reset
python app.py
# in a second terminal:
streamlit run dashboard.py
```

Open <http://localhost:8501>. The sample data has 60 tasks and the charts are
already in `artifacts/plots/`.

## 1. Show the problem and the design (45 seconds)

- Open `README.md` and `docs/01_design.md`.
- Point out the guiding question: what should I focus on today, and what does my
  completion history say about how I plan and finish work?
- Show the architecture: CLI and Streamlit both call `TaskManager`, which uses
  `TaskRepository` and the `Task` model.

**Line to say:** "This is one application, not a set of scripts. The terminal
and the web dashboard share the same validation, storage and analytics layer."

## 2. Demonstrate task management (90 seconds)

In the CLI:

1. Option **2** — view tasks, choose sort by priority; point out the `*` marker
   for deadline-escalated priority.
2. Option **3** — search `python`; show that title, tags and notes are searched.
3. Option **9** — Focus Today; explain that overdue/due-today tasks become
   Critical automatically.
4. Option **1** — add `Prepare capstone demo` with a due date and estimate.
5. Option **7** — complete the new task and log actual minutes.

In the dashboard:

- Switch to **Tasks**, show the same record in the table.
- Complete or delete controls are on the same tab.

**Line to say:** "The JSON file is the source of truth. The CSV files are
derived exports, so the terminal, dashboard and analysis always agree."

## 3. Show the analysis and charts (2 minutes)

In the CLI choose **10** (productivity analysis). Highlight:

- 72.0% completion rate, 80.6% on-time rate, 78.4% estimate accuracy;
- 7 overdue active tasks;
- Finance is strongest at 100%, Personal trails at 60%;
- the current/longest completion streak.

Then choose **11** to regenerate charts and open `artifacts/plots/`:

- `01_status_distribution.png` — status mix.
- `02_weekly_completion.png` — ten-week trend and moving average.
- `03_category_performance.png` — category rate vs overdue risk.
- `04_weekday_productivity.png` — which days actually finish work.
- `05_priority_completion.png` — whether urgency matches completion.
- `06_estimate_vs_actual.png` — points above the line were underestimated.
- `07_dashboard.png` — all views together.

In the dashboard open **Analytics**; show the same KPIs, insights, category
breakdown and charts.

**Line to say:** "Every number comes from the same Pandas report object, so the
CLI text, the dashboard, the CSV exports and the charts cannot disagree."

## 4. Demonstrate robustness (75 seconds)

In the CLI:

1. Choose **99** — invalid menu option handled without crashing.
2. Choose **5** and enter `T-9999` — missing id handled.
3. Add a task with an empty title, then an invalid date, then an invalid
   category, and finally valid values — each prompt retries.
4. Show `docs/traces/07_storage_recovery.txt` and explain automatic recovery
   from the newest backup after a corrupted JSON file.

Run the tests:

```powershell
python -m pytest -q
```

**Line to say:** "The suite has 115 passing tests, including boundaries, corrupt
files and a simulated disk failure. Evidence is saved in `docs/traces/`."

## 5. Close with the deliverables (45 seconds)

Show:

- `docs/CAPSTONE_REPORT.md`, `docs/REPORT.docx` and the minimal-colour `docs/REPORT.pdf`;
- `data/seed_tasks.json` and `data/tasks.json`;
- `artifacts/reports/` (CSV + Markdown metrics);
- `docs/screenshots/` (dashboard and CLI images);
- `README.md` (three-command setup, menu guide, rubric map).

**Closing line:** "TaskFlow covers design, CRUD with file storage, Pandas
analysis and charts, testing with exception handling, and a reproducible final
report and demo — all in one application."

## Likely questions

| Question | Short answer |
| --- | --- |
| Why JSON instead of SQLite? | The assignment requires file storage. JSON is human-readable, diff-friendly and supports the nested tags used here. The repository layer could be swapped without changing the CLI or dashboard. |
| What happens if two tasks have the same title? | IDs are independent and auto-generated; title is not a key. |
| How is priority escalated? | Overdue or due today → Critical; due within 1–2 days → one level higher, capped at Critical; terminal tasks are not escalated. |
| How is estimate accuracy calculated? | 100% minus the mean absolute percentage error between planned and actual minutes for completed tasks with a non-zero estimate. |
| Why exclude cancelled tasks? | A cancelled task was never expected to finish, so counting it as incomplete would distort the completion rate. |
| What if the JSON is corrupted? | The app tries the newest backup first, restores it, and reports the recovery. If no backup is readable, it raises a clear `StorageError`. |
| Are the tests isolated? | Yes — each repository test uses `tmp_path`, and CLI tests use temporary repositories with scripted input. |
