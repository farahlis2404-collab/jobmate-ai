# Phase 2.5 · F0 completion report (final validation)

Status: **F0 implemented and validated. Waiting for your commit approval.** Nothing is committed. F1–F6 (including F3 Interview Preparation and its paid OpenAI calls) have not been started.

Written for: the project owner, for final review and the commit decision.

## 1. Issues resolved

| Goal | Issue found | Fix |
|---|---|---|
| G1 (critical) | Analysis outputs for every account went to the shared `outputs/applications/<app_id>/`. Two accounts analysing the same posting overwrote each other's files. | Output root is per account: `outputs/users/<owner_key>/applications/`. `run_job_analysis` takes `output_dir`. |
| G1 (critical) | `insights_view` globbed every account's `match_report.md`, so one account saw another's gap analysis. | Insights read only the signed-in account's folder. |
| G1 (critical, export) | Analysis profile exports were keyed by the email slug, so `a.b@x.com` and `a-b@x.com` shared one file (`outputs/profiles/a-b-x-com/`), and one account could read or overwrite the other's exported profile. | Exports are keyed by the immutable database ID: `outputs/users/<users.id>/profiles/<profile>.json`. Slugs are no longer used as folder names. Approved in your final decision. |
| G2 (critical) | The shared `data/application_embeddings.json` index was loaded and saved on every retrieval. A populated file would return another account's applications. | `retrieve()` never reads or writes the shared index. It builds an in-memory index from the caller's own records only. |
| G2 | Chroma collections were per account, but deleted applications kept stale vectors and could be returned. | `build_embedding_index` removes vectors whose IDs are no longer in the account's record set. |
| G3 | Resume uploads went to the shared `data/uploads/resumes/`. Pasted JDs went to a shared `data/uploads/`. | Per-account folders: `data/uploads/<owner_key>/…`. |
| G4 | Every query re-embedded every record. | Per-account JSON vector cache (accepted deviation, section 8). Keys are sha256 of provider, model, dimension and text. Real OpenAI client only; the mock stays cache-free. |
| G5 | Embedding model defaulted to `gpt-4o-mini`/Gemini and dimension to 3072. | `EMBEDDING_MODEL_NAME` and `EMBEDDING_DIMENSION` are required. Wrong-length vectors are rejected. |
| G8 | No timeout on either OpenAI client. | `LLM_TIMEOUT_SECONDS` (default 60 s, max 300 s). Applied to both clients. |

Additional hardening: `save_pasted_jd` and `owner_upload_dir` are the only path builders for user uploads. Email text never appears in folder names. Export folders are named by numeric account ID.

## 2. Files changed

Export isolation (this round):
- `src/services/profile_export.py` – `account_export_dir(owner_email, …)` returns `<root>/<users.id>/profiles`. `export_profile_for_analysis` uses it. `EXPORT_ROOT` is now `outputs/users`. Roots are read at call time, not at import.
- `src/ui/page_views.py` – the resume-parser output path uses `account_export_dir`. The export folder is created only when a resume is parsed (previously it was created on every page render, which leaked into the real `outputs/`). The unused `slugify_profile_name` import is removed.
- `src/ui/job_finder.py` – `save_pasted_jd` resolves its root at call time.
- `src/tools/owner_paths.py` – `owner_output_dir`, `owner_upload_dir`, `pasted_jd_path` and `embedding_cache_path` resolve their roots at call time.
- `tests/conftest.py` – autouse fixture points every per-account root at a temporary folder for every test.
- The Agent and Find Jobs call sites (`page_views.py` and `job_finder.py`) still call `export_profile_for_analysis(owner, name)`. The owner-scoped path now comes from that function, so those call sites needed no edit.

Cache (earlier rounds, retained):
- `src/utils/embedding_cache.py` – dimension in the key; unique temporary files via `mkstemp`; atomic `os.replace`; merge of on-disk entries before each save; failed saves logged and non-fatal; unreadable files treated as empty.

