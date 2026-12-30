# Phase 2.5 · F1 implementation proposal: persistent analysis storage

Status: **proposal only. Nothing is implemented, migrated or changed.** Waiting for your review and explicit approval before any F1 work starts.

Written for: the project owner, to decide the F1 design before any code changes.

Repository state at the time of writing: `main` = `b0b209c` (Phase 1, Phase 2 and F0 combined). The remote `origin/main` also points to `b0b209c`. This proposal was written against that commit. Offline suite: 423 passing.

Note on the push: the request that prompted this proposal said `b0b209c` had been pushed. I did not push it. The remote shows it, so it was pushed by another route. Please confirm that is expected.

## 1. Executive summary

- **What works now:** every analysis writes files (`parsed_jd.json`, `match_result.json`, `match_report.md`, and optional cover letter, LinkedIn message and resume bullets) into a per-account folder. The application row keeps the latest match score and the paths to those files. Insights, retrieval and the tracker read the report files from disk.
- **The main gap:** an application is identified by `slugify_app_id(company, role)`. Re-analysing the same company and role writes into the same folder and **overwrites** the previous report, parsed JD and match result. The previous match score is also overwritten on the application row, and that change is not logged. **No analysis history is kept.**
- **Other gaps:** analysis results have no structured store in the database; there is no record that links a run to its inputs; and when `save_application` is off, nothing about the run is kept at all.
- **Recommendation:** add **one** new table, `analysis_runs`, through a **schema v3** migration. It is append-only, owner-scoped, and links each run to its application. Existing tables, columns, files and behaviour stay as they are, so Insights, retrieval and the CLI keep working.
- **Schema v3 is necessary for this design.** The only alternative without a schema change (run history stored as application events with JSON details, plus per-run file folders) is possible but weaker: it cannot be queried by score or owner efficiently, and it stores large report text in an event log. Section 3 sets out the choice for your decision.
- **Migration:** additive only (`CREATE TABLE`). No existing row is changed. Legacy shared files under `outputs/applications/` have no owner and are **not** imported. The real database would be migrated only after a verified backup and your approval.
- **Rollback:** the old code refuses to open a v3 database (the existing newer-schema check). So rollback needs either a restored pre-migration backup or a small compatibility change. Section 8 covers both, and neither deletes user data.

## 2. Current architecture assessment

### 2.1 Database (schema v2)

| Table | Purpose | Ownership | Notes for F1 |
|---|---|---|---|
| `schema_version` | Single version row | — | Currently `2` in the real database. |
| `users` | Accounts (email unique, optional password hash) | — | `id` is the owner key used by F0 exports. |
| `profiles`, `profile_versions` | Named profiles and their history | `owner_id` | Profile versions are append-only already, which is the pattern F1 can follow. |
| `resumes` | Uploaded resume records | `owner_id` | Not used by analysis today (0 rows). |
| `jobs` | Postings for saved jobs; `job_key` unique per owner | `owner_id` | Written only by Saved Jobs (`user_library.save_job`), **not** by the analysis. |
| `saved_jobs` | Saved-job links | `owner_id` | Unrelated to analysis storage. |
| `applications` | One row per `(owner_id, app_id)` (unique) | `owner_id` | Stores company, role, status, `match_score`, file paths (`jd_path`, `match_report_path`, `cover_letter_path`, `linkedin_message_path`, `resume_bullets_path`), notes, and an `extra` JSON column. |
| `application_events` | Activity log (created, status changed, details changed) | `owner_id` | Logs status and company/role/notes changes only. **Not** match-score changes. |

Foreign keys are enforced (`PRAGMA foreign_keys=ON`). `session_scope` commits on success and rolls back on any error.

### 2.2 Analysis workflow (`src/workflows/job_analysis_workflow.py`)

- `run_job_analysis(...)` parses the JD, matches it to the profile, and writes files under `f"{output_dir or 'outputs/applications'}/{app_id}/"`, where `app_id = slugify_app_id(parsed_jd.company, parsed_jd.role)`.
- The Find Jobs page passes `output_dir=owner_output_dir(current_owner())` (F0), so files go to `outputs/users/<key>/applications/<app_id>/`.
- Tracking happens only when `save_application=True`. The record is built from the run and saved with `record_for_tracker(existing, record)`. An existing application keeps its status and notes; the score, paths and `updated_at` come from the new run.
- The returned result is a dictionary used for display only. Nothing structured is written to the database.

