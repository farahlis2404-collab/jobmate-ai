# Phase 2.5 scope proposal: AI career assistant

Status: **proposal only. Not approved. Nothing implemented.**
Baseline: Phase 2 completed and approved. 356 tests passed, 0 failed, coverage 85%. No Git commit has been made for Phase 2.

> **Decision needed first:** `docs/phase2_database.md` (earlier sections) uses the name "Phase 2.5" for the FastAPI migration. This proposal uses "Phase 2.5" for the AI career assistant scope you asked for. Please confirm which one you mean. The FastAPI work is treated here as a later phase (Phase 3 candidate) and is not part of this scope.

---

## 1. Executive summary

JobMate AI today is a working job-application tracker with a real AI-assisted analysis step. It has a per-account SQLite database, a repository layer, canonical statuses, Saved Jobs, Activity, duplicate detection, and a job analysis pipeline that works without any paid AI call (mock mode is the default).

It is not yet a career assistant. The main gaps are:

- **Two placeholder pages.** Interview Preparation and Skills Gap Analysis only show "coming soon" text.
- **No stored analysis results.** Match results are written to JSON files under `outputs/`, not to the database. Skills gap, interview prep and recommendations cannot be built from history without changing that.
- **The AI assistant has three tools.** `analyze_job`, `ask_memory` and `list_applications`. It cannot answer questions about skills gaps or preparation.
- **Three account-isolation and privacy problems in existing code.** These are more important than any new feature. Details are in section 4 (findings G1 to G3). They were found by reading code and, for G2, by a read-only probe with scratch files.

**Recommended Phase 2.5 scope** (in priority order):

0. **Hardening (prerequisite):** fix the three isolation problems and the embedding cost and configuration problems.
1. **Persist analysis results** per account in the database (schema v3, additive only).
2. **Skills gap across the account's jobs** (deterministic, no AI call).
3. **Interview preparation** per job, generated once and cached (one AI call per job).
4. **Resume tailoring suggestions** per application (deterministic first, AI optional).
5. **History-based next-action recommendations** (rule-based, no AI call).
6. **Coach tool extension** so the assistant can use features 2 and 3.

Not recommended for 2.5: a job search API, LangGraph, a multi-agent orchestrator, career roadmaps and certifications. Reasons are in section 3.

---

## 2. Current architecture assessment

Verified from source (files listed in section 13). The Phase 0 audit (`docs/phase0_audit.md`) was used as a starting point and checked against the code. Where they differ, the code is the reference.

### 2.1 Layers

| Layer | Modules | Notes |
|---|---|---|
| UI (Streamlit) | `src/ui/streamlit_app.py` (navigation), `page_views.py` (604 lines), `workspace_pages.py`, `job_finder.py` (517 lines), `overview_view.py`, `saved_job_actions.py`, `application_tracker_view.py` | 9 main pages and 2 account pages (verified by `tests/test_phase1_navigation.py`). `page_views.py` is close to the 800-line ceiling. |
| Entry points | `src/cli.py` (Typer), `src/main.py` | **Both default to `data/applications.json`**, not the database. See G6. |
| Workflows | `job_analysis_workflow.py`, `resume_profile_workflow.py`, `react_workflow.py`, `application_memory_workflow.py` | Workflows are plain functions. There is no orchestrator. |
| Agents | `jd_parser`, `profile_matcher`, `material_generator`, `resume_parser`, `react_agent`, `reflection_agent`, `application_memory_agent` | Each takes an LLM client. Most have a rule-based path. |
| Tools | `react_tools.py` (3 actions), `application_tracker.py`, `application_status.py`, `application_retriever.py`, `embedding_application_retriever.py`, `chroma_application_retriever.py`, `material_validator.py`, `document_export.py`, `todays_actions.py`, `overview_stats.py`, `activity_feed.py`, `job_identity.py` | |
| Services | `user_library.py` (resumes, Saved Jobs), `profiles.py`, `profile_export.py` | |
| Database | `database.py` (schema version 2, `init_db`, migrations), `models.py`, `repositories.py`, `stores.py` | Every table has an owner column. Repositories filter by owner. |
| Auth | `auth/users.py` | PBKDF2-HMAC-SHA256, 200,000 iterations. |
| Utils | `llm_client.py`, `embedding_client.py`, `demo_mode.py` | |

### 2.2 Agents and their real responsibilities

