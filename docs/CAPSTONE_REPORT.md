# TaskFlow: Integrated Task & Productivity Management System

**Python Capstone Project Report**

**Author:** Gurnoor Kaur  
**Generated:** 03 December 2026  
**Application:** TaskFlow v1.0.0  
**Data set:** 60 sample tasks across ten weeks

---


## Contents

- Executive summary
- 1. Phase 1 - Design and planning
- 2. Phase 2 - Implementation and file storage
- 3. Phase 3 - Pandas analysis and visualisation
- 4. Phase 4 - Testing and exception handling
- 5. Phase 5 - Report, demo and reproducibility
- 6. Limitations and future work
- 7. Conclusion
- Appendix A - Reproducible evidence
- Appendix B - File inventory

---


## Executive summary

TaskFlow is a single Python application for planning, tracking and reviewing personal tasks. It stores every record in a versioned JSON file, exposes full task management through a terminal menu, and turns the stored history into productivity metrics and labelled charts through a shared Pandas service layer. A Streamlit dashboard presents the same data and rules in a browser.

The submitted sample contains 60 fictional tasks across ten weeks. 36 tasks are completed, giving a 72.0% completion rate, an on-time rate of 80.6% and estimate accuracy of 78.4%. The automated suite contains 115 passing tests, including invalid input, boundary values, corrupt-file recovery and scripted end-to-end CLI sessions.

- One application, two interfaces: the terminal menu is the core app; the Streamlit dashboard reads the same service layer and JSON file.
- File storage is deliberately used: atomic JSON writes, rolling timestamped backups and a derived CSV export.
- Analysis is reproducible: every KPI and chart is generated from the records in data/tasks.json.
- Evidence is included: terminal traces, seven chart images, dashboard screenshots, a Markdown report and a Word report.


## 1. Phase 1 - Design and planning


### 1.1 Problem statement

Personal task lists usually fail in three ways: urgency is invisible, effort estimates are never compared with reality, and completed work is never reviewed. TaskFlow addresses all three with one record format, one set of rules and one analysis pipeline.

The guiding question is: which tasks should I focus on today, and what does my completion history say about how I plan and finish work?


### 1.2 Objectives and scope

- Create, read, update, complete and delete tasks with validated fields.
- Persist records safely in a human-readable JSON file with CSV exports.
- Provide search, filtering, sorting and a deadline-aware Focus Today list.
- Compute meaningful productivity metrics with Pandas and generate charts.
- Handle invalid input and damaged files without terminating the app.
- Prove behaviour with automated tests and reproducible output evidence.
- Keep the application local, dependency-light and easy to mark.

Out of scope: multi-user accounts, cloud sync, mobile notifications, calendar integration, recurring tasks and a database server. The assignment requires file storage, so JSON and CSV are the correct choices rather than a limitation.


### 1.3 Architecture

Both interfaces call the same TaskManager. Validation lives in the Task model, persistence lives in TaskRepository, and analytics/charts are pure functions over Task objects. That separation is what makes the CLI, dashboard, tests and report agree with each other.

```text

+---------------------+        +----------------------+
|  CLI (src/cli.py)   |        | Streamlit dashboard  |
|  menu + input loops |        | (dashboard.py)       |
+----------+----------+        +----------+-----------+
           |                              |
           +--------------+---------------+
                          v
              +-----------------------+
              |  TaskManager          |  CRUD, search, filter,
              |  (src/manager.py)     |  sort, focus, persistence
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
```


### 1.4 Task fields and validation

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| id | text | yes | Auto-generated T-0001; immutable |
| title | text | yes | 1-120 characters after trimming |
| description | text | no | Up to 500 characters |
| category | enum | yes | Study, Work, Personal, Health, Finance, Chores |
| priority | enum | yes | Critical, High, Medium, Low |
| status | enum | yes | Pending, In Progress, Completed, Cancelled |
| created_at | date | yes | ISO YYYY-MM-DD; defaults to today |
| due_date | date | yes | ISO date; cannot precede created_at |
| completed_at | date | conditional | Required for Completed; empty otherwise |
| estimated_minutes | integer | yes | 0-1440 |
| actual_minutes | integer | yes | 0-1440; logged on completion |
| tags | list | no | Up to 5 labels, each <=20 characters, deduplicated |
| notes | text | no | Up to 1000 characters |


### 1.5 Category logic

A task belongs to exactly one category so completion rates add up cleanly. Tags provide the finer-grained cross-cutting view.

