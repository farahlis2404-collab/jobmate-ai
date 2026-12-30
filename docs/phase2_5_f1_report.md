# Phase 2.5 F1 — Persistent Analysis Storage: implementation report

Status: implemented and verified offline. **Not committed, not pushed. The real `data/jobmate.db` is still at schema 2 and has not been migrated.** Waiting for your review and approval before either step.

## What changed

| Area | Change |
|---|---|
| Schema | `SCHEMA_VERSION` 2 → 3. New table `analysis_runs` (`src/db/models.py`). Migration `_upgrade_to_v3` only confirms the table (`src/db/database.py`). |
| Backup | Before any upgrade of an existing file, `backup_before_upgrade` copies it to `data/backups/` with the SQLite backup API and checks every table's row count. A mismatch stops the upgrade. It runs before `create_all`. |
| Repositories | `AnalysisRunRepository` (owner-filtered insert, latest completed run by hash, list). `ApplicationRepository.application_row_id` and `log_event` added (`src/db/repositories.py`). |
| Service | New `src/services/analysis_history.py`: `record_run`, `runs_for`, `find_completed_run`. `record_for_tracker` moved here; the workflow still imports it, so existing imports work. |
| Workflow | `run_job_analysis` is now a wrapper. Without `owner_email` it behaves as before (CLI, ReAct tools). With `owner_email` it stores a completed or failed run, then re-raises any error. The original body is `_analyse`, which gains an `application_sink` hook so the application is saved in the same transaction as the run. |
| Activity | `analysis_run` event type with label "Analysis run" (`src/tools/activity_feed.py`). |
| UI | Find Jobs passes `owner_email=current_owner()`. History tab shows a read-only "Previous analysis runs" table (`src/ui/analysis_runs_view.py`). |
| Test isolation | `tests/conftest.py` redirects `BACKUP_ROOT` to a temp folder. Without this the suite wrote backups into the real `data/backups/` (found and removed during this work; see below). |

## Deviations from the approved proposal

1. **`application_id` uses `ON DELETE SET NULL`, not CASCADE.** `save_records` deletes applications missing from the incoming list, so CASCADE would delete run history.
2. **No `job_id` column on `analysis_runs`.** F1 does not link runs to job postings; adding it is not needed for the approved scope. Can be added later with a v4 migration.
3. **Run linked to an existing application even when tracking is off (D3 refinement).** If an application with the same id already exists for this owner, the run is linked to it and an `analysis_run` event is written. The application's status is not changed.
4. **Single transaction is done through the history service.** `record_run` saves the application and inserts the run in one `session_scope`. The tracker's own save path is skipped when `owner_email` is given.
5. **`app_tracker_path` is ignored when `owner_email` is given.** Applications go to the owner's database rows.
6. **Application merge is done by `record_for_tracker` plus replacing the record in place**, not by calling `ApplicationTracker.add_application`. For the fields the tracker stores this gives the same result (covered by `test_rerun_keeps_status_and_notes_of_existing_application`). Fields the tracker keeps from an existing record but the new record lacks are not checked against it. Worth a look in review.
7. **Failed runs do not create or change applications.** They are recorded with `status = failed` and the error text.
8. **`input_hash`** is SHA-256 over the JD text, profile JSON and the LLM/material options. Unreadable inputs are marked, not raised.

## Verification

- Red tests written first (`tests/test_f1_*.py`). Before implementation they failed at import (service missing). Fixed one weak assertion in a test during review.
- Full offline suite: **449 passed** (`python -m pytest tests`).
- Coverage of new code: `src/services/analysis_history.py` 100%; `src/db/database.py` 98%; `src/db/repositories.py` 94%. `job_analysis_workflow.py` is 56% overall because the file also contains the older LLM paths, which are not part of F1.
- **Migration rehearsal on a scratch copy** of the real database (copy in the scratchpad folder, real file opened read-only for its hash only):
  - migrated from 2 to 3; backup created and verified;
  - all 9 existing tables kept their row counts; `analysis_runs` added;
  - `applications` rows identical before and after;
  - real `data/jobmate.db` SHA-256 unchanged.
- Test-leak check: after the full run, `data/backups/` did not exist. The earlier four backup files in `data/backups/` came from my first test run before the redirect existed; I confirmed they were test-named (`legacy-pre-v3-…`), then deleted them.

## Not done yet

- **Extended two-account browser check (proposal step i) is not run.** The F0 Playwright harness could be adapted for it; I did not do that in this round.
- **`test_find_jobs_call_passes_the_signed_in_owner` is a source-text check**, not a behaviour test. It is weak; a real check would run the page with Streamlit AppTest.
- **Live OpenAI path not tested** (no paid calls, as agreed).
- Legacy JSON import of past analysis files remains deferred (D6).
- No code review agent has been run on this diff yet, as the rules require. Recommend running it before commit.

## Proposed commit message (not committed)

```
feat: F1 persistent analysis runs (schema v3)

- Add analysis_runs table; schema 2 -> 3 with verified pre-upgrade backup
- Record completed and failed runs per account from run_job_analysis
  (owner_email); CLI and agent paths unchanged
- Save application and run in one transaction; keep status on re-run
- Read-only previous-runs list in History; activity label for runs
- Test isolation: backups go to a temp folder during tests

Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>
```

## Waiting for you

1. Review the deviations above, especially 1, 3 and 6.
2. Say whether to run the code-review agent and the two-account browser check now.
3. Approve the real-database migration separately (proposal D10). It needs a fresh backup first, and the backup step will create `data/backups/` in the real project.
4. Approve the commit. Nothing has been committed or pushed.

## Known limitations (after the review follow-up)

- **Lost update when two sessions save the same account's applications (review item 6), deferred.** The tracker loads the application list in one session and writes the whole list in a later one. If two tabs for the same account save at nearly the same time, the later save can overwrite the earlier one's status or notes without a warning. The fix is not a local change: the tracker must stop holding a snapshot across calls, or each save must write only the changed rows with a version check. That is a refactor of the tracker's save path, which predates F1, so it is tracked as a follow-up.
- **`run_job_analysis` signature (item 8).** The public wrapper uses `functools.wraps`, so `inspect.signature` shows the internal function's parameters and hides `owner_email` and `database_url`. Behaviour is unaffected. `tests/test_cli.py` depends on the signature, so it is left as is.
- **No backup retention (item 12).** Each upgrade adds a verified copy under `data/backups/`, which is git-ignored. Nothing removes old copies yet.