| Agent | Input | Output | LLM use | Notes |
|---|---|---|---|---|
| `JDParser` | JD text | `ParsedJD` | Optional (`use_llm_jd_parser`, default off) | Rule-based section parser is the default path. |
| `ProfileMatcher` | `ParsedJD`, profile | `MatchResult` (score, gaps, strengths) | Optional (`use_llm_matcher`, default off) | Keyword score: 0.40 required, 0.15 each for preferred, tools, domains, projects (Phase 0 audit; formula not re-derived). |
| `MaterialGenerator` | JD, match, profile | Match report (deterministic), cover letter, LinkedIn message, resume bullets | Cover letter, LinkedIn and bullets only when requested | The match report makes no AI call. |
| `MaterialValidator` | Generated text | Validation message | No | Only runs when a material is generated. |
| `ResumeParser` | Resume text | Profile JSON | Yes, in the resume workflow | Mock available. |
| `ReActAgent` | Question | Answer via tool steps | Yes, one call per step plus a fallback call | `max_steps = 3` (`react_agent.py`, line 8). Three tools only. |
| `ReflectionAgent` | Answer | Reflection result | Yes, only when `react_workflow` enables it | Coverage 30% (lowest among agents). |
| `ApplicationMemoryAgent` | Question, retrieved records | Answer | Yes, one call | Used by `application_memory_workflow`. |

**Assessment:** the agents are small, single-purpose and mostly optional-AI. That is the right shape for this product. They do not need to be merged. What is missing is stored output, not more agents.

### 2.3 Workflows and tools

- **Job analysis** (`run_job_analysis`) is the main pipeline: load JD and profile, parse, match, write files, optionally generate materials, optionally save the application. Default settings make **zero paid AI calls**.
- **ReAct workflow** exposes `analyze_job`, `ask_memory` and `list_applications` to the assistant (`react_tools.py`, verified by grep).
- **Application memory** offers three retrieval modes: keyword, embedding and Chroma (`application_memory_workflow.py`, lines 36 to 53).
- **Retrieval cost:** the embedding and Chroma modes re-embed every record on every query (`embedding_application_retriever.py`, `build_embedding_index`; `chroma_application_retriever.py`, `build_embedding_index`). There is no embedding cache. See G4.

### 2.4 Database and repositories

Tables after schema v2: `users`, `profiles`, `profile_versions`, `resumes`, `jobs` (with `job_key`), `saved_jobs`, `applications`, `application_events`. The database is SQLite through SQLAlchemy 2.x. `init_db` runs versioned migrations and refuses a newer version. `ApplicationRepository.save_records` writes status and detail events. `SavedJobRepository` and `JobRepository` handle Saved Jobs with the duplicate rules approved in Phase 2.

**Not in the database:** match results, match reports, interview content, embeddings, cover letters. These are files under `outputs/` or JSON under `data/`.

### 2.5 AI and LLM integration

- `llm_client.py`: OpenAI-compatible client with `BASE_URL` and `MODEL_NAME` from `.env`. `MockLLMClient` is used when demo mode is on. Retries: 3 attempts (lines 144 to 174). **No explicit request timeout is set** on the OpenAI client (line 134), so the SDK default applies.
- `embedding_client.py`: `MockEmbeddingClient` (64 dimensions) and `OpenAIEmbeddingClient`. See G5 for the configuration problem.
- `.env` currently defines `BASE_URL`, `MODEL_NAME` and `OPENAI_API_KEY`. It does not define `EMBEDDING_MODEL_NAME`. Only variable names were checked; values were not read.

### 2.6 Memory and retrieval

Keyword retrieval works per account (records are passed in). Chroma uses a collection name built from the owner key (`application_memory_workflow.py`, lines 58 to 60), so it is account-scoped. **Embedding retrieval is not account-safe** when an account has no records. See G2.

### 2.7 UI pages and user workflows

| Page | State | Source |
|---|---|---|
| Overview | Working: next action, saved jobs and interview counts, profile completeness, today's actions, recent activity (from events), charts, insights | `page_views.py` `page_dashboard` |
| Find Jobs | Working: paste or file JD, sample, analysis, save this job, search links, cover letter downloads | `job_finder.py` |
| Applications | Working: filter, status change, edit company, role and notes, insights | `application_tracker_view.py` |
| Saved Jobs | Working: form, duplicate rules, remove | `workspace_pages.py`, `saved_job_actions.py` |
| Activity | Working: events, newest first | `workspace_pages.py`, `activity_feed.py` |
| Resume Studio | Working (per Phase 0 audit; not re-run in this review) | `page_views.py` `page_profile` |
| AI Career Coach | Working with three tools | `page_views.py` `page_ai_assistant` |
| Interview Preparation | **Placeholder** ("coming soon", Phase 5 label) | `workspace_pages.py` `page_interview_prep` |
| Skills Gap Analysis | **Placeholder** ("coming soon", Phase 6 label). The UI says missing skills appear in each match report. | `workspace_pages.py` `page_skills_gap` |
| My Profile, Settings | Working | `workspace_pages.py` |

### 2.8 Existing tests and technical debt