New tests:
- `tests/test_f0_profile_export.py` (9 tests) – colliding accounts export to different files; a second account's export does not overwrite the first; re-export keeps each account on its own file; folder is the numeric account ID with no slug or email; **red-check** test (see section 5); legacy slug folder untouched; stable folder per account; folder created on demand; unknown profile still refused.
- `tests/test_f0_embedding_cache.py` (15 tests), `tests/test_f0_api_key_leak.py` (3 tests), and the other F0 files, as before.

Documents:
- `docs/phase2_5_profile_slug_proposal.md` – status now approved and implemented. No migration run.
- `docs/phase2_5_f0_report.md` – this file.

Not touched: `data/jobmate.db`, legacy JSON files, `data/uploads/pasted_jd.txt`, `data/application_embeddings.json`, `outputs/profiles/` (old exports), `data/profiles/`, `.env`, passwords, secrets, Git state.

## 3. Security improvements

- Two accounts can no longer overwrite each other's analysis outputs, uploads, pasted JDs or **profile exports**.
- Embedding search and Insights no longer expose another account's applications or reports.
- Export folders are named by `users.id`, so an email slug can never decide whose files these are.
- **API key (cache storage only):** the leakage test uses a dummy sentinel key and confirms it appears in no cache file. Reports and logs are **not** covered.
- Invalid timeout or model configuration fails at start-up.

## 4. Database, file-storage and test-side-effect impact

- **Database:** no schema change, no migration, no new tables. F0 writes no rows except the normal account creation that the export lookup performs for a signed-in account (`UserRepository.ensure`). The database tests use temporary files via `tests/conftest.py`.
- **Export folders:** `outputs/users/<users.id>/profiles/`, created when an export is written or a resume is parsed. Regenerable from the database.

**Correction to an earlier report.** Earlier rounds said no test wrote to the real `data/` or `outputs/` folders. That was wrong. During this round I found three leaks:
1. `outputs/users/1/profiles/` (empty) was created by a page render: `page_views.py` created the export folder on every render, and a navigation test rendered the profile page against the real `outputs/`. **Fixed:** the folder is now created only when a resume is parsed. **Removed** the empty folder that the test had created.
2. `data/uploads/b45081123b1b/pasted_jd.txt` was written by `test_job_finder_ui`, which saves the sample job description under the real `data/uploads/`. **Fixed:** `save_pasted_jd` and the owner-path helpers resolve their roots at call time, and the autouse fixture redirects them to a temporary folder. **Removed** the test-written file (it contained the sample job description used by the "Try a sample job" button; no user data).
3. Two legacy-looking files were written before this round: `data/application_embeddings.json` (`[]`) and `data/uploads/pasted_jd.txt`, both with modification time 30 Dec 10:03. I could not identify which run wrote them. The current code never writes the shared index, and the full-suite runs in this round did not change either file (manifest diff below). I left both in place.

**Evidence that the real `data/` and `outputs/` trees are unchanged by the final suite run:** a file-and-folder manifest (paths, sizes and modified times) was taken before and after the full offline suite. The diff was empty.

## 5. Regression tests

67 F0 tests, all passing (9 profile, 15 cache, 3 leakage, plus the earlier files). Full suite: 423.

**Red-checks (run against deliberately broken implementations inside a single test):**
- **Profile collision:** with exports keyed by the email slug, the collision test **fails** (`test_collision_test_fails_against_the_old_slug_layout`). With the `users.id` layout it passes.
- **API key leakage:** with a cache that writes the API key into the file, the leakage test **fails** with `API key found`. With the real cache it passes. Scope: cache storage only.
- **Lost update (cache):** against the old save (no merge), the lost-update test **fails**; with the fix it passes.
- **Dimension (cache):** against the old key formula, the dimension test **fails**; with the fix it passes.

