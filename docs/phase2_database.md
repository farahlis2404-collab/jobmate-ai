# Phase 2 completion report: SQLite database

Written for: the JobMate developer (the project owner) and anyone reviewing the Phase 2 work before Phase 2.5 (FastAPI).

## Status

Phase 2 is implemented and verified against the migrated real data. FastAPI and React were not started.

## What changed

**New database layer (`src/db/`)**
- `database.py`: database URL (`JOBMATE_DB_URL`, default `sqlite:///data/jobmate.db`), engine with `PRAGMA foreign_keys=ON`, `session_scope()` (commit or rollback), `init_db()`, schema version guard (refuses a newer DB).
- `models.py`: SQLAlchemy 2.x ORM models (see schema below).
- `repositories.py`: repository layer. `UserRepository`, `ProfileRepository`, `ApplicationRepository`, `JobRepository`, `SavedJobRepository`, `ResumeRepository`. All database access goes through these.
- `stores.py`: `DbApplicationStore(owner_email)`, the adapter that lets the existing tracker use the database.
- `json_import.py`: one-off JSON-to-SQLite migration (`python -m src.db.json_import [--owner EMAIL] [--force-applications]`). Idempotent. Source files are not modified.

**Service layer (`src/services/`, no Streamlit imports)**
- `profiles.py`: `save_profile`, `load_profile`, `profile_names`, `profile_history`, `load_latest_profile`, `canonical_name`.
- `profile_export.py`: writes a profile to `outputs/profiles/` for the file-based AI workflows.
- `user_library.py`: `record_resume`, `list_resumes`, `save_job`, `list_saved_jobs`.

**Auth (`src/auth/users.py`)**: rewritten to use the database. `create_account`, `verify_login`, `normalise_email`, `validate_new_account`. Passwords use PBKDF2-HMAC-SHA256, 200,000 iterations, 16-byte salt. The stored format is unchanged, so migrated accounts keep their existing hashes. Accounts with no password cannot log in.

**Tracker (`src/tools/application_tracker.py`)**: `ApplicationStore` protocol with `JsonFileStore` (legacy CLI) and the DB store. `ApplicationTracker` accepts either.

**Per-owner isolation**
- `src/ui/owner_context.py` (new): `current_owner()`, `owner_tracker_store()`.
- `src/workflows/application_memory_workflow.py`: Chroma collection name is per owner (`appmem_<sha256(email)[:12]>`), so memory retrieval cannot cross accounts.
- `src/tools/react_tools.py`: when a store is set, LLM-provided tracker paths are ignored, so the agent cannot redirect writes to another file.
- `src/workflows/react_workflow.py`: new `tracker_store` parameter.

**UI wiring**: `src/ui/page_views.py`, `job_finder.py`, `application_tracker_view.py`, `workspace_pages.py`, `streamlit_app.py` (calls `init_db()` after `load_dotenv()`). The visible tracker-path inputs were removed. Settings now says data is stored in the JobMate database.

**Other**
- `requirements.txt`: `sqlalchemy>=2.0,<3.0`.
- `.gitignore`: `data/*.db`, `data/*.db-*`, `.coverage` (`.env`, `data/users.json`, `data/profiles/*`, `data/uploads/*`, `data/applications.json`, `outputs` were already ignored).

## Database schema (schema version 1)

| Table | Key columns |
|---|---|
| `schema_version` | version, applied_at |
| `users` | id, email (unique), password_hash, salt (nullable) |
| `profiles` | id, owner_id, name; unique (owner_id, name) |
| `profile_versions` | id, profile_id, data (JSON text), created_at |
| `resumes` | id, owner_id, file path, created_at |
| `jobs` | id, owner_id, job fields |
| `saved_jobs` | id, owner_id, job_id; unique (owner_id, job_id) |
| `applications` | id, owner_id, app_id (unique per owner), job_id (nullable), company, role, status, match_score, output paths, position, notes (JSON text), extra (JSON text for unknown keys), created_at, updated_at |
| `application_events` | id, owner_id, application_id, event_type (`created`, `status_changed`, `details_updated`), detail, created_at |