- **Suite:** 356 tests, 60 test files, all offline. Live OpenAI tests are excluded unless `JOBMATE_LIVE_TESTS=1`.
- **Coverage (85% total).** Lowest modules from the last full run: `chroma_application_retriever` 17%, `job_analysis_workflow` 47%, `reflection_agent` 30%, `material_validator` 51%, `agent_view` 54%, `embedding_client` 59%, `llm_client` 79%.
- **Debt:** `use_container_width` deprecation in `page_views.py` (Phase 2 report, known issue 3); two parallel stores (JSON for CLI, database for UI); `analyze --app-status` accepts any string.

---

## 3. Existing features audit against the product vision

Status key: **Exists** (working and tested), **Partial** (some of it works), **Missing** (not built).

| Capability | Status | What exists | What is missing |
|---|---|---|---|
| Job discovery | Partial | Search links to LinkedIn and JobStreet (`job_search_links.py`) | No job source. No search API (a deliberate earlier decision). |
| Job matching | Exists | Keyword score, strengths, gaps, optional LLM matcher | Semantic matching. Match results are not stored in the database. |
| Resume analysis | Partial | Parse PDF or DOCX to profile JSON (per Phase 0 audit) | ATS keyword scoring. Before and after comparison. |
| Resume optimisation | Partial | Resume bullets (optional AI), cover letter | Suggestions tied to a specific job's missing keywords. |
| Job description analysis | Exists | Rule-based parser, optional LLM parser, match report | Stored parsed results. |
| Application management | Exists | Statuses, events, notes, edit, duplicate-safe Saved Jobs | Interview dates, reminders, follow-up drafts. |
| Interview preparation | **Missing** | Placeholder page | Questions, practice answers, feedback. |
| Career recommendations | **Missing** | Placeholder for skills gap only | Any recommendation beyond rule-based "today's actions". |
| AI career assistant | Partial | ReAct with 3 tools, memory retrieval | Tools for skills gap and interview preparation. Longer multi-step tasks. |
| Personalised recommendations from profile and history | Partial | Rule-based today's actions and insights from statuses and dates | Use of stored match results and skills gaps. |

**Conclusion:** the foundation for most of the vision exists. The missing piece is stored analysis output, which every feature below depends on.

---

## 4. Identified gaps and problems

Severity: **High** means account data or privacy is at risk. **Medium** means cost, correctness or reliability. **Low** means debt or polish.

### G1. Analysis output files are shared by all accounts (High)

- **Evidence:** `run_job_analysis` builds output paths from the application id (`outputs/applications/<app_id>/...`, `job_analysis_workflow.py`, lines 154 to 172). The id comes from company and role only (`slugify_app_id`). The UI call (`page_views.py`, `page_job_finder`) passes the tracker but **no output paths**, so the defaults apply to every account.
- **Impact:** two accounts that analyse the same posting write to the same files. One account's match report or cover letter can be overwritten by another's. The application record stores these paths, so the wrong account's file can be opened.
- **Fix:** write outputs under an owner-specific folder (for example `outputs/users/<owner_key>/applications/<app_id>/`). Keep reading the old paths for existing records. Do not move existing files automatically.

### G2. Embedding retrieval can read another account's index (High, latent)

- **Evidence:** `EmbeddingApplicationRetriever.retrieve` calls `load_embedding_index()` when the in-memory index is empty. That reads the shared file `data/application_embeddings.json`. The embedding branch (`application_memory_workflow.py`) does not pass a per-owner path.
- **Probe (read-only, scratch files only):** I wrote a fake index with one record belonging to a different account to a file in the scratchpad. A retriever for an account with **zero records** returned that record for a query. So the leak is real in the code path.
- **Current exposure:** `data/application_embeddings.json` is currently empty (0 entries). The only write is `save_embedding_index`, which runs when the index is empty and therefore writes `[]`. So no data is exposed today. Any future change that writes a non-empty index would expose data.
- **Fix:** make the index per owner, or remove the file-based index and keep the in-memory path. Add a regression test for an empty account.

### G3. Pasted job text goes to one shared file (Medium)

- **Evidence:** `job_finder.py` writes pasted text to `data/uploads/pasted_jd.txt` (`PASTED_JD_PATH`). `save_job` reads the file at save time (`_render_save_job`). All accounts use the same path.
- **Impact:** if two accounts analyse at nearly the same time, one account's saved job can receive the other account's job description text.
- **Fix:** use a per-owner path, or pass the text in memory instead of through a file.

### G4. Embedding and Chroma retrieval re-embed everything on every query (Medium, cost)

- **Evidence:** `build_embedding_index` calls `embed_text` for every document on every call (`embedding_application_retriever.py`, lines 96 to 117). The Chroma version does the same, then upserts (`chroma_application_retriever.py`, `build_embedding_index`).
- **Impact:** with real embeddings, cost and latency grow with (records x queries). There is no cache.
- **Fix:** cache vectors by (owner, model, text hash) in a table (schema v3). Recompute only changed text.