### 2.3 Storage and retrieval

- **Analysis files** are the only copy of the parsed JD and match result. They are overwritten on every run with the same `app_id`.
- **Insights** (`src/ui/insights_view.py`, `src/tools/application_insights.py`) reads every `*/match_report.md` in the account's folder. If a file is deleted or overwritten, its content disappears from Insights.
- **Application retrieval** (`src/tools/application_retriever.py`) builds documents from `match_report_path` and `resume_bullets_path` text on disk, in keyword and embedding modes. Chroma and the embedding cache also derive from these texts. Missing files silently give empty documents.
- **Tracker UI** (`src/ui/application_tracker_view.py`) offers the report file as a download from its path.
- **CLI and `main.py`** use the JSON tracker and `outputs/applications/` (single-user tools, not account-isolated).

### 2.4 Existing JSON and file-based storage

- `data/applications.json` (2 records) and `data/applications.before_cleanup.json` (1 record) are legacy tracker files. `json_import` already handles them.
- `outputs/applications/` holds **52 files** from the shared, pre-F0 layout. The files do not record an owner.
- `outputs/users/` is empty in the real tree.

### 2.5 Migration approach (`src/db/database.py`)

- `SCHEMA_VERSION = 2`, `MIGRATIONS = {2: _upgrade_to_v2}`.
- `init_db(url)` creates missing tables (`create_all`), runs each missing migration in order inside a session, records the version, and raises if the database is **newer** than the code.
- `_upgrade_to_v2` adds columns to `jobs` (checked with `PRAGMA table_info`). It has no backup step.

### 2.6 Account isolation

- Every table that holds user data has `owner_id` with a foreign key to `users` and an index.
- Repositories filter by `owner_id` (`ApplicationRepository.list_records`, `ApplicationEvent` queries).
- F0 added per-account file folders keyed by a hash of the email (`owner_paths.py`) and per-account exports keyed by `users.id` (`profile_export.py`).
- **Gap:** `application_id` in events is not checked against `owner_id` on write. The database does not enforce that an event's owner matches its application's owner (SQLite cannot express that as one foreign key).

### 2.7 Current limitations F1 should address

| # | Limitation | Evidence | Effect |
|---|---|---|---|
| L1 | **Re-analysis overwrites history.** Same company and role → same folder → `match_report.md`, `parsed_jd.json`, `match_result.json` overwritten. | `app_folder = f"{application_root}/{app_id}"`; `app_id` from company and role. | Earlier reports and analysis results are lost. |
| L2 | **Score history is lost silently.** `match_score` is a column that is replaced, and changes to it are not logged. | `RECORD_COLUMN_FIELDS` includes `match_score`; `DETAIL_FIELDS = ("company", "role", "notes")`. | A user cannot see how the score changed. |
| L3 | **No structured analysis store.** Parsed JD and match result exist only as files. | No table or column holds them. | Cannot query, compare or export them with ownership checks. |
| L4 | **Analysis runs are not linked to inputs.** No record of the profile version, JD text or options used. | Only `jd_path` (a file path) is stored. | Cannot tell whether two results came from the same inputs. |
| L5 | **Runs without tracking leave no trace.** With `save_application=False`, nothing is stored. | Tracking is gated by that flag. | Analysis cannot be reviewed later. |
| L6 | **Two postings with the same company and role collapse into one application.** | `uq_application_owner_app` on `app_id`, and `app_id` from company and role. | The second posting overwrites the first's report. |
| L7 | **Content depends on files on disk.** Insights and retrieval read report text from paths. | `insights_view.py`, `application_retriever.py`. | Deleting or moving a file silently removes it from those views. |
| L8 | **Legacy shared outputs cannot be attributed.** `outputs/applications/` has no owner. | 52 files, no owner metadata. | They cannot be migrated safely to an account. |
| L9 | **No backup step in migrations.** | `_upgrade_to_v2` has none. | A failed migration on the real database would have no restore point in the code. |
| L10 | **Ownership of `application_id` is not enforced on event writes.** | Only code-level checks. | A bug could log an event against another owner's application. |