Dates are text in `YYYY-MM-DD HH:MM:SS`. Foreign keys are enforced per connection. Inspect with DBeaver at `data/jobmate.db`.

## Migration results

Backup taken first to `outputs/backups/pre-phase2/` (users.json, applications.json, profiles/).

Run with the only existing account, `farah@test.com`:
- Account: password hash and salt identical to `users.json`.
- Applications: 2 imported, same ids, order and fields.
- Profile versions: 7 added. 3 were already present on re-run, so they were deduplicated.
- Second run added nothing and reported "already has 2 applications", as intended.

Live database (`data/jobmate.db`, schema 1): users 1, profiles 3, profile_versions 7, applications 2, application_events 2, resumes 0, jobs 0, saved_jobs 0.

## Verification

**Tests**
- Full suite excluding two modules: **185 passed** (61.9 s).
- Coverage earlier in this phase: 62% (up from 55%). Target is 80%, not yet reached.
- **Two modules cannot be collected in this environment:** `tests/test_chroma_retriever.py` and `tests/test_react_agent.py`. They call the live OpenAI API at import and fail with `401 Invalid API Key`. This is the key in `.env`, not a code change in this phase. The key needs to be replaced in `.env` (never paste it in chat) before those two can run.

**Real app check (Playwright, Edge, real `data/jobmate.db`, signed in as farah@test.com)**
- Applications: both migrated records show with company, role, updated date, match score and status.
- Overview: next-action card, interview count 1, profile completeness 50%, today's actions and recent activity all read from the database.
- The "Page not found" dialog on the Overview capture comes from the screenshot launcher's query string, not the app.

## Known gaps and risks

1. Coverage is 62%, below the 80% target.
2. The two modules above cannot run until the OpenAI key is fixed.
3. Legacy files remain on disk: `data/applications.json`, `data/profiles/`, `data/users.json`. The app no longer reads them. Delete them only after you confirm login and data look right. `data/users.json` holds password hashes.
4. `profile_manager.py` file functions and the `ApplicationTracker(path)` JSON store remain for the CLI and older tests.
5. Saved Jobs and Activity still read the `applications` table. The `saved_jobs` and `application_events` tables are written only in store tests, not from the pages yet (planned for Phase 3).
6. Jobs table is created but not written. Resumes are written on upload.
7. "Use local path" options for the agent profile and `analyze_job` can still read server files. This is safe for local use only and must be locked down before public hosting.
8. The demo account has no password row, so it cannot sign in with a password. Demo data is created lazily.
9. `tests/test_application_tracker_details.py` was overwritten in Phase 1; its original content is lost.

## Verification update (latest)

Supersedes the test numbers above.

**Test suite (offline):** 218 passed, 0 failed, coverage **74%** (target 80%).
Run with `python -m pytest -q`. Live API tests are skipped by default (see below).

**Coverage gaps still below 80%**
- `ui/page_views.py` 60%, `ui/job_finder.py` 61%: UI branches not yet exercised.
- `workflows/job_analysis_workflow.py` 46%, `agents/react_agent.py` 14%, `tools/react_tools.py` 19%: agent paths that need LLM mocks.
- `cli.py`, `main.py` 0%: command-line entry points.

**Live API tests (separated)**
- `tests/test_chroma_retriever.py` and `tests/test_react_agent.py` are scripts, not pytest tests. They call the OpenAI API when imported, so pytest failed during collection with HTTP 401 (rejected key in `.env`).
- `tests/conftest.py` now skips them unless `JOBMATE_LIVE_TESTS=1`. Offline runs never need a key.
- To run them after the key is replaced: `$env:JOBMATE_LIVE_TESTS="1"; python -m pytest tests\test_chroma_retriever.py tests\test_react_agent.py -q`. These make paid API calls.