### G5. OpenAI embedding client has wrong defaults (Medium, configuration)

- **Evidence:** `OpenAIEmbeddingClient` falls back to `EMBEDDING_MODEL_NAME` or `"gpt-4o-mini"` (`embedding_client.py`, line 52). `gpt-4o-mini` is a chat model, not an embedding model. The provider label is `"gemini"` and the dimension is hard-coded to 3072 (lines 53 and 54). `EMBEDDING_MODEL_NAME` is not in `.env`.
- **Impact:** turning off mock embeddings would fail or produce vectors that do not match the stored dimension. No paid call was made to confirm this, and none should be made without approval.
- **Fix:** require `EMBEDDING_MODEL_NAME` explicitly, detect the dimension from the first response, and correct the provider label. Add mock tests for the configuration check.

### G6. Two sources of truth (Medium)

- **Evidence:** `cli.py` and `main.py` default to `data/applications.json`. The UI uses the database for the signed-in account.
- **Impact:** results from the CLI never appear in the UI, and the CLI cannot see account data. Phase 2 kept the JSON file as a legacy source.
- **Fix:** either make the CLI take an owner argument and use the database, or document the CLI as a JSON-only tool for one-off imports.

### G7. Match results, reports and generated text are not stored in the database (Medium)

- **Evidence:** `save_json(match_result_output_path, ...)` and `save_text(...)` in `job_analysis_workflow.py`. The database holds only the application record and its paths.
- **Impact:** skills gap, interview preparation and recommendations would have to parse files. Files are not account-scoped (G1).
- **Fix:** store the structured match result per owner and per job or application (schema v3, additive). Keep files for downloads.

### G8. LLM requests have no explicit timeout (Medium, reliability)

- **Evidence:** `OpenAI(api_key=..., base_url=...)` in `llm_client.py` (line 134) and `embedding_client.py` (line 51) sets no timeout. The retry loop runs up to 3 times (lines 144 to 174).
- **Impact:** a slow provider can hold a Streamlit run for a long time.
- **Fix:** set an explicit timeout and a retry limit from configuration. Test with a fake client.

### G9. ReAct assistant is limited (Low)

- **Evidence:** `max_steps = 3` is a default parameter (`react_agent.py`, line 8). Three tools only (`react_tools.py`). The fallback path makes an extra LLM call (`react_agent.py`, lines 78 and 176).
- **Impact:** the assistant cannot answer questions about skills gaps or interview preparation. Each answer can cost up to four calls.
- **Fix:** add tools (section 5, F6). Keep the step limit configurable and log the number of calls per answer.

### G10. Placeholder pages (Low, product gap)

Interview Preparation and Skills Gap Analysis say "coming soon". These are the two most visible gaps against the product vision.

### G11. Test debt in AI-heavy modules (Low)

Coverage is low in `chroma_application_retriever` (17%), `job_analysis_workflow` (47%), `reflection_agent` (30%), `material_validator` (51%). These are the modules the Phase 2.5 features will use. They need tests before new code is built on top.

### G12. Keyword matching only (Low, quality)

`ProfileMatcher` matches words and short phrases (`expand_term`, `text_matches_profile`). It misses synonyms and paraphrases. The optional LLM matcher fixes this but costs a call per analysis and is off by default. This is acceptable for 2.5 if the LLM matcher stays optional.

### G13. Deprecations and file size (Low)

`use_container_width` is deprecated in `page_views.py`. `page_views.py` is 604 lines. The ceiling is 800 lines. Adding Phase 2.5 pages to it will exceed the ceiling, so the new pages should go in their own modules.

---

## 5. Recommended Phase 2.5 features

Each feature lists: what it does, why it is needed, the problem it solves, where it fits, which files change, whether the database changes, dependencies, complexity, and priority.

Complexity: **Low**, **Medium**, **High**. Priority: **High**, **Medium**, **Low**.

### F0. Hardening (prerequisite)

- **What:** fix G1 (owner-specific output folders), G2 (owner-safe embedding index), G3 (owner-safe pasted JD), G4 (embedding cache), G5 (embedding configuration), G8 (explicit LLM timeout).
- **Why:** these are real privacy and cost problems. Every later feature would build on them.
- **Problem solved:** cross-account exposure, repeated paid calls, unsafe defaults.
- **Fit:** `job_analysis_workflow.py`, `page_views.py`, `job_finder.py`, `application_memory_workflow.py`, `embedding_application_retriever.py`, `chroma_application_retriever.py`, `embedding_client.py`, `llm_client.py`.
- **Database:** adds an `embedding_cache` table in schema v3 (owner_id, model, text_hash, vector JSON). No existing table changes.
- **Dependencies:** none. F0 comes first.
- **Complexity:** Medium. **Priority:** High.

### F1. Persist analysis results

