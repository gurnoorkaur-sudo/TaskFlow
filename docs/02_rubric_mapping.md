# Rubric mapping â€” TaskFlow (100 marks)

This document points a marker directly at the evidence for each phase of the
capstone. The same mapping appears in Section 5.3 of the generated report.

| Phase | Marks | Requirement | Evidence |
| --- | ---: | --- | --- |
| **1. Design and planning** | 20 | Problem definition, users, scope, architecture, field dictionary, category logic, priority rules, storage design, expected outputs | [`docs/01_design.md`](01_design.md), report Sections 1 and 5, `README.md` architecture/table sections |
| **2. CRUD and file storage** | 20 | Add, view, update, complete and delete tasks; persistent storage; search/filter; sample records; validation | `src/cli.py`, `src/manager.py`, `src/storage.py`, `src/models.py`, `data/tasks.json`, `data/tasks.csv`; traces 01â€“03 |
| **3. Pandas analysis and charts** | 20 | Load stored data, compute meaningful metrics, visualise results, explain findings | `src/analytics.py`, `src/charts.py`, `artifacts/plots/*.png`, `artifacts/reports/*`, report Section 3 |
| **4. Testing and exception handling** | 20 | Valid, invalid and boundary cases; graceful failures; reproducible test evidence | `tests/` (115 passing cases), `conftest.py`, `docs/traces/06_error_handling.txt`, `docs/traces/07_storage_recovery.txt`, `docs/traces/08_test_run.txt` |
| **5. Final report and demo** | 20 | README, setup instructions, report (DOCX + minimal-colour PDF), real screenshots, output traces, coherent demo | `README.md`, `docs/CAPSTONE_REPORT.md`, `docs/REPORT.docx`, `docs/REPORT.pdf`, `docs/screenshots/*`, `docs/traces/*`, `docs/03_demo_script.md` |

## Phase 1 evidence

- Problem statement and guiding question: `docs/01_design.md` Â§1.
- User table and use cases: Â§2.
- Scope and out-of-scope items: Â§3.
- Architecture diagram and user flow: Â§4.
- Complete field dictionary: Â§5.
- Category logic: Â§6.
- Deadline-aware priority rules with worked examples: Â§7.
- Status lifecycle: Â§8.
- JSON schema, atomic writes, backups, recovery and CSV export: Â§9.
- Expected outputs table: Â§10.
- Validation/error matrix and success criteria: Â§11â€“12.

## Phase 2 evidence

| Requirement | Implementation | Demonstration |
| --- | --- | --- |
| Add a task | `TaskManager.add_task`, CLI option 1, Streamlit Add task tab | `docs/traces/02_add_update_complete.txt` |
| View / sort tasks | `TaskManager.sort_tasks`, CLI option 2 | `docs/traces/01_menu_and_view.txt` |
| Search | `Task.matches`, CLI option 3 | `docs/traces/03_search_filter.txt` |
| Filter | `TaskManager.filter_tasks`, CLI option 4 | `docs/traces/03_search_filter.txt` |
| Update | `TaskManager.update_task`, CLI option 6 | `docs/traces/02_add_update_complete.txt` |
| Complete | `TaskManager.complete_task`, CLI option 7 | `docs/traces/02_add_update_complete.txt` |
| Delete | `TaskManager.delete_task`, CLI option 8, confirmation required | `tests/test_cli.py`, `tests/test_manager.py` |
| File storage | `TaskRepository.save`, atomic replace, JSON + CSV | `data/tasks.json`, `data/tasks.csv`, `tests/test_storage.py` |
| Focus today | Effective priority + due date ordering, CLI option 9 | `docs/traces/01_menu_and_view.txt` |

## Phase 3 evidence

- Pandas DataFrame preparation: `tasks_to_frame` in `src/analytics.py`.
- KPI calculations: completion, overdue, on-time, estimate accuracy, cycle time,
  planned/actual minutes, streaks, weekly trend.
- Breakdowns: category, priority, weekday, status.
- Automatic written insights: `_build_insights`.
- Four key charts: `artifacts/plots/01_status_distribution.png`, `02_weekly_completion.png`, `03_category_performance.png`, `05_priority_completion.png`.
- Derived tables: `artifacts/reports/metrics_summary.csv`,
  `category_summary.csv`, `priority_summary.csv`, `weekly_trend.csv`,
  `productivity_summary.md`.
- Narrative interpretation: report Section 3.8.

## Phase 4 evidence

| Test area | File | Cases |
| --- | --- | ---: |
| Model validation, boundaries, derived values | `tests/test_models.py` | 39 |
| Storage, backups, corruption recovery, CSV | `tests/test_storage.py` | 14 |
| CRUD, search, filter, sort, rollback | `tests/test_manager.py` | 22 |
| Analytics arithmetic and insights | `tests/test_analytics.py` | 14 |
| Reports and Markdown export | `tests/test_reports.py` | 6 |
| Scripted end-to-end CLI sessions | `tests/test_cli.py` | 13 |
| DOCX package writer | `tests/test_docx_writer.py` | 4 |
| Minimal-colour PDF writer | `tests/test_pdf_writer.py` | 3 |
| **Total** | | **115** |

Invalid and boundary examples include empty titles, maximum title lengths,
unknown enum values, malformed dates, due-before-creation, 0/1440/-1/1441
minutes, too many tags, unknown task ids, corrupt JSON, missing backups, a
newer schema version, and a simulated disk-write failure.

## Phase 5 evidence

- Setup and usage: `README.md` (quick start, menu guide, sample data, structure,
  reproducibility commands, rubric mapping).
- Full report: `docs/CAPSTONE_REPORT.md`, `docs/REPORT.docx` and the
  minimal-colour `docs/REPORT.pdf`.
- Design document: `docs/01_design.md`.
- Screenshots: `docs/screenshots/dashboard_overview.png`,
  `dashboard_analytics.png`, `cli_tasks.png`, `cli_analytics.png`.
- Reproducible traces: `docs/traces/01_menu_and_view.txt` through
  `08_test_run.txt`.
- Demo plan: `docs/03_demo_script.md`.

## Reproduce everything

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/generate_seed.py --reset
python scripts/capture_evidence.py
python scripts/run_tests.py
python scripts/capture_cli_screenshots.ps1
python scripts/build_report.py
```