**Bug fixed in this pass**
- `workflows/application_memory_workflow.py`: in `embedding` mode, retrieval sat inside the OpenAI branch, so mock embeddings raised `NameError`.
- `tools/embedding_application_retriever.py` and `tools/chroma_application_retriever.py`: when an account had no applications, `build_documents()` reloaded records from the path argument, which was a store object. This produced `_path_isfile: ... not DbApplicationStore`. Fixed with a `_records_supplied` flag.

**Connection hygiene**
- Database engines are now tracked and disposed after each test (`dispose_engines()`). This removed the unclosed-SQLite ResourceWarnings.

**New tests added (meaningful, no mock-only assertions on empty results)**
- Application management: status change persists to the database, status filter, empty state (`test_application_tracker_view.py`).
- Saved Jobs and Activity: only the signed-in account's rows, newest first, empty states (`test_saved_jobs_activity.py`).
- Authentication and isolation: per-account memory keys, embedding search never returns another account's applications (`test_memory_workflow.py`).
- Existing AI workflows, offline with mock LLM: job analysis writes report and tracker record; resume profile writes JSON with contact details; memory query modes (`test_job_analysis_workflow.py`, `test_memory_workflow.py`, `test_resume_profile_workflow.py`).
- JSON migration CLI: imports account and applications, second run adds nothing (`test_json_import_cli.py`).
- Document loading and material validation (`test_document_loading.py`, `test_material_validator.py`).

**Browser verification (earlier in this phase, real `data/jobmate.db`, signed in as farah@test.com)**
- Applications page: both migrated records show with company, role, updated date, match score and status.
- Overview page: next-action card, interview count 1, profile completeness 50%, today's actions and recent activity render from the database.
- The "Page not found" dialog seen on an earlier capture came from the screenshot launcher's URL, not the app.
- Not re-captured after the retriever and engine changes above. Those changes do not touch these pages, and the page tests cover them.

**Database schema and relationships**
- `users` 1 → many `profiles` → many `profile_versions`.
- `users` 1 → many `applications` (unique `app_id` per owner) → many `application_events`.
- `users` 1 → many `resumes`, `saved_jobs` (unique owner + job), `jobs`.
- Foreign keys enforced on every connection.

**JSON migration validation**
- Account password hash and salt identical to the source file.
- 2 applications imported with identical ids and fields. 7 profile versions imported, duplicates skipped on re-run.
- Second run adds nothing. Source JSON files are not modified.

**User data isolation**
- Each account reads and writes only its own rows (repository queries are scoped by owner id).
- Same application id in two accounts does not collide.
- Vector memory uses a per-account key, so retrieval cannot cross accounts.
- The agent cannot redirect tracker writes to another file when a store is set.

**Known issues**
1. Coverage 74%, below the 80% target. Remaining gaps are listed above.
2. Live API tests cannot run until a valid key is in `.env`.
3. Legacy `data/applications.json`, `data/profiles/`, `data/users.json` remain on disk. Delete only after you confirm login works. `users.json` holds password hashes.
4. Saved Jobs and Activity read the `applications` table. `saved_jobs` and `application_events` are written only in store tests, not from the pages.
5. The `jobs` table is created but not written. Resumes are written on upload.
6. "Use local path" options for the agent profile and `analyze_job` can still read server files. Safe for local use only.
7. The traceback from the earlier `page_dashboard` crash (`_path_isfile ... DbApplicationStore`) does not reproduce with current code. Restart the Streamlit server to clear stale modules, then confirm the Overview page loads.

## Final testing report (supersedes the figures above)

**Tests:** 282 passed, 0 failed, 0 errors (offline suite, about 65 s).
**Coverage:** 84% total against the 80% target.