| Category | What belongs there |
| --- | --- |
| Study | Assignments, revision, lectures, labs, capstone work |
| Work | Meetings, code review, documentation, applications |
| Personal | Errands, family, travel planning, admin |
| Health | Exercise, meals, sleep, appointments |
| Finance | Bills, budget, savings, reimbursements |
| Chores | Cleaning, laundry, groceries, repairs, backups |


### 1.6 Deadline-aware priority

Priority has two layers: the user's chosen priority weight, then an automatic escalation based on the due date. The second layer is what makes Focus Today useful without asking the user to rewrite priorities.

| Days until due | Effective priority | Reason |
| --- | --- | --- |
| Less than 0 | Critical | Task is overdue |
| 0 | Critical | Task is due today |
| 1-2 | One level higher, capped at Critical | Approaching deadline |
| 3 or more | User priority unchanged | Outside the urgency window |
| Completed / Cancelled | User priority unchanged | Terminal tasks are not escalated |

Worked example for 2 December 2026: a Low task due 28 November is Critical; a Medium task due 2 December is Critical; a Low task due 4 December becomes Medium; a High task due 20 December stays High; a completed Low task due 1 December stays Low.


### 1.7 Status lifecycle

```text

Pending ----> In Progress ----> Completed
   |               |
   +---------------+----------> Cancelled

Reopen: Completed -> Pending / In Progress (completed_at is cleared)
```

Completing a task sets completed_at and records actual minutes. Reopening clears completed_at so a record cannot claim contradictory data. Cancelled tasks stay in the file for auditability but are excluded from the completion-rate denominator.


### 1.8 Storage and recovery design

- data/tasks.json is the source of truth and carries a schema version.
- Before overwriting, the previous file is copied to data/backups/.
- Writes go to a temporary file, are flushed and fsynced, then atomically replace the live file with os.replace.
- The newest 10 backups are kept; older ones are pruned.
- A corrupt tasks.json is restored from the newest readable backup at startup and the recovery is reported to the user.
- data/tasks.csv and data/tasks_completed.csv are derived exports, never edited by the application, so they cannot diverge from the JSON.
- CSV files use UTF-8 with BOM so Microsoft Excel opens them correctly.

---


## 2. Phase 2 - Implementation and file storage


### 2.1 Module responsibilities

| Module | Responsibility |
| --- | --- |
| src/config.py | Paths, domain values, validation limits, colours |
| src/exceptions.py | TaskFlowError, ValidationError, StorageError, TaskNotFoundError |
| src/models.py | Task dataclass, normalisation, derived fields, serialisation |
| src/storage.py | Atomic JSON persistence, backups, corruption recovery, CSV export |
| src/manager.py | CRUD, search, filter, sort, focus, persistence rollback |
| src/analytics.py | Pandas report, KPIs, trends, streaks, insights |
| src/charts.py | Matplotlib figures and batch export |
| src/reports.py | ASCII tables, detail blocks, Markdown summary |
| src/cli.py | Terminal menu, prompts, validation loops, action dispatch |
| dashboard.py | Streamlit overview, task table, add form, analytics, exports |
| app.py | Launcher for the terminal application |


### 2.2 Task management features

- Add: title, description, category, priority, due date, estimate, tags and notes. IDs are assigned sequentially and cannot be edited.
- View: sort by effective urgency, due date, newest, title, category or status; escalated rows are marked with an asterisk.
- Search: case-insensitive across title, description, category, tags, notes and id.
- Filter: category, priority, status, overdue-only and due-within-days, with the option to exclude terminal tasks.
- Details: full record including derived effective priority and effort.
- Update: any user-editable field, with full re-validation on every edit.
- Complete: sets status and completed_at, logs actual minutes and reports whether the task was on time.
- Delete: requires explicit confirmation.
- Focus Today: top five open tasks by effective urgency, then due date.
- Export: JSON is always current; CSV, Markdown and PNG outputs are available from the CLI and the dashboard.


### 2.3 Terminal menu

| Option | Action |
| --- | --- |
| 1 | Add a task |
| 2 | View tasks with a sort choice |
| 3 | Search tasks |
| 4 | Filter tasks |
| 5 | Show task details |
| 6 | Update a task |
| 7 | Complete a task and log actual minutes |
| 8 | Delete a task with confirmation |
| 9 | Focus Today - top five open tasks |
| 10 | Productivity analysis and CSV/Markdown summary export |
| 11 | Generate all seven PNG charts |
| 12 | Export tasks.csv, metrics CSV and Markdown summary |
| 0 | Exit |


