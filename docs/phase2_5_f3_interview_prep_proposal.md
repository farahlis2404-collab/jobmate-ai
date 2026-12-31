# F3: Interview preparation per job (proposal)

Status: **draft for your review. Nothing implemented, no migration, no commit, no paid call.**

Source: [phase2_5_scope_proposal.md](phase2_5_scope_proposal.md) section 5, F3. This document turns that plan into a buildable design and lists the decisions I need from you.

## 1. Goal

For one analysed job, show likely interview questions (technical and behavioural), each with a short answer outline drawn from the job post and the user's profile. Generate once per job, store the result, and reuse it. The user can regenerate on demand.

Out of scope for F3: practice answers with feedback, mock interviews, timers, speech input. Those would be a later phase.

## 2. What exists today

- **Placeholder page:** `page_interview_prep` in `src/ui/workspace_pages.py` (line 87) shows only a "coming soon" message. It is in the sidebar as "Interview Preparation".
- **Job data:** each completed analysis is stored in `analysis_runs` with its parsed JD, match result, match report and, since F2b, a skill breakdown. Analyses are per account (owner_id), so account isolation is already enforced by the run.
- **AI client:** `src/utils/llm_client.py` has `MockLLMClient` (no network) and `OpenAIClient`, both with `generate_text(prompt) -> str`. The app uses the mock in demo mode.
- **Prompts:** `src/prompts/` holds one text file per AI task, for example `cover_letter_prompt.txt`. F3 needs a new file there.
- **Unused table:** `jobs` exists in the schema with 0 rows. F3 will not use it (see decision D3).

## 3. Proposed design

### 3.1 Flow

1. The user opens Interview Preparation and picks a completed analysis (same selector pattern as F2b).
2. If a cached preparation exists for that analysis and prompt version, show it. No AI call is made.
3. If not, show a **Generate** button. Generating builds the input, makes at most one model call, validates the output, stores it, and shows it.
4. **Regenerate** creates a new stored item. The old item is kept and the newest is shown by default.

### 3.2 Input built from the analysis (deterministic)

- Required and preferred requirement sentences from the parsed JD, capped to a fixed length (scope plan, section 6.3, rule 4).
- The F2b breakdown: matched, partial and missing skills, with their evidence. This tells the model where the user is strong and where to prepare.
- The profile fields the answers may use: experience and project descriptions, and listed skills. Contact details are not sent.
- The page shows exactly which sections were sent, so the user can see what the output is based on.

### 3.3 Output

A fixed JSON shape, validated before it is stored:

```json
{
  "questions": [
    {
      "type": "technical | behavioural",
      "question": "string",
      "why_asked": "string, citing a JD sentence",
      "answer_outline": ["string", "string"],
      "profile_evidence": "string or null"
    }
  ]
}
```

Rules:
- Between 5 and 12 questions. Outside that range, or any invalid JSON, the result is rejected and nothing is stored.
- `profile_evidence` must quote a profile entry that the input contained. If the model cannot point to one, it is `null` and the UI says "no profile evidence; prepare a real example".
- The page labels all output as a draft.

### 3.4 Storage

New table `interview_prep` (schema 5, additive):

| Column | Type | Notes |
|---|---|---|
| id | integer PK | |
| owner_id | FK users | Owner filter on every read |
| analysis_run_id | FK analysis_runs | The job. Reference, not a copy |
| prompt_version | text | e.g. `f3-v1` |
| prompt_hash | text | Hash of the rendered prompt input |
| model | text | `mock` or the model name |
| content_json | text | Validated output |
| created_at | text | |

Unique on (owner_id, analysis_run_id, prompt_hash). A regeneration with the same input gives the same hash and is refused as a duplicate; a regeneration after a prompt version change is a new row.

## 4. Decisions I need from you

**D1. Trigger.** Recommended: explicit **Generate** button, never automatic. This keeps AI cost under the user's control (scope plan, section 6.3).

**D2. Live model or mock by default.** Recommended: mock by default, as in the current demo mode. The mock returns fixed, obviously-placeholder questions so the page can be tested without cost. Live generation is used only when demo mode is off. I will not run any live call during development or testing without your explicit approval.

**D3. Job reference.** Recommended: key the preparation by `analysis_run_id`, because each analysis is already a job for one owner. The unused `jobs` table is left alone. If you want a shared job record across analyses of the same posting, that is a separate change.

**D4. Prompt limits.** Recommended: cap the requirements section at about 3,000 characters and the profile text at about 4,000 characters, and show the sizes on the page. The exact numbers can change; they are config values, not hard-coded.

**D5. Schema 5 on the real database.** F3 adds one table, so the real `data/jobmate.db` will move from schema 4 to 5 on first use. It needs the same approval and scratch-copy rehearsal as schema 4. Confirm whether you want the opt-in migration guard first.

## 5. Cost and safety controls

- At most one model call per (analysis run, prompt version). Cached results are shown with no call.
- Tests use `MockLLMClient` and a call counter. A test asserts zero calls on the second view and exactly one on the first Generate.
- Live tests stay behind `JOBMATE_LIVE_TESTS=1` and need your approval before any run.
- A failed or invalid model response stores nothing and shows the error text (capped and with paths removed, as in F1).
- The prompt contains no contact details, API keys or file paths.

## 6. Acceptance criteria

1. Opening a job's preparation with no stored item makes no model call until Generate is pressed (call-count test).
2. Generate with the mock stores exactly one row; a second view makes zero calls and shows the same row.
3. Regenerate adds a row and keeps the old one.
4. Invalid output (bad JSON, fewer than 5 or more than 12 questions) stores nothing and shows a clear message.
5. Another account cannot see or generate preparation for an analysis it does not own (two-account test, as in F1).
6. The page lists the JD and profile sections used.
7. Schema 5 migration adds the table only: existing row counts and `applications` rows are identical on a scratch copy.
8. Full offline test suite passes; browser check on a scratch copy, with the real database hash unchanged.

## 7. Testing plan

- **Unit:** input builder (caps, no contact fields), output validator (valid, too few, too many, bad JSON, missing evidence), prompt hash stability.
- **Database:** schema 5 on a fresh file and on a scratch copy of schema 4; owner filters; unique constraint.
- **Workflow with mock:** call counter; one call per prompt version; cache hit path.
- **UI (AppTest):** empty state, generated state, regenerate, another account's analysis not listed.
- **Browser (scratch copy):** two accounts plus an empty one, as in the F2b check.

## 8. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Model output is generic or inaccurate | Medium | Medium | Quote JD sentences and profile evidence; label as draft; allow regeneration |
| Unexpected cost | Medium | Medium | Mock default; one call per prompt version; call counter in tests |
| Profile content sent to a third party | Medium | High | Send only the listed sections; show them to the user; no contact details |
| Schema 5 damages existing data | Low | High | Additive only; backup before upgrade; scratch rehearsal |
| Prompt change silently reuses old output | Low | Medium | `prompt_version` and `prompt_hash` in the unique key |

## 9. Estimated size

- New: `src/tools/interview_prep_input.py`, `src/tools/interview_prep_validator.py`, `src/services/interview_prep.py`, `src/ui/interview_prep_view.py`, `src/prompts/interview_prep_prompt.txt`, and tests.
- Changed: `src/db/models.py`, `src/db/database.py` (schema 5), `src/db/repositories.py`, `src/ui/workspace_pages.py` (replace the placeholder).

## 10. What I need from you

1. Approve or change D1 to D5. Defaults are recommended in section 4.
2. Confirm that F3 starts after this proposal is approved. No code is written before then.