## 3. Proposed schema v3 design

### 3.1 Is schema v3 necessary?

Yes, for the design below. The current tables cannot hold more than one result per application (L1, L2, L4), and the event table is not built for large structured data. Keeping history in files alone would leave ownership checks, score queries and transactional writes to code conventions only.

**Option A (recommended): one new table, `analysis_runs`, through schema v3.**

**Option B (no schema change):** store each run as an `application_events` row with `event_type="analysis_run"` and a JSON `detail` (score, run id, input hash), and write the report and match result into a per-run folder such as `outputs/users/<key>/applications/<app_id>/runs/<run_id>/`. Weaker: scores are not indexable, owner and application checks rely on code, and the DB holds only file pointers.

Option A is recommended because it is additive, indexable, and keeps every run's data in one owner-scoped place.

### 3.2 Proposed table: `analysis_runs` (Option A)

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | Integer PK | no | Autoincrement. |
| `owner_id` | FK `users.id` ON DELETE CASCADE, indexed | no | Owner of the run. |
| `application_id` | FK `applications.id` ON DELETE CASCADE, indexed | yes | Null when the run was not tracked (see decision D3). |
| `job_id` | FK `jobs.id` ON DELETE SET NULL | yes | Links to the posting when one exists. |
| `input_hash` | String(64), indexed with `owner_id` | no | sha256 of JD text, profile JSON, options and matcher version. Used for duplicate handling (section 4.4). |
| `status` | String(16) | no | `completed` or `failed`. |
| `match_score` | Float | yes | Copied from the match result for indexing. |
| `parsed_jd_json` | Text | yes | Parsed JD (structured). |
| `match_result_json` | Text | yes | Match result (structured). |
| `match_report_md` | Text | yes | Report text, so history survives file loss (L7). |
| `options_json` | Text | no | Flags used (`use_llm_matcher`, `generate_*` and so on). |
| `error` | Text | yes | Short error text for `failed` runs. Never a secret or API key. |
| `created_at` | String(19) | no | Same text format as the rest of the schema. |

Constraints and indexes:
- Index `(owner_id, application_id, created_at)` for history lists.
- Index `(owner_id, input_hash)` (not unique; see 4.4).
- No `UPDATE` path is provided for runs. Rows are inserted once; a failed run is a new row with `status="failed"`.

Size: a run stores roughly 5–50 KB of text. With the current two applications this is negligible. Growth is linear in runs, which is acceptable for a personal tool; see section 7 for retention.

### 3.3 Existing models that stay as they are

- `applications` keeps `match_score`, the path columns and `updated_at`. They still show the latest run, so Insights, the tracker and retrieval behave exactly as before.
- `application_events` keeps logging status and detail changes. F1 may add a log entry when a run is recorded (decision D5).
- `jobs`, `saved_jobs`, `profiles`, `profile_versions`, `users`, `resumes` are unchanged.

### 3.4 How analysis relates to users and applications

- Each run belongs to one `owner_id`. The application it refers to must have the same `owner_id`; this is checked in the repository before insert (section 5).
- A run may exist without an application (`application_id` null) when tracking is off, or when the analysis is only a preview.
- An application has many runs. "Latest" means the most recent `created_at` for that application; the application row always mirrors it.

### 3.5 Historical retention and repeated analysis

- Every analysis that completes or fails inserts a row. Nothing is updated or deleted by F1.
- Re-analysing the same posting with the same inputs and options is detected by `input_hash` and does not create a second completed run (4.4). Re-analysing with different inputs creates a new run and updates the application row to show it.
- Files under `outputs/users/<key>/applications/<app_id>/` keep showing the latest run, as today. The earlier content is still in the database (`match_report_md`, `parsed_jd_json`, `match_result_json`), so it is not lost when a file is overwritten.
- **Retention policy** is deferred (decision D7). The table grows with every run. A future option is to keep the latest N completed runs per application and never delete the most recent one.

