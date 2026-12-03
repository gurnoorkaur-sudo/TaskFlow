# Phase 1 — Task Management Design and Planning

**Project:** TaskFlow — Integrated Task & Productivity Management System
**Student:** Gurnoor Kaur
**Course capstone:** Python productivity management system (100 marks)
**Document version:** 1.0 · 2 December 2026

---

## 1. Problem statement

Students and early-career professionals track work across notebooks, messaging
apps and memory. The result is predictable:

- deadlines are missed because urgency is not visible;
- effort is estimated badly, so plans are unrealistic;
- completed work is never reviewed, so nobody knows which categories or
  weekdays are actually productive;
- records are scattered across files that cannot be analysed.

TaskFlow solves this with **one application** that stores tasks in a single
structured file, enforces consistent task rules, and turns the stored records
into productivity metrics and charts.

The guiding question is:

> *Which tasks should I focus on today, and what does my completion history say
> about how I plan and finish work?*

## 2. Users and use cases

| User | Need | TaskFlow feature |
| --- | --- | --- |
| Student managing coursework | Capture assignments and see what is due | Add / view / filter / Focus Today |
| Job seeker balancing applications and study | Compare planned vs actual effort | Est/actual minutes + accuracy metric |
| Anyone reviewing their week | Understand completion patterns | Weekly trend, weekday chart, insights |
| Marker or reviewer | Verify correctness and robustness | Reproducible sample data, tests, traces |

Primary use cases:

1. Add a task with a title, category, priority, due date and effort estimate.
2. Find a task by keyword, category, status or overdue flag.
3. Update details or mark a task complete with the real time spent.
4. See the five most urgent open tasks for today.
5. Review completion rate, overdue risk, streaks and category performance.
6. Export the data and charts for a report or portfolio.

## 3. Scope

**In scope**

- Single-user, local-first desktop application (CLI) plus a local web dashboard.
- JSON as the source of truth; CSV as an analysis/export format.
- CRUD, search, filter, sort, deadline-aware priority, analytics and charts.
- Input validation, exception handling, automated tests and documentation.

**Out of scope** (documented so the design stays honest)

- Multi-user accounts, cloud sync and authentication.
- Mobile notifications and calendar integration.
- Recurring tasks and sub-task hierarchies.
- Database servers; the assignment requires file storage, so JSON/CSV is used.

## 4. System architecture

```
+---------------------+        +----------------------+
|  CLI (src/cli.py)   |        | Streamlit dashboard  |
|  menu + input loops |        | (dashboard.py)       |
+----------+----------+        +----------+-----------+
           |                              |
           +--------------+---------------+
                          v
              +-----------------------+
              |  TaskManager          |  business rules, CRUD,
              |  (src/manager.py)     |  search, filter, focus
              +-----+-----------+-----+
                    |           |
          +---------v--+   +----v------------------+
          | Task model |   | TaskRepository        |
          | validation |   | atomic JSON + backups |
          | (models.py)|   | CSV export (storage)  |
          +------------+   +----+------------------+
                                |
                    +-----------v-----------+
                    | data/tasks.json       |
                    | data/tasks.csv        |
                    | data/backups/*.json   |
                    +-----------------------+

  Analytics (src/analytics.py) reads Task objects through TaskManager
  and produces metrics + DataFrames. Charts (src/charts.py) render them.
```

Both interfaces call the same service layer, so a task added in the terminal
appears in the dashboard immediately and validation rules cannot diverge.

### User flow

```mermaid
flowchart TD
    A[Start] --> B{Choose interface}
    B -->|Terminal| C[Main menu]
    B -->|Browser| D[Streamlit dashboard]
    C --> E[Add / view / search / filter / update]
    C --> F[Complete / delete]
    C --> G[Focus today]
    C --> H[Analysis and charts]
    D --> E
    D --> F
    D --> H
    E --> I[Validate fields]
    I -->|invalid| J[Friendly error + retry]
    I -->|valid| K[Save atomically to tasks.json]
    K --> L[Refresh CSV export]
    L --> M[Recompute analytics]
    H --> N[PNG charts + Markdown/CSV reports]
```

## 5. Task data fields

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| `id` | text | yes | Auto-generated `T-0001`; immutable |
| `title` | text | yes | 1–120 characters after trimming |
| `description` | text | no | up to 500 characters |
| `category` | enum | yes | Study, Work, Personal, Health, Finance, Chores |
| `priority` | enum | yes | Critical, High, Medium, Low |
| `status` | enum | yes | Pending, In Progress, Completed, Cancelled |
| `created_at` | date | yes | ISO `YYYY-MM-DD`; defaults to today |
| `due_date` | date | yes | ISO date; cannot be before `created_at` |
| `completed_at` | date | conditional | Required for Completed; empty otherwise |
| `estimated_minutes` | integer | yes | 0–1440 |
| `actual_minutes` | integer | yes | 0–1440; logged on completion |
| `tags` | list | no | up to 5 labels, each ≤20 characters, deduplicated |
| `notes` | text | no | up to 1000 characters |

Derived values are calculated, never stored: effective priority, days until
due, overdue flag, cycle time, on-time flag and completion streaks. This avoids
stale duplicated state in the JSON file.

## 6. Category logic

Categories group work by *context*, not difficulty:

| Category | Included examples |
| --- | --- |
| Study | assignments, revision, lectures, labs, capstone work |
| Work | meetings, code review, documentation, applications |
| Personal | errands, family, travel planning, admin |
| Health | exercise, meals, sleep, appointments |
| Finance | bills, budget, savings, reimbursements |
| Chores | cleaning, laundry, groceries, repairs, backups |