| Package | Statements | Missed | Coverage |
|---|---|---|---|
| `src/auth` | 40 | 0 | 100% |
| `src/db` | 451 | 10 | 98% |
| `src/ui` | 1256 | 146 | 88% |
| `src/services` | 74 | 9 | 88% |
| `src/tools` | 779 | 139 | 82% |
| `src/agents` | 721 | 156 | 78% |
| `src/utils` | 112 | 29 | 74% |
| `src/workflows` | 271 | 116 | 57% |

Requested modules: `react_tools` 99%, `react_agent` 99%, `page_views` 81%, `job_finder` 92%, `cli` 88%, `main` 89%.

**Live API tests:** `test_chroma_retriever.py` and `test_react_agent.py` are excluded by default. They run only with `JOBMATE_LIVE_TESTS=1` and a valid key in `.env`. No test in the default run calls a paid API.

**Browser verification (this pass):**
- Server restarted from the current code against a scratch copy of `data/jobmate.db`. The copy's password for `farah@test.com` was set to a throwaway value. The real database and its password were not changed.
- Login through the real form: signed in as `farah@test.com`.
- Overview: no error elements, shows next action, interview count 1, profile completeness 50%, today's actions and recent activity. The previous `page_dashboard` crash does not reproduce.
- Applications: no error elements. Both migrated applications are listed.
- Saved Jobs: no error elements. Empty state shown, as expected, because no record has status `interested`.
- Activity: no error elements. Two rows from SQLite, newest first.
- Screenshots: `scratchpad/v02b_overview.png`, `v03_applications.png`, `v04_saved_jobs.png`, `v05_activity.png`.
- Wrong-password rejection is covered by the unit test `verify_login` in `tests/test_users.py`, not by the browser.

**Bugs fixed in this pass:**
- `src/main.py`: trailing commas made several settings tuples, and the workflow was called with shifted positional arguments. `save_application` was always truthy, so every run tried to save. The entry point now uses keyword arguments.
- `application_memory_workflow.py`: embedding mode raised `NameError` when mock embeddings were used.
- `embedding_application_retriever.py` and `chroma_application_retriever.py`: an account with no applications reloaded records from the store object as if it were a path. This is the `_path_isfile ... DbApplicationStore` error.
- Test isolation: database engines are now disposed after each test, which removed the ResourceWarnings.

**New test files:** `test_react_tools.py`, `test_react_agent_loop.py`, `test_cli.py`, `test_main_entry.py`, `test_page_views_ui.py`, `test_job_finder_ui.py`, `test_application_tracker_view.py`, `test_saved_jobs_activity.py`, `test_memory_workflow.py`, `test_job_analysis_workflow.py`, `test_resume_profile_workflow.py`, `test_json_import_cli.py`, `test_document_loading.py`, `test_material_validator.py`.

**Remaining known issues:**
1. `src/cli.py` `update-status` accepts `interviewing`, `followed_up` and `closed`, but the UI uses `interview`, `offer` and so on. The two lists disagree. Not changed in this pass because it is business logic. Needs a decision on the canonical status list.
2. `src/ui/page_views.py` uses `use_container_width`, which is deprecated in Streamlit. Harmless now, but it will need changing before a Streamlit upgrade.
3. `workflows/job_analysis_workflow.py` is 46% covered. The LLM-matcher and material-generation branches are untested.
4. `tools/chroma_application_retriever.py` is 17% covered. Its Chroma path writes to `data/chroma_db`, so it needs a temporary directory before more tests can be added safely.
5. Live OpenAI tests have not been run. They need a valid key and explicit approval because they cost money.
6. Legacy `data/applications.json`, `data/profiles/` and `data/users.json` remain on disk. Delete after you confirm login with your own password.
7. Saved Jobs and Activity still read the `applications` table. The `saved_jobs` and `application_events` tables are not written from the pages.

## Final Phase 2 report (status, Saved Jobs, Activity)

This section supersedes the earlier verification and remaining-issue lists.

### Status and schema