### 2.4 Streamlit dashboard

The dashboard in dashboard.py exposes the same service layer through five tabs: Overview, Tasks, Add task, Analytics and About. Sidebar filters and search apply to the task table. The Tasks tab can complete or delete a task; the Add task form writes through TaskManager; the Analytics tab displays KPIs, insights, breakdowns and charts; and the export buttons write the same evidence files as the CLI.


### 2.5 Sample records

The table below shows the first twelve records in urgency order from the 60-task sample. Effective priority comes from the deadline rule and may differ from the stored priority.

| ID | Title | Category | Effective | Status | Due | Est | Actual |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-0060 | Take out recycling | Chores | Critical | Completed | 2026-10-01 | 10m | 12m |
| T-0023 | Review pull request for login module | Work | Critical | Completed | 2026-10-06 | 40m | 42m |
| T-0046 | Doctor check-up | Health | Critical | Completed | 2026-10-08 | 60m | 78m |
| T-0009 | Build capstone project outline | Study | Critical | Completed | 2026-10-15 | 70m | 90m |
| T-0005 | Prepare data structures viva notes | Study | Critical | In Progress | 2026-11-21 | 80m | - |
| T-0014 | Debug the productivity capstone CLI | Study | Critical | Pending | 2026-11-22 | 100m | - |
| T-0056 | Grocery run for the week | Chores | Critical | In Progress | 2026-11-22 | 60m | - |
| T-0044 | Evening yoga and stretching | Health | Critical | Pending | 2026-11-24 | 30m | - |
| T-0007 | Practice SQL joins on sample database | Study | Critical | In Progress | 2026-11-25 | 45m | - |
| T-0029 | Update resume with new projects | Work | Critical | Pending | 2026-11-26 | 45m | - |
| T-0052 | File reimbursement claim | Finance | Critical | Completed | 2026-11-28 | 25m | 18m |
| T-0039 | Clean email inbox | Personal | Critical | Pending | 2026-11-29 | 35m | - |

---


## 3. Phase 3 - Pandas analysis and visualisation


### 3.1 Method

Every task is flattened into a typed Pandas DataFrame. Dates are parsed with pd.to_datetime, numeric fields are coerced to integers, and derived masks identify active, overdue, due-today and due-this-week tasks. The same report object supplies the CLI text, the Streamlit views, the CSV exports and every chart, which guarantees consistent numbers.


### 3.2 Headline metrics

| Metric | Value |
| --- | --- |
| Total tasks | 60 |
| Completed | 36 |
| Active | 14 |
| Overdue | 8 |
| Due today | 1 |
| Due this week | 3 |
| Completion rate | 72.0% |
| On-time rate | 80.6% |
| Overdue rate | 57.1% |
| Estimate accuracy | 78.4% |
| Average cycle time | 5.9 days |
| Planned time | 46h |
| Logged time | 27h 56m |
| Current streak | 1 day(s) |
| Longest streak | 4 day(s) |

The completion rate excludes cancelled tasks from the denominator, because a cancelled task was never expected to be finished. The overdue rate uses active tasks only. Estimate accuracy is 100% minus the mean absolute percentage error between planned and actual minutes for completed tasks with a non-zero estimate.


### 3.3 Automatically generated insights

- Completion rate is 72.0% (36 completed of 50 considered tasks).
- Completions are down 7% over the last four weeks; consider a lighter plan.
- 8 active task(s) are overdue and 1 is due today. Study accounts for 3 of them.
- Finance is the strongest category (100% complete), while Personal trails at 60%.
- Estimate accuracy is 78%; tasks are taking longer than planned, so add buffer time.
- Current completion streak: 1 day(s); longest streak: 4 day(s).
- Focus next on: Prepare data structures viva notes.

In this sample the strongest category is Finance (100%) and the weakest is Personal (60%). The most productive weekday is Wednesday (10 completions). These statements are computed from the data, not typed into the report, so they update when the records change.


### 3.4 Category breakdown

| Category | Total | Done | Active | Overdue | Rate | Planned | Logged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Study | 18 | 10 | 3 | 3 | 76.9% | 21h 10m | 13h 35m |
| Work | 11 | 7 | 3 | 1 | 70.0% | 8h 50m | 5h 53m |
| Personal | 11 | 6 | 4 | 2 | 60.0% | 5h 30m | 2h 56m |
| Health | 7 | 5 | 2 | 1 | 71.4% | 4h 25m | 3h 8m |
| Finance | 6 | 3 | 0 | 0 | 100.0% | 2h 15m | 38m |
| Chores | 7 | 5 | 2 | 1 | 71.4% | 3h 50m | 1h 46m |