**Not red-checked against the old code:** the failed-replace, unwritable-folder, truncated-file, unreadable-file and simultaneous-writer tests. The old cache had no error handling, so the first two would fail there by construction, but I have not run that. The other F0 isolation tests were not individually red-checked. The G2 leak was reproduced earlier with a read-only probe on the old code.

## 6. Test results and coverage

- **Profile-collision tests:** 9 passed.
- **All F0 tests:** 67 passed.
- **Existing account-isolation and related files** (`test_embedding_retriever`, `test_memory_workflow`, `test_profile_service`, `test_page_views_ui`, `test_job_finder_ui`, `test_application_insights`, `test_data_isolation`, plus the F0 files): **117 passed**.
- **Full offline suite: 423 passed, 0 failed, coverage 87%** (TOTAL 4175 statements, 559 missed; baseline before F0: 356 passed, 85%). No paid calls.
- F0 module coverage: `owner_paths.py` 100%, `profile_export.py` 100% (measured with the profile and owner-path tests), `api_settings.py` 100%, `embedding_cache.py` 96% (uncovered: the missing-file branch of temporary-file cleanup).

## 7. Two-account verification

### 7a. Browser verification (scratch database and scratch working folder)

Run after the export change, with the same harness as before. The real database and real `data/` and `outputs/` were only read. Throwaway passwords were generated for scratch accounts only, never printed, and not real account passwords. The server ran with an empty `OPENAI_API_KEY`, and the UI's mock LLM and mock embedding options were on.

**Browser checks: 21 of 21 passed.**

| Area | Alice (Account A) sees | Bob (Account B) sees |
|---|---|---|
| Overview greeting | "Welcome back, Alice"; no Bob text | "Welcome back, Bob"; no Alice text |
| My Profile | Her email; not Bob's | His email; not Alice's |
| Applications list (tab text) | Her job; not Bob's | His job; not Alice's |
| History: repeated-gap table | Shown | Empty-state notice; her gap absent |
| Ask Memory (keyword): her report term | Result found | — |
| Ask Memory: other account's report term | "No relevant applications found." | "No relevant applications found." |
| Ask Memory: own term (positive control) | — | Result found |

**Path-level checks: 11 of 11 passed.** Includes the colliding pair `a.b-verify@example.com` and `a-b-verify@example.com`, which share one slug. Their exports are in different folders, each has its own name, the first account's export is unchanged after the second exports, neither path contains the slug, and the legacy `outputs/profiles/` was not created.

**Not covered:**
- Insights gap table is canvas-rendered; checked by notice presence or absence and a screenshot.
- Retrieval checked in keyword mode only.
- Colliding accounts were checked at path level only, not in the browser.
- One machine, one browser (msedge), one session per account.

**Real-tree check:** the real database hash was identical before and after (`a5187919…f792a`). The real `data/` and `outputs/` manifest (paths, sizes, modified times) was unchanged.

### 7b. Function-level and path-level tests

| Check | Result |
|---|---|
| Same posting analysed by both → separate output files; sentinel unchanged | Pass (path-level) |
| Insights for Bob shows only Bob's reports | Pass (function-level) |
| Pasted JD for Alice is not written to or read from Bob's path | Pass (path-level) |
| Embedding search for an empty account returns nothing, with a foreign shared index present | Pass |
| Retrieval never opens or rewrites the shared index file | Pass |
| Chroma: empty account gets nothing from another; deleted vectors dropped | Pass |
| Embedding cache: separate files per account; entries from another instance survive a save | Pass |
| Colliding-slug accounts export to different folders; no overwrite | Pass (9 profile tests) |

## 8. Migration, rollback and backward compatibility (profile export)