- **Canonical statuses** (`src/tools/application_status.py`, the only list used by UI, CLI, database and workflows): `interested`, `applied`, `followed_up`, `interviewing`, `offer`, `rejected`, `withdrawn`.
- **Legacy mapping:** `interview` becomes `interviewing`. `closed` becomes `withdrawn`. Unknown values are kept unchanged and listed in the report, never silently rewritten.
- **Where it is enforced:** the tracker and the database store normalise every write. JSON import goes through the same store.
- **Schema version 2** (`src/db/database.py`). `init_db()` runs the migration when it finds an older version, records the steps, and refuses a newer version. The migration is idempotent.
- **New column:** `jobs.job_key`, with a unique index on `(owner_id, job_key)`. A posting with a link is keyed by its normalised link (`src/tools/job_identity.py`). A posting without a link gets its own random key, so it never collides at database level.

### Saved Jobs (reads `saved_jobs`, not application status)

- Save from the Saved Jobs form (company, role, optional link and description) or from **Save this job** in Find Jobs results.
- View: the list reads `saved_jobs` joined to `jobs`, most recently saved first.
- Remove: unsaves only this account's job. The posting row stays, so saving it again reuses it.
- Duplicates (updated):
  - **Definite duplicate:** the same normalised link (case of scheme and host, fragment, trailing slash and `utm_*` parameters ignored). Saving it again returns the existing job and shows "already in your saved list". The database also refuses a second row with the same link key.
  - **Possible duplicate:** no link, and the same company and role as a saved job (ignoring case and extra spaces). The job is not saved yet. The page shows the existing job and asks "Is this a different opportunity?", with **Save as a different job** and **Cancel** buttons. Confirming saves a separate row.
  - Same company and a different role is never a duplicate.
  - The duplicate check only looks at this account's saved jobs.
  - Saving a job without a company or role is refused.
- Isolation: each account has its own posting rows. The same posting saved by two accounts is stored separately.
- The Overview "Saved jobs" figure now comes from `saved_jobs`, not from `interested` applications.

### Activity (reads `application_events`)

- Events recorded: `created`, `status_changed` (old -> new), `details_updated` (which of company, role or notes changed). Saving without changes records nothing.
- Display: newest first, with readable labels, company and role. Limited to 100 rows on the Activity page.
- Overview "Recent activity" reads the same `application_events` table, newest first, limited to the latest 5 events. It uses the shared formatter `src/tools/activity_feed.py`.
- Isolation: events are filtered by owner. Another account's events never appear on either page.

### Migration of the real database

- Backup taken first: `outputs/backups/pre-phase2-statuses/jobmate.db`.
- Result: schema 1 -> 2. `interview -> interviewing`: 1 row. `closed -> withdrawn`: 0 rows.
- Records preserved: 2 applications, 2 events, 7 profile versions, 3 profiles, 1 user. `saved_jobs` and `jobs` are empty.
- The migration did not write `status_changed` events for the rewritten row, because it is a data correction, not a user action.
- Legacy JSON files were not touched. `data/applications.json` still contains `interview` and will be normalised only if re-imported.

### Tests

- Full offline suite (after the duplicate and Overview changes): **339 passed, 0 failed**, run with `python -m pytest -q --cov=src`. Live OpenAI tests stay excluded.
- Coverage: **85%** (target 80%). `db` 98-100%, `auth` 100%, `services` 82-100%, `ui` 81-98% by module, `tools` 83%+ on the Phase 2 modules, `workflows` 57% (see known issues).
- Test files for this round:
  - `test_job_identity.py`: link normalisation and company/role matching.
  - `test_saved_jobs_service.py`: definite duplicates, possible duplicates, confirmation, different roles, isolation, database refusal for the same link key.
  - `test_saved_jobs_activity.py`: the form shows the warning, confirm saves both jobs, cancel saves nothing.
  - `test_job_finder_ui.py`: Save this job asks before saving a possible duplicate.
  - `test_activity_feed.py`: event rows, labels and order.
  - `test_overview_activity.py`: Overview lists the latest 5 application events first and never shows another account's events.
  - `test_overview_stats.py`: the application-based `recent_activity` tests were removed with the function.