### 3.6 Is anything else needed?

- No new column on `applications` is required, because "latest run" is a query.
- No change to `users`, `jobs` or profiles.
- No UUID column (per your earlier decision).

## 4. Migration and backward compatibility plan

### 4.1 Migration step (v2 → v3)

- `SCHEMA_VERSION = 3`; `MIGRATIONS[3] = _upgrade_to_v3`.
- `_upgrade_to_v3` runs `CREATE TABLE analysis_runs` and its indexes only. It changes no existing table, row, or column.
- The migration is run by `init_db` in the same way as v2 (inside a session, version recorded at the end).
- **Backup before migration:** `init_db` gains a step that copies the SQLite file to `data/backups/jobmate-v2-<timestamp>.db` using SQLite's backup API, **before** any migration runs on an existing file. It fails the migration if the copy cannot be verified (same table row counts and a readable `schema_version`). This applies to every future migration, not just v3.

### 4.2 Existing data preservation

- Existing rows are not read, rewritten or re-indexed by the migration.
- After migration, the following counts must equal the values before migration: `users`, `profiles`, `profile_versions`, `resumes`, `jobs`, `saved_jobs`, `applications`, `application_events` (per table), and the full set of column values for `applications`. The real database at the time of writing had 1 user, 3 profiles, 7 profile versions, 0 resumes, 0 jobs, 0 saved jobs, 2 applications and 2 events.

### 4.3 Legacy files

- `outputs/applications/` (52 files, shared, unowned): **not imported and not moved.** Their owner cannot be proven (L8). Insights and retrieval keep their current behaviour for the F0 per-account folders only.
- `data/applications.json` and `data/applications.before_cleanup.json`: untouched. They remain importable through `json_import` as today.
- `data/uploads/pasted_jd.txt` and `data/application_embeddings.json`: untouched.
- No analysis file is migrated into the database. An optional, explicit, owner-chosen importer could be proposed later (decision D6), but it is out of F1's default scope.

### 4.4 Avoiding duplicate records

- **Run duplicates:** `input_hash` = sha256 over a canonical JSON of: JD text, profile JSON, options, and a matcher version string. Before inserting a completed run, the repository looks for a completed run with the same `(owner_id, application_id, input_hash)`. If one exists, the existing run id is returned and nothing is inserted.
- **Application duplicates:** unchanged from today. `app_id` stays `slugify_app_id(company, role)` in F1 (decision D4). L6 is documented, not fixed here.
- **Migration duplicates:** none, because the migration does not import any file.

### 4.5 Incomplete or invalid historical data

- Migration does not read historical files, so it cannot be corrupted by them.
- If a future importer is approved (D6), it must: validate each JSON file (parse, expected keys, score range 0–1); skip and report invalid files rather than guess; never assign an owner without an explicit choice; and be dry-run first.
- At run time, a run that cannot finish is stored as `failed` with a short `error`, so the attempt is visible.

### 4.6 Backward compatibility

- Every current write is kept: files, tracker columns, events. The new table is written in addition.
- Every current read is kept: Insights, retrieval, tracker download, CLI, `main.py`.
- Old code opening a v3 database raises the newer-schema error. This is intentional (it prevents an old writer from ignoring runs), and section 8 covers rollback.

### 4.7 Verifying that no data is lost

- Pre- and post-migration row counts and `applications` column snapshots on a copy of the real database (scratch only; the real file is not opened for writing).
- The file-and-folder manifest of `data/` and `outputs/` before and after, as used in F0.
- SHA-256 of the real database before and after, plus the modified time.

## 5. Account isolation and data integrity design