- **Migration:** none. Old exports under `outputs/profiles/` are left untouched and are no longer read. The database is the source of truth, and the first Find Jobs or Agent run re-exports to the new location. No data is lost.
- **Rollback:** revert the five code files listed in section 2 (`profile_export.py`, `page_views.py`, `job_finder.py`, `owner_paths.py`, and the test fixture). The old `outputs/profiles/` folders are still there, so the previous behaviour returns. `outputs/users/<id>/` can be deleted at any time; it is regenerated. The database is not changed by either the change or its rollback.
- **Backward compatibility:** the analysis workflows read a file path and need no change. UI labels and pages are the same. The CLI's default profile path (`data/profiles/resume_profile.json`) is not an account export and is unchanged. The legacy `data/profiles/` import (`src/db/json_import.py`) still maps folders by email slug; the collision check for that import is **not** implemented and remains a deferred item.

## 9. Deferred limitations (accepted by you)

1. **No cache eviction.** The JSON cache has no eviction policy and grows with every distinct text embedded for each account and model.
2. **Cross-process read-merge-write is not fully atomic.** Each save merges the file on disk and replaces it atomically with a unique temporary file, but two processes saving in the same instant can still lose one entry. A lost entry costs one re-embed.
3. **API key leakage testing covers cache storage only.** Reports and logs are not tested.
4. **Live OpenAI embedding path remains untested.** No paid calls were made.
5. **Some failure-mode tests have not been red-checked against the old implementation** (listed in section 5).

Also open, not part of this approval:
- **Legacy import collision check** (`src/db/json_import.py`): accounts whose emails share a slug would be imported from one legacy folder. A read-only check is proposed for before any future import.
- **Keyword retrieval** matches report text and resume bullets only. Company and role matching is deferred to a future feature, as you decided.
- **Embedding setup:** `.env` must set `EMBEDDING_MODEL_NAME` and `EMBEDDING_DIMENSION` before real embeddings work.
- **Default shared paths** (`DEFAULT_APPLICATION_OUTPUT_ROOT`, the default embedding index path) remain in code, unused by the web app.
- **Single-user CLI and `main.py`** still use the JSON tracker and `outputs/applications/`.

## 10. Confirmations

- **Real database `data/jobmate.db`:** not modified. Hash `a5187919a1fc909a9ac10e6b259ece5d8a560a9fd8e32093002e7e6d80ef792a` is the same before and after the browser run and the final suite run, and the modified time is still 29 Dec 15:52.
- **Real `data/` and `outputs/` trees:** unchanged by the final suite run and by the browser run, apart from the two test-created artifacts removed in section 4.
- **Legacy files:** nothing deleted or modified by this round. `data/users.json`, `data/applications.json`, `data/profiles/`, `data/applications.before_cleanup.json`, `data/application_embeddings.json`, `data/uploads/pasted_jd.txt`, `outputs/profiles/` are untouched.
- **Passwords and secrets:** no real password changed. Scratch-account passwords were generated, not printed, and exist only in the scratch database. No `.env` value printed or changed.
- **Paid calls:** none. Browser server ran with an empty `OPENAI_API_KEY`. All tests use mock or fake clients.
- **Git:** **no commit made.** HEAD is `0ef3162`. 125 changed or untracked entries are in the working tree.
- **Scope:** F1 and later features have not been started.

## 11. Proposed commit message (not committed)

```
feat: F0 account isolation, embedding cache and request timeouts

- Per-account outputs, uploads, pasted JDs and embedding cache folders
- Profile exports keyed by users.id; slugs are metadata only
- Shared embedding index no longer read or written during retrieval
- Chroma prunes vectors for deleted applications
- Required embedding model and dimension; wrong-size vectors rejected
- Request timeouts (LLM_TIMEOUT_SECONDS) on both OpenAI clients
- Embedding cache: dimension in key, unique temp files, merge before
  save, failed writes logged and non-fatal
- Per-account roots resolved at call time; test fixture keeps tests
  out of the real data/ and outputs/ folders
- Tests: 67 F0 tests, full suite 423 passing
```

## 12. Decision needed

Approve the commit, and confirm the message above, or ask for changes. I will not commit until you approve.