- **What:** store each analysis's structured match result per owner, linked to the job and, when saved, the application. Store the profile version used.
- **Why:** F2, F3, F4 and F5 need stored results, not files (G7).
- **Problem solved:** results are not queryable, and files are not account-scoped.
- **Fit:** `job_analysis_workflow.py` (write after match), `repositories.py` (new `AnalysisRepository`), `services/user_library.py` (read helpers).
- **Database:** new table `analyses` in schema v3: owner_id, job_id (nullable), application_app_id (nullable), profile_version_id (nullable), match_score, payload JSON, created_at. Additive only.
- **Dependencies:** F0 (owner-safe output paths).
- **Complexity:** Medium. **Priority:** High.

### F2. Skills gap across the account's jobs

- **What:** a page section that counts the most frequent missing required and preferred skills across all of the account's analyses and saved jobs, with the jobs each one affects. No AI call.
- **Why:** this is the placeholder page the product vision asks for, and it needs no paid calls.
- **Problem solved:** the user cannot see which skills keep blocking applications.
- **Fit:** new `src/tools/skills_gap.py` (pure function over `analyses`), new page in `workspace_pages.py` (replaces `page_skills_gap`).
- **Database:** reads `analyses` (F1). No new table.
- **Dependencies:** F1.
- **Complexity:** Low to Medium. **Priority:** High.

### F3. Interview preparation per job

- **What:** for a saved or analysed job, generate likely questions (technical and behavioural) from the JD and the profile, with a short answer outline for each. Generate once, store, and reuse. The user can regenerate on demand.
- **Why:** the product vision lists it, and the page is a placeholder.
- **Problem solved:** the user has no preparation tied to the specific job.
- **Fit:** new agent `InterviewPrepAgent` (or a function in `material_generator.py`; see section 6), new prompt in `src/prompts/`, new page `page_interview_prep` in its own module, new repository method.
- **Database:** new table `interview_prep` (owner_id, job_id, prompt_hash, model, content JSON, created_at), unique on (owner_id, job_id, prompt_hash).
- **Dependencies:** F1 (job and profile context), F0 (embedding and cost controls, not strictly required).
- **AI cost:** exactly one call per job and prompt version, then cached. Mock by default.
- **Complexity:** Medium to High. **Priority:** High.

### F4. Resume tailoring suggestions per application

- **What:** for an application, list the missing keywords from its match (already computed), and suggest where the user could add them in their resume or bullets. Deterministic suggestions first. An optional AI rewrite of one bullet on request.
- **Why:** it turns existing gap data into action. It is the practical part of "resume optimisation".
- **Problem solved:** gaps are listed, but the user does not know what to change.
- **Fit:** new `src/tools/resume_tailoring.py` (deterministic), optional call in `material_generator.py` (existing `generate_resume_bullets`), UI in `application_tracker_view.py` or a new section.
- **Database:** reads `analyses` (F1). No new table.
- **Dependencies:** F1.
- **Complexity:** Medium. **Priority:** Medium.

### F5. History-based next-action recommendations

- **What:** extend "today's actions" with rules that use stored analyses and history: for example, saved jobs with a high match and no application, applications waiting for a follow-up, and repeated missing skills.
- **Why:** it makes recommendations personal without a new AI call.
- **Problem solved:** the Overview shows generic actions, not ones based on the user's actual data.
- **Fit:** `src/tools/todays_actions.py` (add rules), `overview_view.py`.
- **Database:** reads `analyses`, `saved_jobs`, `applications`, `application_events`. No new table.
- **Dependencies:** F1 for the match-based rules; the event-based rules work today.
- **Complexity:** Low to Medium. **Priority:** Medium.

### F6. Coach tools for the assistant

- **What:** add two read-only tools to `react_tools.py`: `skills_gap` (F2) and `interview_prep_for_job` (F3, cached only). Keep the step limit.
- **Why:** the assistant can then answer the questions it cannot answer today.
- **Problem solved:** G9.
- **Fit:** `react_tools.py` (`validate_tool_args`, `ToolExecutor`), `react_agent.py` (prompt text only).
- **Database:** none.
- **Dependencies:** F2, F3.
- **Complexity:** Low. **Priority:** Medium.

### Not recommended for Phase 2.5

| Item | Reason |
|---|---|
| Job search API | Needs a provider decision and key. Earlier decision: not yet. |
| LangGraph or a general orchestrator | The current workflows are simple sequences. A graph adds complexity without a clear benefit yet. Revisit if loops and branching grow. |
| Career roadmap and certifications | Needs a source of truth for courses and links. Large scope with unclear accuracy. |
| FastAPI | Separate phase (see the decision note at the top). |
| Semantic matching for every analysis | Costs one call per analysis. Keep the optional LLM matcher instead. |

---

## 6. Proposed technical architecture

### 6.1 Agents: keep, improve, add