| Requirement | How F1 enforces it |
|---|---|
| Users can only read their own runs | Every read goes through `AnalysisRunRepository`, which takes `owner_id` and filters on it. No function accepts a bare run id from the UI without an owner. |
| Runs cannot overwrite another user's records | Runs are insert-only. There is no update or upsert path. Run ids are database-generated. |
| Application ownership is checked before saving or retrieving a run | Before inserting a run with an `application_id`, the repository selects `applications` by `(id, owner_id)`. If no row matches, it raises `ValueError` and nothing is written. Retrieval is always scoped by owner. |
| Job ownership is checked | Same check for `job_id` against `jobs.owner_id`. |
| Re-analysis does not overwrite history | Insert-only rows, `input_hash` duplicate detection, and files still overwritten as today but mirrored in the database. |
| Transactions and error handling | One `session_scope` wraps: run insert, application update (latest score and paths, via the existing `record_for_tracker` rules), and the activity event. Any error rolls back all three. File writes happen after the database commit. If a file write fails after commit, the run is kept and the failure is logged; the file can be regenerated from the run row. |
| Failed analysis is recorded without partial state | A failure inside the workflow writes one `failed` run (in its own transaction) and does not touch the application row. |
| Folder isolation (F0) remains | Files stay under `outputs/users/<owner_key>/…`. No new file path is derived from the email slug. |

Also: the run's `options_json` and `error` never store the API key or other secrets. Tests scan the run rows for the sentinel key.

## 6. Files and modules affected

### 6.1 Modify

| File | Change | Why |
|---|---|---|
| `src/db/models.py` | Add `AnalysisRun` model with the FKs and indexes in section 3.2. | Schema v3 table. |
| `src/db/database.py` | `SCHEMA_VERSION = 3`; `_upgrade_to_v3`; pre-migration backup step with verification. | Migration and backup (L9). |
| `src/db/repositories.py` | `AnalysisRunRepository`: `insert_run`, `find_completed_by_hash`, `list_for_application` (owner-scoped), `latest_for_application`. Owner check on insert. | Persistence and isolation. |
| `src/workflows/job_analysis_workflow.py` | After a run finishes or fails, call the history service. Keeps the existing file writes and `record_for_tracker`. | Records each run (L1–L5). |
| `src/services/` (new `analysis_history.py`, see 6.2) | Orchestrates "record a run and update the application row in one transaction". | Keeps the workflow thin. |
| `src/ui/job_finder.py` | Only if D8 approved: show "previous runs" for the application (read-only). | Visibility. |
| `docs/phase2_5_f1_*.md` | Completion report. | Evidence. |
| `.gitignore` | Only if a new output folder is added (none planned). | Keep unchanged unless needed. |

### 6.2 Create

| File | Responsibility |
|---|---|
| `src/services/analysis_history.py` | Public functions: `record_run(owner_email, run, application_id=None, job_id=None)` and `runs_for(owner_email, application_id)`. Owner resolved from email via `UserRepository.ensure`. |
| `tests/test_f1_migration_v3.py` | Schema v3 creation, migration from a v2 copy, row preservation, backup creation and verification, newer-schema refusal. |
| `tests/test_f1_analysis_runs.py` | Persistence, repeated analysis, duplicate detection, failed runs, rollback, validation of JSON fields. |
| `tests/test_f1_isolation.py` | Two accounts: runs not visible across owners; cross-owner application or job id refused; same posting by both gives separate runs. |
| `tests/test_f1_workflow_integration.py` | `run_job_analysis` records a run when tracking is on; no run loss when a file write fails after commit. |
| `docs/phase2_5_f1_report.md` | Final F1 report (created at completion). |

### 6.3 Leave unchanged

| File or area | Reason |
|---|---|
| `src/tools/application_tracker.py`, `src/tools/application_retriever.py`, `src/tools/chroma_application_retriever.py`, `src/tools/embedding_application_retriever.py`, `src/ui/insights_view.py` | Read files and the application row as today; no behaviour change in F1. |
| `src/db/json_import.py`, `src/tools/profile_manager.py` | Legacy import paths; the collision check for them is a separate item. |
| `src/services/profile_export.py`, `src/tools/owner_paths.py` | F0 behaviour; not needed for F1. |
| `src/cli.py`, `src/main.py` | Single-user JSON tools; out of scope. |
| `data/*` legacy files, `outputs/applications/`, `outputs/profiles/` | Not touched. |
| `src/workflows/react_workflow.py`, `src/agents/*` | No new agent or orchestration (scope). |