- Earlier files still apply: `test_application_status.py`, `test_activity_events.py`.

### Browser verification after the duplicate and Overview changes (2 runs, scratch copy only)

Setup: a fresh copy of `data/jobmate.db` per run (`scratchpad/verify3_jobmate.db`), throwaway passwords set on the copy only, a second account created on the copy for isolation. The server ran with an empty `OPENAI_API_KEY`, so no paid AI call was possible. The real database was checked afterwards and was unchanged (2 applications, 2 `created` events, 0 saved jobs).

Results of the latest run (`scratchpad/verify3_run2.txt`):

| Area | Check | Result |
|---|---|---|
| Login | Real login form, owner account | Pass |
| Saved Jobs | Save with no link, then save again: warning with "Save as a different job" and "Cancel" | Pass |
| Saved Jobs | Confirm "Save as a different job" adds a second row | Pass (2 rows) |
| Saved Jobs | Cancel saves nothing and clears the question | Pass (count stays 2) |
| Saved Jobs | Same normalised link (`utm_` and upper-case host) shows "already in your saved list", no question | Pass (count stays 3) |
| Saved Jobs | Remove one job | Pass |
| Saved Jobs | No error elements | Pass |
| Find Jobs | Demo mode on, sample job analysed, "Save this job" saves it | Pass |
| Find Jobs | Second "Save this job" warns; "Save as a different job" saves the second row | Pass |
| Saved Jobs | Lists the two ExampleTech rows from Find Jobs | Pass |
| Applications | Status change saved, no error elements | Pass |
| Overview | Recent activity shows the latest events first, from `application_events` | Pass by screenshot (see note 1) |
| Activity | Latest events first, with labels | Pass by screenshot (see note 1) |
| Isolation | Second account: Saved Jobs empty, Activity "No activity yet", Overview "No activity yet" | Pass |
| Isolation | No error elements on the second account | Pass |
| Overview | "Saved jobs" metric = 4, matching the saved rows after the steps above | Pass in the first run's screenshot; not read in the second run |

Automated checks: 29 of 32 passed in the first full run and the same set passes in the second run. The three that failed were text checks against the Activity and Overview tables. Streamlit draws `st.dataframe` on a canvas, so the table text is not in the page DOM. The screenshots show the correct order.

Notes:
1. **Table order was verified visually.** Screenshot of Activity: "Status changed interested -> applied", "Status changed interviewing -> interested", then the two "Application created" rows, all newest first. Overview shows the same latest four rows. The DOM text checks are not a valid way to read the table and should be replaced in the test script.
2. **Extra status change found (existing behaviour; fixed in the follow-up below).** Running Find Jobs on "ExampleTech / AI Project Intern" wrote the application again with the default status `interested`. The workflow builds the application id from company and role (`slugify_app_id` in `src/workflows/job_analysis_workflow.py`), so the existing application was overwritten and the change was logged as `status_changed interviewing -> interested`. A separate probe without Find Jobs recorded only the expected single change (`interviewing -> applied`). Decision needed: keep the current behaviour, or keep the existing status when a posting is analysed again.
3. **Pre-existing data row.** The real database has an application with no company and role (id 2, status `withdrawn`), which appears on Activity and Overview as "not specified". It was not created by these tests and was not changed.

Screenshots (from the first full run, same behaviour in the second): `scratchpad/v20_possible_duplicate.png`, `v21_saved_jobs_duplicates.png`, `v22_find_jobs_duplicate.png`, `v24_activity.png`, `v25_overview.png`, `v26_isolation_overview.png`.

### Decisions to confirm

