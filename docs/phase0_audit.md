# Phase 0: Audit and Implementation Plan

Scope: read-only audit of the current JobMate AI codebase. No source code was changed in this phase.

Written for: the project owner, to decide the next phases.

## 1. Current architecture

```
Streamlit UI (src/ui)                 CLI (src/cli.py, src/main.py)
  streamlit_app.py  -> st.navigation     |
  page_views.py     -> 6 pages           |
        |                                |
        v                                v
Workflows (src/workflows)  ----------------------------------------
  job_analysis_workflow    JD parse -> profile match -> materials -> validate -> save
  resume_profile_workflow  resume text -> ResumeParser (LLM or mock) -> profile JSON
  react_workflow           ReActAgent loop -> ReflectionAgent (optional)
  application_memory_workflow  keyword | embedding | chroma retrieval -> answer
        |
Agents (src/agents)        Tools (src/tools)             Utils (src/utils)
  jd_parser                  application_tracker (JSON)     llm_client (OpenAI-compatible, Mock)
  profile_matcher            application_retriever          embedding_client
  material_generator         chroma_application_retriever   demo_mode
  resume_parser              embedding_application_retriever
  react_agent                react_tools (tool registry)
  reflection_agent           material_validator, document_export
  application_memory_agent   profile_manager (JSON per owner)
                             application_insights, contact_details, todays_actions

Storage today: JSON files only
  data/applications.json            shared by all accounts
  data/profiles/<owner>/*.json      per account, plus history/
  data/users.json                   PBKDF2 hashes (git-ignored)
  outputs/applications/<id>/        match report, cover letter (md, docx, pdf), LinkedIn message, bullets
  data/chroma_db/                   Chroma vector store
```

Dependencies (`requirements.txt`): openai, pydantic, python-dotenv, streamlit, pandas, altair, chromadb, langchain, langchain-openai, langchain-google-genai, pypdf, python-docx, fpdf2, typer, rich, pytest. Docker files exist, but the container only runs the CLI (`python -m src.main`).

## 2. Feature inventory against the requested spec

| Spec area | What exists | Gap |
|---|---|---|
| Overview | Charts (dashboard_view), gap and waiting insights, "Today's actions" | Welcome, interview reminders, recent activity, recommended jobs, resume score, AI recommendations |
| Find Jobs | Paste JD or file, match score, gaps, saved analysis, search links (LinkedIn, JobStreet) | Search API (no key yet, by decision), salary/type/location filters, separate Saved Jobs |
| Applications | Statuses, notes, edit company and role, match report download, status change | Spec statuses (Saved, Assessment, Offered) do not match code (interested, offer); no interview dates, reminders, or follow-up email draft (LinkedIn message only) |
| Resume Studio | Upload (PDF or DOCX), parse, bullet generation, cover letter exports | ATS keyword suggestions, original vs improved comparison, skill and experience extraction shown as a studio |
| AI Career Coach | ReAct agent (3 tools), keyword, embedding and Chroma memory | Career paths, certifications, roadmaps, learning resources |
| Interview Preparation | None | Entire module |
| Skills Gap Analysis | Missing skills per JD (inside match report) | Module across target roles, learning plan |
| My Profile, Settings | Profile on Resume page; sign-in and sign-out | Separate account area, settings page |

## 3. Agent architecture: what each agent does

| Agent | Input | Output | Uses LLM? | Notes |
|---|---|---|---|---|
| JDParser | JD text | ParsedJD (company, role, required, preferred, tools, domains) | Optional (LLM or rules) | Section parser with bullet and plain-line rules |
| ProfileMatcher | ParsedJD, profile | MatchResult (score 0 to 1, gaps, strengths) | Optional LLM matcher | Score = 0.40·required + 0.15·preferred + 0.15·tools + 0.15·domains + 0.15·projects. Keyword-based. |
| MaterialGenerator | ParsedJD, MatchResult, profile | Match report (deterministic), cover letter, LinkedIn message, resume bullets (LLM prompts) | Cover letter, LinkedIn, bullets use LLM | Prompts in `src/prompts/` |
| MaterialValidator | generated text | validation result | No | Checks outputs against the source data |
| ResumeParser | resume text | profile dict | LLM or mock | `normalize_profile` enforces shape |
| ReActAgent | user request | final answer, observations | LLM per step (max 3) | Returns JSON decisions parsed from text; 3 tools: analyze_job, ask_memory, list_applications |
| ReflectionAgent | answer, observations | ReflectionResult (passed, issues, revised answer) | LLM, one extra call per run | LangChain path used only when not in mock or demo mode |
| ApplicationMemoryAgent | query, retrieved records | answer | LLM | Formats retrieved context |