### 3.5 Priority breakdown

| Priority | Total | Completed | Completion rate |
| --- | --- | --- | --- |
| Critical | 8 | 6 | 75.0% |
| High | 18 | 15 | 93.8% |
| Medium | 23 | 9 | 50.0% |
| Low | 11 | 6 | 75.0% |


### 3.6 Weekday pattern

| Weekday | Completed tasks |
| --- | --- |
| Monday | 2 |
| Tuesday | 7 |
| Wednesday | 10 |
| Thursday | 3 |
| Friday | 4 |
| Saturday | 4 |
| Sunday | 6 |


### 3.7 Weekly completion trend

| Week starting | Completed | Created | 4-week average |
| --- | --- | --- | --- |
| 2026-09-28 | 2 | 7 | 2.0 |
| 2026-10-05 | 5 | 6 | 3.5 |
| 2026-10-12 | 3 | 2 | 3.3 |
| 2026-10-19 | 1 | 5 | 2.8 |
| 2026-10-26 | 4 | 6 | 3.2 |
| 2026-11-02 | 6 | 5 | 3.5 |
| 2026-11-09 | 3 | 8 | 3.5 |
| 2026-11-16 | 4 | 6 | 4.2 |
| 2026-11-23 | 1 | 6 | 3.5 |
| 2026-11-30 | 5 | 0 | 3.2 |


### 3.8 Charts and interpretation

![Figure 1. Current status mix. Completed work dominates, while the open and cancelled slices show the work still in the pipeline.](../artifacts/plots/01_status_distribution.png)

*Figure 1. Current status mix. Completed work dominates, while the open and cancelled slices show the work still in the pipeline.*

![Figure 2. Ten-week completion trend with a four-week moving average. The line smooths week-to-week noise so the direction of travel is visible.](../artifacts/plots/02_weekly_completion.png)

*Figure 2. Ten-week completion trend with a four-week moving average. The line smooths week-to-week noise so the direction of travel is visible.*

![Figure 3. Category performance. Bars compare completion rate, with overdue counts shown alongside so a high rate cannot hide risk.](../artifacts/plots/03_category_performance.png)

*Figure 3. Category performance. Bars compare completion rate, with overdue counts shown alongside so a high rate cannot hide risk.*

![Figure 4. Weekday productivity. Completion dates reveal which days actually finish work, which is more useful than which days feel busy.](../artifacts/plots/04_weekday_productivity.png)

*Figure 4. Weekday productivity. Completion dates reveal which days actually finish work, which is more useful than which days feel busy.*

![Figure 5. Completion rate by priority. It tests whether urgent work is really the work that gets finished.](../artifacts/plots/05_priority_completion.png)

*Figure 5. Completion rate by priority. It tests whether urgent work is really the work that gets finished.*

![Figure 6. Planned versus actual effort per completed task. Points above the diagonal took longer than planned.](../artifacts/plots/06_estimate_vs_actual.png)

*Figure 6. Planned versus actual effort per completed task. Points above the diagonal took longer than planned.*

![Figure 7. Combined dashboard: all six analytical views assembled from the same metrics used by the CLI and the Streamlit app.](../artifacts/plots/07_dashboard.png)

*Figure 7. Combined dashboard: all six analytical views assembled from the same metrics used by the CLI and the Streamlit app.*

Together the charts answer the guiding question. The deadline-aware priority rule decides what to do today; the weekly trend, weekday pattern and effort scatter explain how realistic the plan is; and the category and priority views show where work is actually being finished.

---


## 4. Phase 4 - Testing and exception handling


### 4.1 Test strategy

The suite uses pytest with isolated temporary repositories, so no test touches the submitted data files. Each layer is tested independently and the CLI is also tested end to end with scripted keyboard input.