| Decision | Agent or module | Reason |
|---|---|---|
| Keep | `JDParser`, `ProfileMatcher`, `MaterialValidator`, `ResumeParser` | Each does one job. Rule-based paths work. |
| Keep, improve | `ReActAgent` | Make `max_steps` configurable. Log calls per answer. Add F6 tools. |
| Keep, optional | `ReflectionAgent` | Used only when enabled. Add tests (30% coverage). |
| Keep | `ApplicationMemoryAgent` | One call per question. No change needed. |
| Improve | `MaterialGenerator` | Split deterministic report from optional AI text. The report already makes no AI call. |
| Add | `InterviewPrepAgent` (F3) | Distinct output, cached, one call per job. A separate agent keeps the prompt and schema isolated. |
| Do not add | Skills-gap agent | F2 is deterministic. An AI agent would add cost for no gain. |
| Do not add | Resume-tailoring agent | F4 is deterministic. An optional AI rewrite can be a function. |
| Do not add | Orchestrator | The workflows are short sequences. Revisit only when a feature needs branching across more than two agents. |

**Summary:** two new components (`InterviewPrepAgent` and deterministic tools). No new orchestrator.

### 6.2 How agents share information

- Pass a single **analysis context** (parsed JD, match result, profile version id, job id) as a plain dictionary or Pydantic model. Each step reads from it and returns a new value (immutable style, as in the project rules).
- Read shared results from the database (`analyses`), not from files. Agents never read each other's output files.
- Keep one writer per table: the analysis workflow writes `analyses`; the interview prep service writes `interview_prep`.

### 6.3 Preventing unnecessary LLM calls and token use

1. **Cache by content:** key = (owner, job, prompt version, model, hash of JD and profile). Reuse until a key changes.
2. **Deterministic first:** F2 and F4 suggestions run without AI.
3. **Default to mock:** the demo mode default stays on. Live calls require the user to turn it off.
4. **Bounded prompts:** cap the JD and profile text sent to the model (for example, the first N characters of the requirements section), and report the size in the UI.
5. **Limit steps:** ReAct `max_steps` stays at 3 by default. Each fallback call is logged.
6. **Embedding cache** (F0): vectors are stored and reused, not recomputed on every query.
7. **Count calls:** log the number of LLM calls per user action, so cost can be checked during testing.

---

## 7. Database impact assessment

### 7.1 Planned schema changes (schema version 3, additive only)

| Table | Columns (summary) | Written by | Purpose |
|---|---|---|---|
| `analyses` | id, owner_id, job_id, application_app_id, profile_version_id, match_score, payload JSON, created_at | Analysis workflow (F1) | Stored match results for F2 to F5 |
| `interview_prep` | id, owner_id, job_id, prompt_hash, model, content JSON, created_at | Interview prep service (F3) | Cached questions per job |
| `embedding_cache` | id, owner_id, model, text_hash, vector JSON, created_at | Embedding client wrapper (F0) | Avoid recomputing vectors |

Each table has `owner_id` with a foreign key to `users`, a unique key that includes `owner_id`, and every repository method filters on `owner_id`.

### 7.2 Safety rules

- **No destructive migration.** No table is dropped or renamed. No column is removed or changed. Existing rows are not rewritten.
- **Idempotent migration.** `init_db` runs migration 3 only when the stored version is 2. A rerun does nothing.
- **Refuse newer versions.** Already in place (Phase 2).
- **Backup before migration.** Copy `data/jobmate.db` to `outputs/backups/pre-phase2.5/` with a timestamp, and record its size and checksum, before running migration 3 on the real database.
- **Rollback.** Stop the app, restore the backup copy over `data/jobmate.db`, and restart. Because migration 3 is additive, the Phase 2 code runs on the restored file.
- **Account isolation.** Every new table has `owner_id`. Tests create two accounts and confirm that one cannot read or write the other's rows (extend `tests/test_data_isolation.py`).
- **Legacy files.** `data/applications.json`, `data/profiles/`, `data/users.json` and existing `outputs/applications/` are not deleted or moved. New outputs use the owner-specific path (G1). Old paths are still read.
- **Real database.** No change to `data/jobmate.db` during planning or development. All migration tests use temporary databases. Real-database migration happens only after your approval, using the backup step above.

### 7.3 Environment and secrets

- No new secret is needed for F1 to F6.
- `EMBEDDING_MODEL_NAME` is needed only when real embeddings are turned on (G5). Its value must not be printed or committed.
- No change to `.env` is proposed in this planning phase.

---

## 8. Testing strategy

### 8.1 Layers