Specialised responsibilities already exist. The spec's six agents map as follows:
- Job Search: missing (no API yet).
- Resume Analysis: ResumeParser, partial.
- Job Matching: JDParser + ProfileMatcher.
- Career Advisor: ReActAgent with memory, partial.
- Interview Preparation: missing.
- Application Management: ApplicationTracker and the ReAct `list_applications` tool.

## 4. Should LangGraph be used?

Current ReAct loop: a Python `for` loop. Each step asks the LLM for JSON, validates it, runs one tool, and records an observation. It stops on `final_answer` or after 3 steps. Reflection runs as a separate step afterwards.

What LangGraph would add here:
- Explicit state and nodes, with conditional edges (for example, retry the matcher, or skip save when validation fails).
- Checkpointed state, so a run can resume after a failed step.
- Human-approval interrupt before an external action (sending an e-mail). This is useful only once the app does external actions. It does not do that today.
- A visible graph for the portfolio.

What it does not add yet:
- The core job analysis is a fixed pipeline. A plain function chain is already clear.
- The ReAct loop is small (about 200 lines). Replacing it now would move risk without a new capability.

Recommendation:
1. Keep ReActAgent and the existing agents for Phases 1 to 5.
2. In Phase 8, build a LangGraph orchestrator with these nodes: route request, analyse job, retrieve memory, generate materials, reflect, approval gate, save. Each existing agent becomes a node unchanged.
3. Add LangGraph only where the graph gives an advantage: approval interrupt and state persistence. Explain this in the portfolio write-up, not as a rewrite.

## 5. Issues found

Severity follows the project rules: CRITICAL blocks, HIGH should be fixed before merge, MEDIUM should be considered, LOW is optional.

| # | Severity | Finding | Where | Impact |
|---|---|---|---|---|
| 1 | HIGH | Applications are one shared file, `data/applications.json`, for every account. Overview and Applications read it without owner filtering. | `application_tracker_view.py`, `page_views.py` (dashboard), `react_tools.py` | Account A can see account B's records on a public demo. Profiles are per account, so the two stores disagree. |
| 2 | HIGH | No logging. No module in `src/` imports `logging`. About 60 `print()` calls exist outside the CLI. | `src/` | Errors are hard to trace on a deployed app. Conflicts with the project rule on logging. |
| 3 | HIGH | Public host storage is not persistent. `users.json` and all JSON data reset on free hosts. | `data/`, `src/auth/users.py` | Owner login and records disappear after a restart. The SQLite plan (Phase 2) fixes this only if the database file is kept. |
| 4 | MEDIUM | ReAct parse failure on step 1 returns "The agent failed to parse the LLM decision" with no answer. | `react_agent.py` (`parse_error_no_observations`) | A plain-text LLM reply, which is common, ends the run. |
| 5 | MEDIUM | The default file paths `data/applications.json`, `data/candidate_profile.example.json` and similar are repeated in about 6 places. | `react_agent.py`, `react_workflow.py`, `react_tools.py`, `page_views.py`, `job_finder.py` | Changing storage means editing many files. The repository layer fixes this. |
| 6 | MEDIUM | Tool defaults disagree. `analyze_job` defaults `use_mock_llm` to True inside the tool, while the workflow passes its own value. | `react_tools.py` | Confusing behaviour when the workflow is set to real LLM. |
| 7 | MEDIUM | Two test modules (`test_react_agent.py`, `test_chroma_retriever.py`) are scripts that run code at import, and need an OpenAI key. They are excluded from the run. | `tests/` | About 2 of 28 test modules are not tested. |
| 8 | MEDIUM | Test coverage is not measured. The `coverage` package is not in the venv, so the 80% rule is not verified. | `.venv` | Cannot show the coverage target is met. |
| 9 | MEDIUM | Profile folder names can collide. `farah.x@` and `farah-x@` both become the same slug. | `profile_manager.py` (`slugify_profile_name`) | Two accounts can overwrite each other's profiles. |
| 10 | MEDIUM | Keyword matching gives false positives. Example: "SQL Accounting" matches the SQL skill. | `profile_matcher.py` | Overstated match scores. |
| 11 | MEDIUM | `ApplicationTracker.add_application` and `update_status` change dicts in place. | `application_tracker.py` | Breaks the immutability rule and makes bugs harder to trace. |
| 12 | MEDIUM | Name in the profile is guessed from the first resume line. | `contact_details.py` | Wrong name in cover letters until the user corrects it. |
| 13 | LOW | `st.dataframe(use_container_width=...)` deprecation warning remains in the memory section. | `page_views.py` | Warning only. |
| 14 | LOW | The ReflectionAgent makes an extra LLM call per run. | `react_workflow.py` | Cost and latency. |
| 15 | LOW | The status docstring in `application_tracker.py` shows an old format using `=`. | `application_tracker.py` (save_applications) | Misleading documentation only. |
| 16 | Open | The `.env` key's validity is unverified (401 reports earlier). The stale env var was cleared, but the key was not tested. | `.env` | Real LLM calls may still fail. |
| 17 | Open | The original test module `test_application_tracker_details.py` was overwritten and is not recoverable. | `tests/` | Some earlier tests are lost. |

