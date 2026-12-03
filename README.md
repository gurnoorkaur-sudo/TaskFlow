# TaskFlow

[![tests](https://img.shields.io/badge/tests-115%20passing-brightgreen)](https://github.com/gurnoorkaur-sudo/TaskFlow/actions/workflows/tests.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Integrated Task & Productivity Management System** — a Python capstone project that manages tasks, analyses productivity with Pandas, and generates labelled visual insights.

TaskFlow is **one application with two interfaces** (a terminal menu and a Streamlit dashboard) built on the same validated service layer and the same `data/tasks.json` file.

```
python app.py                 # terminal application
streamlit run dashboard.py    # web dashboard
python -m pytest -q           # 115 automated tests
```

---

## What it does

| Phase | Capability | Where |
| --- | --- | --- |
| **1. Design** | Problem definition, field dictionary, category logic, priority rules, storage schema, architecture | [`docs/01_design.md`](docs/01_design.md) |
| **2. Implementation** | Add, view, update, complete, delete, search, filter, sort, focus list, CSV/JSON persistence, validation | [`src/manager.py`](src/manager.py), [`src/storage.py`](src/storage.py), [`src/cli.py`](src/cli.py) |
| **3. Analysis** | Completion rate, overdue risk, on-time rate, effort accuracy, streaks, weekly trend, category/weekday/priority breakdowns, written insights, 7 charts | [`src/analytics.py`](src/analytics.py), [`src/charts.py`](src/charts.py) |
| **4. Testing** | 115 pytest cases across models, storage, manager, analytics, reports and the CLI, including invalid and boundary inputs | [`tests/`](tests/) |
| **5. Report** | README, design document, generated Markdown + DOCX + minimal-colour PDF report, terminal traces, chart images, real dashboard and CLI screenshots | [`docs/`](docs/) |

## Highlights

- **Deadline-aware priority** — overdue or due-today tasks automatically become Critical; due within two days is raised one level.
- **Atomic JSON storage** — temp-file write + `os.replace`, timestamped backups, and automatic recovery from a corrupt file.
- **Pandas analytics** — totals, rates, cycle time, estimate accuracy, completion streaks, ten-week trend and automatic insights.
- **Seven labelled charts** — status donut, weekly trend with moving average, category performance, weekday productivity, priority completion, estimate-vs-actual scatter, and a combined dashboard.
- **60 realistic sample tasks** — ten weeks of completions, overdue work and effort data so the analysis is meaningful immediately.
- **Two interfaces, one source of truth** — anything added in the CLI appears in the dashboard and vice versa.
- **No database or external API** — fully local, reproducible and easy to mark.

---

## Screenshots

| Dashboard overview | Analytics |
| --- | --- |
| ![Dashboard overview](docs/screenshots/dashboard_overview.png) | ![Analytics tab](docs/screenshots/dashboard_analytics.png) |

| CLI task management | CLI analytics |
| --- | --- |
| ![CLI task list](docs/screenshots/cli_tasks.png) | ![CLI analytics](docs/screenshots/cli_analytics.png) |

> CLI screenshots are real Windows Terminal captures produced by
> `scripts/capture_cli_screenshots.ps1`; dashboard images are live browser
> captures. The `docs/traces/` folder also contains complete text transcripts
> of every session, including a deliberately invalid-input session.

---

## Quick start

Requirements: **Python 3.11+** and Git.

```powershell
git clone https://github.com/gurnoorkaur-sudo/TaskFlow.git
cd TaskFlow

python -m venv .venv
.\.venv\Scripts\Activate.ps1      # Windows PowerShell
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
```

### Run the terminal application

```powershell
python app.py
```

On first run, if `data/tasks.json` is missing, the app loads the bundled
60-task sample file automatically.

### Run the web dashboard

```powershell
streamlit run dashboard.py
```

Open <http://localhost:8501>. The dashboard has Overview, Tasks, Add task,
Analytics and About tabs, plus sidebar filters and search.

### Run the tests

```powershell
python -m pytest -q
```

Expected: `115 passed`.

---

## Menu guide

| Option | Action |
| ---: | --- |
| 1 | Add a task (title, description, category, priority, due date, estimate, tags, notes) |
| 2 | View tasks, sorted by priority, due date, newest, title, category or status |
| 3 | Search title, description, category, tags and notes |
| 4 | Filter by category, priority, status, overdue flag and due window |
| 5 | Show a full task detail block |
| 6 | Update any user-editable field |
| 7 | Complete a task and log actual minutes |
| 8 | Delete a task with confirmation |
| 9 | Focus Today — top five open tasks by effective urgency |
| 10 | Productivity analysis (KPIs, insights, category table, exported summary) |
| 11 | Generate all seven PNG charts |
| 12 | Export `tasks.csv`, metrics CSV and Markdown summary |
| 0 | Exit |

## Sample data

`data/seed_tasks.json` and `data/tasks.json` contain 60 fictional tasks across
10 weeks: 36 completed, 8 pending, 6 in progress and 10 cancelled, spread over
all six categories, with realistic estimates and logged times.

Regenerate the sample data (backs up the current file first):

```powershell
python scripts/generate_seed.py --reset
```

## Analytics and charts

Metrics computed in `src/analytics.py`:

- completion rate (cancelled tasks excluded from the denominator)
- overdue count/rate and tasks due today/this week
- on-time completion rate
- average cycle time (created → completed)
- estimate accuracy from planned vs actual minutes
- current and longest daily completion streaks
- ten-week completion trend and four-week comparison
- category, priority and weekday breakdowns

Charts written to `artifacts/plots/`:

1. `01_status_distribution.png`
2. `02_weekly_completion.png`
3. `03_category_performance.png`
4. `04_weekday_productivity.png`
5. `05_priority_completion.png`
6. `06_estimate_vs_actual.png`
7. `07_dashboard.png`

Automatic insights are generated from the data, for example:

> *"Completion rate is 72.0% (36 completed of 50 considered tasks)."*
> *"7 active task(s) are overdue and 1 is due today. Study accounts for 3 of them."*
> *"Estimate accuracy is 78%; tasks are taking longer than planned, so add buffer time."*

## Project structure

```text
TaskFlow/
├── app.py                     # launcher for the terminal application
├── dashboard.py               # Streamlit dashboard
├── src/
│   ├── config.py              # paths, categories, priorities, limits
│   ├── models.py              # Task dataclass, validation, derived fields
│   ├── exceptions.py          # domain exception hierarchy
│   ├── storage.py             # atomic JSON, backups, CSV export
│   ├── manager.py             # CRUD, search, filter, sort, focus
│   ├── analytics.py           # Pandas metrics, streaks, insights
│   ├── charts.py              # Matplotlib figures and batch export
│   ├── reports.py             # tables, detail blocks, Markdown summary
│   └── cli.py                 # menu loop and input validation
├── data/
│   ├── seed_tasks.json        # reproducible sample records
│   ├── tasks.json             # live source of truth (versioned)
│   ├── tasks.csv              # derived export
│   └── tasks_completed.csv    # completed-only export
├── artifacts/
│   ├── plots/                 # seven PNG charts
│   └── reports/               # metrics CSV + Markdown summary
├── docs/
│   ├── 01_design.md           # Phase 1 design document
│   ├── 02_rubric_mapping.md   # phase-by-phase evidence map
│   ├── 03_demo_script.md      # 5-7 minute walkthrough
│   ├── CAPSTONE_REPORT.md     # generated report (Markdown)
│   ├── REPORT.docx            # generated report (Word)
│   ├── REPORT.pdf             # generated report (minimal-colour PDF)
│   ├── traces/                # reproducible output transcripts
│   └── screenshots/           # real dashboard and CLI screenshots
├── scripts/
│   ├── generate_seed.py       # rebuild sample data
│   ├── capture_evidence.py    # regenerate terminal traces and charts
│   ├── run_tests.py           # tests + saved test trace
│   ├── capture_cli_screenshots.ps1  # real Windows Terminal captures
│   └── build_report.py        # rebuild Markdown + DOCX + PDF report
├── tests/                     # 115 pytest cases
├── conftest.py                # shared fixtures
└── requirements.txt
```

## Data model

| Field | Rule |
| --- | --- |
| `id` | `T-0001`, auto-generated and immutable |
| `title` | 1–120 characters |
| `category` | Study, Work, Personal, Health, Finance, Chores |
| `priority` | Critical, High, Medium, Low |
| `status` | Pending, In Progress, Completed, Cancelled |
| `created_at`, `due_date` | ISO dates; due cannot precede creation |
| `completed_at` | required only when status is Completed |
| `estimated_minutes`, `actual_minutes` | whole numbers, 0–1440 |
| `tags` | up to 5 labels, each ≤20 characters |
| `notes` | up to 1000 characters |

The full dictionary and priority worked examples are in
[`docs/01_design.md`](docs/01_design.md).

## Storage and error handling

- Writes are atomic: serialise to a temp file, `fsync`, then `os.replace`.
- The last 10 versions are kept in `data/backups/`.
- A corrupt `tasks.json` is restored from the newest readable backup at startup.
- All user input is validated with field-specific messages.
- Unknown task ids raise `TaskNotFoundError` and are reported without a traceback.
- Unexpected errors are logged to `logs/taskflow.log`.

## Reproducing the evidence

```powershell
python scripts/generate_seed.py --reset     # sample data
python -m pytest -q                          # test suite
python scripts/capture_evidence.py          # terminal traces + charts
python scripts/run_tests.py                 # saved test transcript
python scripts/capture_cli_screenshots.ps1    # CLI evidence images
python scripts/build_report.py              # Markdown + DOCX + PDF report
```

## Rubric mapping

| Phase | Evidence |
| --- | --- |
| 1. Design (20) | `docs/01_design.md`: problem, flow, fields, categories, priority rules, storage design, outputs |
| 2. Implementation (20) | CRUD in `src/cli.py` + `src/manager.py`; JSON/CSV in `src/storage.py`; validation in `src/models.py` |
| 3. Analysis (20) | `src/analytics.py`, `src/charts.py`, `artifacts/plots/*.png`, `artifacts/reports/*` |
| 4. Testing (20) | `tests/` (115 cases), `docs/traces/06_error_handling.txt`, `docs/traces/07_storage_recovery.txt`, `docs/traces/08_test_run.txt` |
| 5. Report (20) | README, `docs/CAPSTONE_REPORT.md`, `docs/REPORT.docx`, `docs/REPORT.pdf`, traces and real screenshots |

## Notes

- All sample data is fictional and generated locally; no real or public data is used.
- The project uses file storage by design (assignment requirement), not a database.
- To reset a broken local environment, delete `data/tasks.json` and run the app;
  it will bootstrap from `data/seed_tasks.json`.

## Author

**Gurnoor Kaur** — Python capstone project, 2026.