| Test file | Cases | Focus |
| --- | --- | --- |
| tests/test_models.py | 39 | Field validation, boundaries, derived priority, serialisation, search |
| tests/test_storage.py | 14 | Atomic writes, backups, corrupt recovery, CSV export, versioning |
| tests/test_manager.py | 22 | CRUD, search, filter, sort, focus, rollback on save failure |
| tests/test_analytics.py | 14 | KPI arithmetic, empty data, trends, streaks, insights, exports |
| tests/test_reports.py | 6 | ASCII tables, detail blocks, Markdown summary |
| tests/test_cli.py | 13 | Scripted add / update / complete / delete / filter / errors |
| tests/test_docx_writer.py | 4 | DOCX package structure, image dimensions, missing image |
| tests/test_pdf_writer.py | 3 | Typography safety, markup escaping, complete PDF output |
| Total | 115 | All passing |


### 4.2 Test run evidence

```text
Phase 4 evidence - automated test suite
Captured: 2026-12-03 14:11:44
Command: python scripts/run_tests.py
Interpreter: 3.11.9 (C:\Users\HP\AppData\Local\Programs\Python\Python311\python.exe)
Duration: 6.28 s
Exit code: 0
========================================================================

........................................................................ [ 62%]
...........................................                              [100%]
115 passed in 4.64s
```


### 4.3 Invalid and boundary inputs

| Input problem | Handling |
| --- | --- |
| Empty or >120-character title | ValidationError; the field prompt is repeated |
| Unknown category / priority / status | Valid options are listed and the prompt repeats |
| Malformed date or due before creation | Explain YYYY-MM-DD and retry |
| Negative or >1440 minutes | Explain the 0-1440 range and retry |
| Missing task id | TaskNotFoundError shown as 'No task found with id ...' |
| Corrupt JSON | Newest readable backup restored automatically |
| Disk write failure | In-memory change rolled back and StorageError shown |
| Unexpected exception | Traceback logged to logs/taskflow.log; short message shown |


### 4.4 Graceful error handling transcript

```text
  [ERROR] Invalid option. Choose a number from the menu.
  [ERROR] No task found with id 'T-9999'.
  [ERROR] title: cannot be empty.
  [ERROR] 'xyz' is not a valid choice.
  [ERROR] expected a date in YYYY-MM-DD format, got 'bad-date'. Try again (e.g. 2026-12-31).
  [ERROR] Please enter a whole number.
  [OK] Added T-0061: Error handling demo (due 2026-12-31, Medium).
  [ERROR] No task found with id 'T-9999'.
```


### 4.5 Corrupt-file recovery transcript

```text
Corrupted file: tasks.json
Calling repository.load() ...
Recovery message: tasks.json was corrupt (invalid JSON (Expecting value)); restored tasks_20261203_141143_572671.json.
Recovered tasks: 1 -> ['Finish DBMS normalization assignment']
Backups available: ['tasks_20261203_141143_572671.json']
File is valid JSON again: True
```

The recovery path is also covered by automated tests, so the transcript is evidence of behaviour rather than a one-off manual demonstration.

---


## 5. Phase 5 - Report, demo and reproducibility


### 5.1 How to run

```text

python -m venv .venv
.\.venv\Scripts\Activate.ps1      # Windows PowerShell
pip install -r requirements.txt

python app.py                       # terminal application
streamlit run dashboard.py          # web dashboard
python -m pytest -q                 # 115 automated tests

python scripts/generate_seed.py --reset
python scripts/capture_evidence.py
python scripts/run_tests.py
python scripts/capture_cli_screenshots.ps1   # Windows Terminal captures
python scripts/build_report.py               # Markdown + DOCX + PDF
```


### 5.2 Deliverables and evidence