| Layer | What to test | Examples |
|---|---|---|
| Unit | Pure functions | `skills_gap` aggregation, `resume_tailoring` suggestions, `record_for_tracker`, `normalise_url` |
| Integration (database) | Repositories and migrations on temporary SQLite files | `AnalysisRepository` save and list, migration 3 on a schema-2 file, owner filters |
| Workflow | Full functions with mock LLM | Analysis writes `analyses`, interview prep calls the model once and then reads cache |
| UI (AppTest) | Each new page renders and handles empty and populated states | Skills gap page, interview prep page, Overview recommendations |
| AI/LLM mock | Scripted client that returns fixed JSON, and a call counter | Assert the call count (for example, one call per job, zero on second view) |
| Regression | Phase 2 behaviour | Status preservation on re-analysis, Saved Jobs duplicates, Activity order, isolation, canonical statuses |
| Security | Cross-account checks | Two accounts, shared posting, empty account with shared index (G2 regression test) |
| Browser | Scratch database only | Smoke test of each new page, with screenshots and text checks where the DOM allows |

### 8.2 Rules

- All default tests are offline. Live tests stay behind `JOBMATE_LIVE_TESTS=1` and need explicit approval before any run.
- Use `tmp_path` for every output file. Never write to `outputs/` or `data/` during tests.
- Each feature has at least one test per acceptance criterion in section 12.

### 8.3 Coverage target

- **Baseline:** 85% total (Phase 2).
- **Overall target for Phase 2.5:** keep at least **85%**. Do not let the total fall below the baseline.
- **New modules:** at least **90%** each.
- **Existing debt to improve:** `job_analysis_workflow` from 47% to at least 70%; `chroma_application_retriever` from 17% to at least 60% (using `tmp_path`); `reflection_agent` from 30% to at least 60%.

---

## 9. Implementation roadmap

Each step ends with tests, a scratch-database check and a short report. No step starts until the previous one is approved.

| Step | Scope | Depends on | Gate to next step |
|---|---|---|---|
| 0 | Review and approval of this proposal | none | Your approval of scope and decision note |
| 1 | F0 hardening (G1, G2, G3, G4, G5, G8) with regression tests | none | Full suite passes; isolation tests pass; no paid call made |
| 2 | Schema v3 and F1 `analyses` (additive) with backup procedure tested on a copy | Step 1 | Migration tests pass; scratch copy migrated and checked |
| 3 | F2 skills gap page | Step 2 | UI tests pass; browser check on scratch copy |
| 4 | F3 interview preparation with cache and mock tests | Step 2 | Call-count test passes; browser check on scratch copy |
| 5 | F4 resume tailoring and F5 recommendations | Step 2 | Unit and UI tests pass |
| 6 | F6 coach tools | Steps 3 and 4 | Tool tests pass; step limit unchanged |
| 7 | Coverage and debt (G11, G13) | Steps 1 to 6 | Coverage at or above target in section 8.3 |
| 8 | Final report and browser verification | Steps 1 to 7 | Your approval; no commit until you ask |

Estimated effort: Steps 1 to 2 are the largest. Steps 3 to 5 are each smaller. Exact durations depend on how many items you approve.

---

## 10. Risks and mitigation

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Migration damages existing data | Low | High | Additive only; backup before migration; rollback tested on a copy; isolation tests |
| Unexpected LLM cost during testing | Medium | Medium | Mock by default; call-count tests; no live tests without approval |
| Interview prep output is poor or inaccurate | Medium | Medium | Show the JD and profile sections used; label output as a draft; cache and allow regeneration |
| Skills gap misleads because matching is keyword-based | Medium | Low | Show the matched terms; state the method on the page; note that the optional LLM matcher is more accurate |
| Owner-specific output paths break old links | Medium | Medium | Keep reading old paths; do not move files; test both |
| Embedding configuration breaks retrieval when turned on | Medium | Medium | Explicit configuration check (G5); keep mock as default; test the check |
| Scope creep into recommendations and career roadmaps | High | Medium | Section 5 scope is fixed; roadmap and search API are out of scope |
| Streamlit reruns repeat work | Medium | Low | Cache by key (section 6.3); test that a rerun makes no new call |
| `page_views.py` passes 800 lines | High | Low | New pages in their own modules (G13) |
| Real-database changes outside approval | Low | High | No real-database writes until approved; backup step; checksum |

---

## 11. Estimated complexity and priorities

| ID | Feature | Complexity | Priority | DB change | AI calls (default) |
|---|---|---|---|---|---|
| F0 | Hardening (G1 to G5, G8) | Medium | High | Additive (`embedding_cache`) | None |
| F1 | Persist analysis results | Medium | High | Additive (`analyses`) | None |
| F2 | Skills gap across jobs | Low to Medium | High | None | None |
| F3 | Interview preparation | Medium to High | High | Additive (`interview_prep`) | One per job, cached |
| F4 | Resume tailoring suggestions | Medium | Medium | None | None (optional rewrite) |
| F5 | History-based recommendations | Low to Medium | Medium | None | None |
| F6 | Coach tools | Low | Medium | None | Unchanged |