A task belongs to exactly one category so completion rates add up cleanly.
Tags provide the finer-grained cross-cutting view (for example `deadline` or
`python`). A separate "Other" category was rejected because it hides trends;
the six categories cover the sample workload.

## 7. Priority rules

Priority has two layers.

**Layer 1 — user priority weight**

| Priority | Weight |
| --- | ---: |
| Critical | 4 |
| High | 3 |
| Medium | 2 |
| Low | 1 |

**Layer 2 — deadline escalation (open tasks only)**

| Days until due | Effective priority |
| --- | --- |
| < 0 (overdue) | Critical |
| 0 (due today) | Critical |
| 1–2 | one level higher, capped at Critical |
| 3 or more | user priority unchanged |
| Completed / Cancelled | user priority unchanged |

Worked examples (today = 2 Dec 2026):

| Task | User priority | Due | Effective | Why |
| --- | --- | --- | --- | --- |
| A | Low | 28 Nov | Critical | overdue |
| B | Medium | 2 Dec | Critical | due today |
| C | Low | 4 Dec | Medium | +1 within two days |
| D | High | 20 Dec | High | outside urgency window |
| E | Completed | 1 Dec | Low | terminal tasks are not escalated |

The list is sorted by effective weight descending, then due date, then title.
The CLI marks escalated rows with `*`, and **Focus Today** is simply the top
five open tasks under this ordering. This makes deadlines visible without
forcing the user to manually rewrite priorities.

## 8. Status lifecycle

```
Pending ──> In Progress ──> Completed
   │             │
   └─────────────┴────────> Cancelled
              (reopen: Completed -> Pending / In Progress)
```

- Completing a task sets `completed_at` to today and records actual minutes.
- Reopening clears `completed_at` so the record cannot claim contradictory data.
- Cancelled tasks are excluded from the completion-rate denominator but remain
  in the file for auditability.
- Completed and Cancelled are terminal for overdue and Focus calculations.

## 9. Storage design

### 9.1 JSON source of truth

`data/tasks.json` is a versioned document:

```json
{
  "schema_version": 1,
  "updated_at": "2026-12-02T21:14:30",
  "task_count": 2,
  "tasks": [
    {
      "id": "T-0001",
      "title": "Finish DBMS normalization assignment",
      "description": "Work block for finish dbms normalization assignment.",
      "category": "Study",
      "priority": "High",
      "status": "Completed",
      "created_at": "2026-10-12",
      "due_date": "2026-10-20",
      "completed_at": "2026-10-18",
      "estimated_minutes": 90,
      "actual_minutes": 110,
      "tags": ["deadline", "college"],
      "notes": ""
    }
  ]
}
```

Why JSON instead of a database:

- human-readable and diff-friendly for a single-user application;
- nested tags are stored naturally;
- no server dependency for a student submission;
- the schema version allows future migration.

### 9.2 Safe writes and recovery

1. Before overwriting, copy the current file to `data/backups/tasks_<timestamp>.json`.
2. Serialise to a temporary file in the same directory, `flush` + `fsync`.
3. Atomically replace `tasks.json` with `os.replace`.
4. Keep the newest 10 backups; prune older ones.
5. If `tasks.json` is corrupt on startup, try backups newest-first, restore the
   first readable one and report the recovery in the UI/log.

### 9.3 CSV export

After every save the application writes:

- `data/tasks.csv` — all tasks, tags joined with `; `;
- `data/tasks_completed.csv` — completed tasks sorted by completion date.

Files use UTF-8 with BOM so Microsoft Excel opens them correctly. CSV is always
derived, never edited by the application, which prevents divergence.

## 10. Expected outputs

| Output | Format | Location |
| --- | --- | --- |
| Task table and confirmations | terminal text | CLI |
| Machine-readable records | JSON | `data/tasks.json` |
| Spreadsheet export | CSV | `data/tasks.csv` |
| KPI summary | Markdown + CSV | `artifacts/reports/` |
| Charts | PNG (150 dpi) | `artifacts/plots/` |
| Interactive dashboard | Streamlit web app | `streamlit run dashboard.py` |
| Evidence | text traces + screenshots | `docs/traces/`, `docs/screenshots/` |
| Report | Markdown + DOCX + minimal-colour PDF | `docs/CAPSTONE_REPORT.md`, `docs/REPORT.docx`, `docs/REPORT.pdf` |

## 11. Validation and error strategy

| Input problem | Handling |
| --- | --- |
| Empty or >120-character title | `ValidationError`, remain on field prompt |
| Unknown category/priority/status | list valid options and retry |
| Bad date or due before creation | explain format and retry |
| Negative or >1440 minutes | explain the 0–1440 range and retry |
| Missing task id | `TaskNotFoundError` → "No task found with id ..." |
| Corrupt JSON | automatic backup recovery + visible notice |
| Disk write failure | in-memory change rolled back, `StorageError` shown |
| Unexpected exception | logged with traceback to `logs/taskflow.log`, short message shown |

Custom exceptions live in `src/exceptions.py`; the CLI catches them around every
menu action so a user mistake never terminates the application.

## 12. Design success criteria

- All five rubric phases are represented by concrete files and outputs.
- Every task-management action is available from a single running app.
- The same rules are enforced in the CLI, dashboard, tests and report.
- Sample data makes the analysis meaningful on first run.
- A reviewer can reproduce the results with three commands: install, test, run.