## 7. Testing strategy and acceptance criteria

### 7.1 Tests

1. **Schema v3 creation and migration:** an empty database reaches v3; a copy of a v2 database reaches v3 with the same table counts and `applications` values; running `init_db` twice does nothing the second time; a database newer than v3 is refused.
2. **Existing data preservation:** fixture with users, profiles, profile versions, applications and events; after migration every value matches.
3. **Backup:** a v2 file produces a backup that opens and matches; a failed copy stops the migration and leaves the original unchanged.
4. **Analysis persistence:** a completed run stores the report, parsed JD, match result and score; a failed run stores `status="failed"` and an error with no secret.
5. **Repeated analysis and history:** two different analyses of one application create two runs; both are retrievable; the application row shows the newer score; the older report text is still in the database after its file is overwritten.
6. **Duplicate handling:** the same inputs twice create one completed run; a changed profile creates a second run.
7. **Account isolation:** owner B lists nothing from owner A; owner A cannot insert a run against B's application or job (raises, nothing written); a run id from A is not returned to B.
8. **Invalid ownership:** missing application id; application id of another owner; job id of another owner; each refused with no row written.
9. **Failed writes and rollback:** injected error after run insert and before application update → no run row, application unchanged; injected error after commit during file write → run kept, failure logged.
10. **Backward compatibility:** Insights output, retrieval results, tracker rows and CLI output unchanged for a fixture; `main.py` and `cli.py` tests still pass.
11. **Secret scan:** no test database row contains the sentinel API key.

### 7.2 Acceptance criteria (measurable)

- All 423 existing offline tests still pass, plus the new F1 tests.
- Migration: on a v2 fixture copy, row counts for all nine tables are identical before and after (0 differences); the `applications` value snapshot has 0 differences.
- Backup: the backup file exists before migration and its row counts match the source (0 differences); migration aborts if it does not.
- Runs: one run row per distinct input set; 0 completed duplicates for identical inputs.
- Isolation: 0 cross-owner rows returned in any owner-scoped read; 100% of cross-owner insert attempts refused.
- Rollback: an injected failure leaves 0 new run rows and 0 changes to the application row.
- Coverage: new modules at least 90%; overall at least 85%.
- Real data: real database SHA-256 unchanged and the `data/` and `outputs/` manifest unchanged after the test run (the same evidence as F0).
- Browser (scratch data): the existing two-account check stays at 21 of 21 and path checks stay at 11 of 11, plus new checks that owner B sees no runs of owner A.

## 8. Risks and rollback plan

### 8.1 Breaking changes and compatibility

- **Newer-schema refusal:** after migration, the F0 and Phase 2 code refuses to open the database. Anyone running the old code against the migrated database gets an error. Mitigation: rollback steps below.
- **Insights, retrieval, CLI:** unchanged in F1 by design.
- **Report text in the database:** larger database file. Acceptable at current size.

### 8.2 Migration risks

- Low: the migration only creates a table. The main risk is the first real migration of `data/jobmate.db`. Mitigation: verified backup first, dry run on a copy, and your approval for the real run.

### 8.3 Data-loss risks

- None from the migration (additive). Runs are new data, and before rollback the database holds run text that is not in files. Rollback must not delete it (see 8.4).
- Failed file writes after a committed run: the run is kept; the file can be regenerated from `match_report_md`, `parsed_jd_json` and `match_result_json`.

### 8.4 Rollback plan that does not delete user data

Two options, decision D9:
- **R1 (preferred): restore the verified pre-migration backup.** Stop the app, copy the backup over the database, revert the F1 commit, start the app. Cost: runs created after the migration are not in the restored database. Before restoring, export those runs to a file (`analysis_runs` JSON export) so they are kept. No row is deleted from the live database; the backup file is kept.
- **R2: keep the database at v3 and ship a read-compatible patch to the old code** (the version check allows v3 for reads and writes nothing new). Cost: the old code does not write runs. No data is deleted. Requires a small, separate change to `init_db`.

Neither option drops `analysis_runs`. Dropping it would be a separate, approved action with an export first.