**Why this order:** F0 removes the privacy and cost risks that every later feature would inherit. F1 is the data foundation. F2 and F3 are the two placeholder pages the product vision asks for. F4 and F5 use the same data. F6 needs F2 and F3 first.

---

## 12. Acceptance criteria

**Hardening (F0)**
- Two accounts that analyse the same posting each get their own output files. Neither account's record points to the other's file.
- An account with no applications gets no results from the shared embedding index, even when that file contains data (regression test for G2).
- Pasted job text is kept per account; a saved job never receives another account's text (test with two accounts).
- Embedding vectors are reused from cache on repeated queries; a test shows zero new embed calls on the second query.
- Real embedding configuration is checked, and a missing `EMBEDDING_MODEL_NAME` produces a clear message (no call is made).
- LLM client has a timeout set from configuration.

**Analysis results (F1)**
- Each analysis writes one `analyses` row for the signed-in account. Other accounts cannot read it.
- Migration 3 adds tables without changing existing rows (checked by comparing row counts and checksums before and after, on a copy).

**Skills gap (F2)**
- The page lists the most frequent missing skills across the account's analyses, with the count and the jobs affected.
- The page shows an empty state for a new account and never shows another account's skills.
- No AI call is made (call-count test).

**Interview preparation (F3)**
- Opening a job's preparation makes at most one AI call per prompt version; a second view makes none (call-count test).
- Output shows the JD and profile sections used.
- Regeneration creates a new cached item and does not delete the old one.
- Another account cannot open the preparation for a job it did not analyse.

**Resume tailoring (F4)**
- Each missing required skill for an application has at least one suggestion, and no suggestion invents experience the profile does not contain (tested on sample data).

**Recommendations (F5)**
- Each recommendation names the data it is based on.
- Existing "today's actions" tests still pass.

**Coach tools (F6)**
- The assistant can call `skills_gap` and `interview_prep_for_job` with valid arguments and gets an error for invalid ones.
- The step limit is still enforced.

**Whole phase**
- Full suite passes. Coverage is at least 85% overall and at least 90% for each new module.
- All Phase 2 regression tests pass unchanged.
- Browser check on a scratch copy of the database for each new page. No change to the real database.
- No Git commit until you ask for one.

---

## 13. Files inspected

Read or searched during this review (read-only):

- Documentation: `docs/phase0_audit.md` (first 60 lines and the table of contents), `docs/phase2_database.md` (earlier sections, decisions and status), `docs/workflow_design.md` (listed, not read in full). `README.md` was **not** used as a basis for any claim.
- Workflows: `src/workflows/job_analysis_workflow.py` (parts), `application_memory_workflow.py`, `react_workflow.py` (signatures), `resume_profile_workflow.py` (signature).
- Agents: `src/agents/react_agent.py` (structure and call sites), `reflection_agent.py` (signatures), `application_memory_agent.py`, `profile_matcher.py` (signatures), `material_generator.py` (signatures), `jd_parser.py` (signatures), `resume_parser.py` (signatures).
- Tools: `src/tools/react_tools.py` (action names), `application_tracker.py`, `embedding_application_retriever.py` (parts), `chroma_application_retriever.py` (parts), `job_search_links.py` (listed).
- Database: `src/db/repositories.py` (parts), `src/db/models.py` (listed through Phase 2 report), `src/db/database.py` (listed through Phase 2 report).
- UI: `src/ui/streamlit_app.py` (navigation grep), `src/ui/page_views.py` (function list, analysis call, storage paths), `src/ui/job_finder.py` (pasted JD path, save path), `src/ui/workspace_pages.py` (function list).
- Utils: `src/utils/llm_client.py` (client construction, retry loop), `src/utils/embedding_client.py` (defaults, dimension).
- CLI: `src/cli.py` and `src/main.py` (default tracker paths).
- Data (read-only, counts only): `data/application_embeddings.json` (0 entries), `outputs/applications/` (folder names), `.env` (variable names only, values not read).
- Tests and coverage: results from the last full run in this session (356 passed, 85%). The test directory was listed, not opened.
- Probes (scratch files only, no API calls): one read-only retrieval probe with a fake index in the scratchpad.

## 14. Confirmation

- **No source code was modified.** `src/` is unchanged by this review.
- **No database schema or data was changed.** `data/jobmate.db` was read only through the app's own code path in earlier steps and not written in this review.
- **No migrations were run.**
- **No files were deleted, renamed or moved.** Legacy JSON and `outputs/` are untouched.
- **No environment variables, passwords or secrets were changed or printed.** `.env` was checked for variable names only.
- **No packages were installed.**
- **No Git commit was made.**
- **No AI or embedding API was called.**
- **Phase 2.5 implementation has not started.** This document is the only file created.

Only file created by this review: `docs/phase2_5_scope_proposal.md`.