No CRITICAL findings. Security basics are in place: `.env`, `data/users.json`, profiles, uploads and outputs are git-ignored, passwords are PBKDF2 hashed, and demo mode blocks paid calls and uploads for visitors. Before a public deploy, bind the server, move secrets into the host's secret store, and fix item 1.

## 6. Data model (SQLite, Phase 2)

Proposed tables, managed with SQLAlchemy ORM and a repository layer. File: `data/jobmate.db`. Connection string from an environment variable such as `JOBMATE_DB_URL`, defaulting to `sqlite:///data/jobmate.db`.

| Table | Purpose | Key columns |
|---|---|---|
| users | Accounts | id, email (unique), password_hash, created_at |
| profiles | Profile header per user | id, user_id, name, contact (name, email, phone), created_at |
| profile_versions | History of profile JSON | id, profile_id, data (JSON text), created_at |
| jobs | Job descriptions | id, user_id, company, role, source_url, jd_text, parsed_json, created_at |
| saved_jobs | Saved from Find Jobs | id, user_id, job_id, saved_at |
| applications | Tracker records | id, user_id, job_id, status, match_score, notes, company, role, applied_at, interview_at, created_at, updated_at |
| application_events | Activity feed and status history | id, user_id, application_id, event_type, detail, created_at |
| documents | Generated files | id, application_id, kind (report, cover_letter_md, docx, pdf, linkedin, bullets), path, created_at |
| interview_sessions | Phase 5 | id, user_id, job_id, question, answer, feedback, score, created_at |
| skill_assessments | Phase 6 | id, user_id, target_role, gap_json, roadmap_json, created_at |

Status values for `applications`, matching the spec: saved, applied, assessment, interview, offered, rejected, withdrawn. Existing values map as: interested → saved, offer → offered.

Migration: a one-time script reads `data/applications.json` and `data/profiles/` into the tables. The owner of each old record is set to the owner account, and originals are kept as files.

## 7. Repository layer

Business code talks only to repository interfaces, for example `ApplicationRepository.list_for_user(user_id)`. The SQLite implementation lives in one module. The JSON implementation stays during migration, then is removed. PostgreSQL later means a new implementation and a new URL, not changes to the UI.

## 8. Phased plan

Each phase: state the changes, list the files, implement, add tests, run the full suite, and check the affected pages with AppTest.

| Phase | Goal | Main work | Exit check |
|---|---|---|---|
| 0 | Audit (this document) | Done. Decisions recorded. | Owner reviews this document |
| 1 | UI and navigation | 9-item sidebar (Overview, Find Jobs, Applications, Saved Jobs, Activity, Resume Studio, AI Career Coach, Interview Preparation, Skills Gap Analysis). Profile and Settings move to an account menu. Overview redesign with welcome, stats, and "Your Next Best Action" from real data. Standard components. Keep the brown and gold palette. | Pages render; navigation works; no new data storage |
| 2 | Storage | SQLAlchemy models, repositories, migration from JSON, `jobmate.db` in DBeaver | Records persist after restart; migration test passes; owner separation fixed (item 1) |
| 3 | Applications, Saved Jobs, Activity | Spec statuses, interview dates, reminders, follow-up draft, event log, saved jobs list | CRUD tests on repositories; UI checks |
| 4 | Resume Studio | Keyword suggestions (ATS), original vs improved comparison, no invented claims | Tests that every suggested bullet cites profile data |
| 5 | Interview Preparation | Question generation from JD and profile, answer evaluation, STAR guidance, progress tracking | Tests with mock LLM; real LLM checked by owner |
| 6 | Skills Gap and Career Coach | Gap per target role, learning roadmap, certification suggestions with source links only | Gap report tests; no unsourced certifications |
| 7 | Job search adapter | Interface for JSearch or Adzuna, disabled until a key is set. Manual JD and URL input stays. | Adapter tests with recorded fixtures; no fabricated listings |
| 8 | LangGraph orchestrator | Graph over the existing agents, approval gate before external actions, checkpointed state | Graph tests; existing ReAct tests still pass |

Ordering decision: Phase 2 (storage) is needed before Phases 3 to 8, but Phase 1 can go first because it does not depend on storage. This follows your priority order.

## 9. Decisions still open

1. Phase 1 scope: keep the 9 items in one sidebar, with Profile and Settings in an account menu. Confirm this is what you want.
2. Owner account on a public host: keep `users.json` for now, or store accounts in `jobmate.db` in Phase 2 (recommended).
3. Whether to install `pytest-cov` now to measure the 80% coverage target.
4. Restore the lost tracker test file from a copy, if you have one.

## 10. Next step

After you review this plan, start Phase 1 (UI and navigation). Phase 1 does not change storage or agents.