1. **`closed` -> `withdrawn`.** `closed` was used for a role no longer open. I mapped it to `withdrawn` because the dashboard already groups both as closed. Tell me if `rejected` is the better fit.
2. **Duplicate rule (updated as requested).** Identical normalised links are definite duplicates. Without a link, the same company and role is a possible duplicate, and the user confirms whether it is a different job. Confirmed jobs are saved as separate rows.
3. **Saved-job events are not recorded.** Saving and removing a job does not appear in Activity (approved).
4. **Overview "Recent activity" now reads `application_events`** (updated as requested), newest first, for the signed-in account only.

### Remaining known issues

1. `workflows/job_analysis_workflow.py` is 46% covered. The LLM-matcher and material-generation branches are untested.
2. `tools/chroma_application_retriever.py` is 17% covered. Its Chroma path writes to `data/chroma_db`, so it needs a temporary directory first.
3. `src/ui/page_views.py` uses `use_container_width`, which is deprecated in Streamlit.
4. The CLI `analyze --app-status` option accepts any string. Only the tracker normalises legacy values.
5. Live OpenAI tests have not been run. They need a valid key and explicit approval.
6. Legacy `data/applications.json`, `data/profiles/` and `data/users.json` are still on disk. Do not delete until you confirm login with your own password.
7. The `jobs` table holds postings only from Saved Jobs. Applications do not link to `jobs` yet (`applications.job_id` stays empty).

## Next step

**Phase 2 status: completed and approved.** The user approved the Phase 2 implementation, the browser verification and the status-preservation fix. Test results accepted: 356 passed, 0 failed, 85% coverage. All five verification checks passed: browser duplicate flows in Saved Jobs and Find Jobs, Overview showing the latest application events, account isolation, and this report updated with the actual results.

Follow-up fix (after the browser verification): re-analysing a posting no longer resets an existing application's status. See "Re-analysis keeps the application status" below.

Phase 2.5 (FastAPI) has not been started and will not start without your explicit approval. Nothing is committed.

### Re-analysis keeps the application status (approved)

Accepted behaviours:
1. An existing application's status stays unchanged when the posting is analysed again.
2. Existing notes are kept, and new notes are appended.
3. `--app-status` and `app_status` apply only when a new application is created.
4. Existing application details (match score, analysis paths, `updated_at`) can be updated without creating a false `status_changed` event.

- **Problem (before the fix):** `run_job_analysis` built the tracker record with `status=interested` and the record overwrote the stored status. The application id comes from company and role, so analysing the same posting again reset an existing application to `interested` and logged a `status_changed` event.
- **Fix:** `record_for_tracker(existing, record)` in `src/workflows/job_analysis_workflow.py`. A new application keeps the status it was given (`interested` by default). An existing application keeps its status, its notes (new notes are appended, earlier notes are kept), and its created time. Match score, file paths and `updated_at` come from the new run.
- **Events:** re-analysis creates no `status_changed` event. A note added during re-analysis is recorded as `details_updated: notes`, the same as a note edited on the Applications page.
- **Tests:** `tests/test_reanalysis_status.py` (17 tests). Existing applications with `applied`, `interviewing`, `offer`, `rejected` and `followed_up` keep their status in the database and in the JSON tracker. Other tests cover no duplicate application, `interested` for new applications, note preservation, refreshed analysis paths, and the helper itself. Checked against the old behaviour: 12 of the tests fail, so they catch the bug.
- **Full suite:** 356 passed, 0 failed. Coverage 85%.
- **Scratch database check** (copy of `data/jobmate.db`, empty `OPENAI_API_KEY`): the existing application "ExampleTech / AI Project Intern" stayed `interviewing`. The re-analysis added one `details_updated: notes` event and no `status_changed` event. The real database was not changed.
- **Not changed:** the application with missing company and role, the screenshot-based browser checks, legacy JSON files, and user passwords. The services and repositories have no Streamlit imports, so they can be called from REST endpoints without changes.