### 8.5 Performance concerns

- Report and JSON text per run: 5–50 KB. A few hundred runs is a few megabytes. Indexes on `(owner_id, application_id, created_at)` and `(owner_id, input_hash)` cover the queries.
- The duplicate check reads one indexed row per run.
- Pre-migration backup copies the whole database file; at current size this is instant.

### 8.6 Other compatibility risks

- `input_hash` depends on the matcher version. Changing the matcher without bumping the version string would treat new results as duplicates. Mitigation: version string in the hash, and a test for it.
- Analysis output changes that depend on the clock or random seeds would make hashes unstable. The workflow inputs are deterministic apart from `created_at`, which is excluded from the hash.

## 9. Decisions requiring your approval

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Schema v3 with one `analysis_runs` table (Option A) versus no schema change (Option B). | **Option A.** Schema v3 is justified by owner-scoped, indexable history. |
| D2 | Store report, parsed JD and match result **text** in the database, not only file paths. | **Yes.** Protects history against L7 (file loss). |
| D3 | Record a run **even when tracking is off** (`save_application=False`), with `application_id` null. | **Yes** for history. Application rows still change only when tracking is on. |
| D4 | Keep application identity as `slugify_app_id(company, role)`. | **Keep for F1.** Changing it is a behaviour change; L6 is documented. |
| D5 | Write an `application_events` entry when a run is recorded. | **Yes**, as a new event type that does not change status. |
| D6 | Importer for legacy analysis files, owner chosen explicitly, dry-run first. | **Defer.** Not in F1 default scope. |
| D7 | Retention policy for runs (keep all versus keep latest N per application). | **Keep all for F1**; revisit when size matters. |
| D8 | Minimal read-only "previous runs" list on the Find Jobs or Applications page. | **Yes, minimal.** No new agent or feature. |
| D9 | Rollback option R1 (restore backup) or R2 (read-compatible patch). | **R1 as the default**, with R2 available if you want the app to run on the old code. |
| D10 | Whether the real `data/jobmate.db` is migrated at all in F1, or only scratch copies are verified. | **Verify on scratch copies first.** Real migration only after your explicit approval and a verified backup. |

## 10. Recommended implementation sequence

1. **Approval:** decisions D1–D10 recorded.
2. **Migration tests first (red):** v2 fixture copy, v3 creation, row-count preservation, backup verification, newer-schema refusal. Confirm red.
3. **Schema v3 (green):** `AnalysisRun` model, `_upgrade_to_v3`, backup step in `init_db`. Run the migration tests on scratch copies only.
4. **Repository and isolation tests (red), then repository (green):** insert, owner check, owner-scoped reads, duplicate detection.
5. **History service (red → green):** `record_run`, `runs_for`, single transaction with the application row update and event.
6. **Workflow integration (red → green):** `run_job_analysis` records runs for success and failure; file write failure after commit keeps the run.
7. **Injected failure tests:** rollback with no partial state.
8. **Optional UI (D8):** read-only list; AppTest coverage.
9. **Full offline suite and coverage** against the acceptance criteria in section 7.2.
10. **Scratch-data verification:** migration rehearsal on a copy of the real database; row-count and hash comparison; two-account browser check extended with run-history checks.
11. **Completion report** `docs/phase2_5_f1_report.md` with exact changes, results, limitations and a proposed commit message. **Stop for your approval before any commit or push, and before any migration of the real database.**

## 11. Summary of findings

- The current design keeps **one** analysis result per application, overwritten on every re-analysis; history is lost (L1, L2).
- Structured analysis results are not in the database; the files are the only copy (L3, L7).
- The only way to keep history cleanly is a new owner-scoped table, which requires schema v3 (D1).
- The migration can be additive and verifiable, with a backup taken first and no existing row changed.
- Legacy shared outputs (52 files) cannot be attributed and should stay untouched.
- Rollback needs an explicit choice (D9) because the old code refuses to open a v3 database.
- Nothing in this proposal starts F2, F3, F4, F5 or F6, adds FastAPI, LangGraph, new agents or new API integrations.

Nothing has been implemented, migrated or committed.