| Deliverable | Location |
| --- | --- |
| Source code | src/, dashboard.py, app.py |
| Sample records (JSON) | data/seed_tasks.json, data/tasks.json |
| Derived spreadsheet exports | data/tasks.csv, data/tasks_completed.csv |
| Charts | artifacts/plots/*.png |
| Metric exports | artifacts/reports/*.csv, productivity_summary.md |
| Design document | docs/01_design.md |
| Report | docs/CAPSTONE_REPORT.md, docs/REPORT.docx, docs/REPORT.pdf |
| Terminal traces | docs/traces/*.txt |
| Screenshots | docs/screenshots/*.png (real browser and terminal captures) |
| Tests | tests/, conftest.py |


### 5.3 Rubric mapping

| Phase | Marks | Evidence in this submission |
| --- | --- | --- |
| Design | 20 | docs/01_design.md; Sections 1 and 5 of this report |
| CRUD and file storage | 20 | src/cli.py, src/manager.py, src/storage.py; traces 01-03 |
| Pandas analysis and charts | 20 | src/analytics.py, src/charts.py, artifacts/, Figures 1-7 |
| Testing and exception handling | 20 | 115 pytest cases; traces 06-08; Section 4 |
| Final report and demo | 20 | README, this report, REPORT.docx/PDF, screenshots and traces |


### 5.4 Interface screenshots

![Figure 8. Streamlit Overview tab with KPIs, trend, status mix and Focus Today.](../docs/screenshots/dashboard_overview.png)

*Figure 8. Streamlit Overview tab with KPIs, trend, status mix and Focus Today.*

![Figure 9. Streamlit Analytics tab with KPI table, breakdowns and charts.](../docs/screenshots/dashboard_analytics.png)

*Figure 9. Streamlit Analytics tab with KPI table, breakdowns and charts.*

![Figure 10. Real Windows Terminal capture of a task search and the matching table.](../docs/screenshots/cli_tasks.png)

*Figure 10. Real Windows Terminal capture of a task search and the matching table.*

![Figure 11. Real Windows Terminal capture of the productivity analysis.](../docs/screenshots/cli_analytics.png)

*Figure 11. Real Windows Terminal capture of the productivity analysis.*


## 6. Limitations and future work

- Single-user and local-only by design; no authentication or cloud sync.
- JSON is not a concurrent multi-writer store; a desktop database would be needed if several processes edited the same file.
- No recurring tasks, reminders or calendar integration yet.
- Charts are static PNGs; an interactive plotting layer could be added later.
- Future work: recurring tasks, CSV import, tag autocomplete, calendar export, a REST API and optional encrypted cloud backup.


## 7. Conclusion

TaskFlow meets the five capstone phases in one coherent application. It implements validated task management with reliable file storage, turns the stored records into Pandas analytics and labelled charts, proves behaviour with a substantial automated suite, handles invalid and damaged data gracefully, and documents every deliverable with reproducible evidence. The result is not a collection of unrelated scripts: the CLI, dashboard, analytics, tests and report all use the same task model and service layer.

---


## Appendix A - Reproducible evidence

Every transcript below was generated by scripts/capture_evidence.py, and the test transcript by scripts/run_tests.py. Each runs against a temporary copy of the sample data where appropriate, so capturing evidence never changes the submitted records.

| File | What it proves |
| --- | --- |
| docs/traces/01_menu_and_view.txt | Menu, task table and Focus Today |
| docs/traces/02_add_update_complete.txt | Add, update and complete workflow |
| docs/traces/03_search_filter.txt | Search and filtering |
| docs/traces/04_analytics.txt | Productivity metrics and insights |
| docs/traces/05_charts.txt | Chart generation |
| docs/traces/06_error_handling.txt | Invalid, missing and boundary inputs |
| docs/traces/07_storage_recovery.txt | Corrupt-file recovery |
| docs/traces/08_test_run.txt | Full test suite result |


### Add, update and complete excerpt

```text
  [OK] Added T-0061: Prepare capstone demo (due 2026-12-09, High).
  [OK] Updated T-0061. Effective priority: Critical.
  [OK] Completed T-0061 on 2026-12-03 (on time).
```


## Appendix B - File inventory

| File | Purpose |
| --- | --- |
| app.py | Terminal application launcher |
| dashboard.py | Streamlit dashboard |
| conftest.py | Shared pytest fixtures |
| requirements.txt | Runtime and test dependencies |
| README.md | Setup, usage, structure and rubric map |
| docs/01_design.md | Phase 1 design document |
| docs/02_rubric_mapping.md | Phase-by-phase evidence map |
| docs/03_demo_script.md | Five-to-seven minute demo plan |
| src/config.py | Paths and domain configuration |
| src/models.py | Task validation and derived values |
| src/storage.py | Atomic JSON, backups and CSV export |
| src/manager.py | CRUD, search, filter, sort, focus |
| src/analytics.py | Pandas metrics and insights |
| src/charts.py | Matplotlib chart builders |
| src/reports.py | Text and Markdown renderers |
| src/docx_writer.py | Dependency-free DOCX package writer |
| src/cli.py | Menu-driven terminal interface |
| scripts/generate_seed.py | Deterministic 60-task sample generator |
| scripts/capture_evidence.py | Terminal trace generator |
| scripts/run_tests.py | Test transcript generator |
| scripts/capture_cli_screenshots.ps1 | Real Windows Terminal screenshot capture |
| scripts/build_report.py | Report generator |


---

*Report generated on 2026-12-03 from data/tasks.json by `python scripts/build_report.py`.*
