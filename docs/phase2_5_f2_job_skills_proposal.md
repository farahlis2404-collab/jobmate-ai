# Phase 2.5 F2 — Per-job skills analysis: implementation proposal

Status: **proposal only. Nothing implemented, no migration, no commit.** Waiting for your review and explicit approval.

Written for: you (the project owner) to decide scope before any code is written.

## 1. The mismatch to resolve first

Two different things are called "F2":

| | What is already built (commit `7ea653a`) | What this proposal covers |
|---|---|---|
| Question answered | Which skills block my applications, across all my jobs? | For one selected job, which of my skills match, partly match, or are missing? |
| Unit of analysis | Account (all completed analyses) | One job |
| Output | Aggregate table: skill, jobs blocked, which jobs | Three lists per job, each item with evidence |
| Partial matches | Not applicable | Yes, defined deterministically (section 4) |
| Evidence | Job titles only | JD sentence and profile location for each item |

The scope document (`docs/phase2_5_scope_proposal.md`, F2 section) describes the aggregate version. Your request describes the per-job version. **Recommendation: keep the built aggregate page as-is and treat this per-job analysis as F2b**, a second section on the same page, so no shipped work is removed. If you'd rather replace the aggregate page, say so and I'll note the change.

## 2. What the code does today (facts)

- `src/agents/profile_matcher.py` `rule_based_match` produces binary lists: `matched_required_skills`, `missing_required_skills`, and the preferred equivalents. Matching uses `expand_term` (synonyms) and `text_matches_profile` (substring against the flattened profile terms).
- `flatten_profile_skills` reads the profile's skill list. Project and experience text is only used by `find_relevant_projects`, not for skill matching.
- "Partial" exists only in the LLM path (`llm_partial_matches`, `combine_results`). It is not deterministic and needs a paid call, so it cannot serve as the default.
- Each completed analysis stores `parsed_jd_json` and `match_result_json` in `analysis_runs` (F1). It does **not** store the profile content used, so a later re-check against a changed profile would differ from the analysis-time result.

## 3. Proposed design (deterministic first)

**Classification per JD skill** (each JD required or preferred skill is classed once):

- **Matched**: the skill, or a synonym from `expand_term`, is in the profile's listed skills.
- **Partial**: not in the listed skills, but the skill (or a synonym) appears in the profile's free text: project descriptions, experience bullets, or summary.
- **Missing**: neither.

**Evidence** for each item:
- JD: the sentence in the job description that contains the skill (first occurrence, capped at 200 characters).
- Profile: for matched, the skill entry; for partial, the project or experience title plus the matched words.

**Where the result lives** (two options, decision D2):
- **A (recommended):** store `skill_breakdown_json` on `analysis_runs`, computed at analysis time. This needs an additive migration (schema 4, `ADD COLUMN`, nullable), with the same verified backup and scratch rehearsal as F1. Old runs show "not analysed with this version" instead of a result.
- **B:** compute on demand from the stored JD and the current profile. No migration, but results can drift when the profile changes.

**Selecting a job:** a dropdown of the account's completed analyses (job title plus date). Only the signed-in account's runs are listed.

**AI calls:** none. The LLM matcher path is untouched.

## 4. Decisions for you

| ID | Question | My recommendation |
|---|---|---|
| D1 | Keep the built aggregate page and add per-job as F2b, or replace it? | Keep and add |
| D2 | Store the breakdown at analysis time (migration to schema 4), or compute on demand? | Store (A) |
| D3 | Is partial = "appears in project or experience text, not in the skills list" acceptable? | Yes |
| D4 | Should partial matching also count synonyms found in free text? | Yes, using the same synonym list |
| D5 | Where does the job selector live: the Skills Gap page or the History tab? | Skills Gap page |

## 5. Risks

- **False positives from substring matching.** For example "SQL" inside "NoSQL", or "R" in any word. Mitigation: word-boundary matching and a test for each known pair.
- **Synonym list coverage.** Skills the list doesn't know will be reported as missing. Mitigation: report the count of JD skills with no synonym entry so the gap is visible.
- **Migration risk (only if D2 = A).** Same controls as F1: backup, row-count check, rehearsal on a copy, real migration only after your approval.

## 6. Account isolation

- Every read goes through `owner_id`. The job selector lists only the signed-in account's runs.
- Test: account B cannot open account A's run by id (the lookup returns nothing, not an error that reveals it exists).

## 7. Acceptance criteria (measurable)

1. **Golden test:** on `data/sample_jd.txt` and `data/candidate_profile.example.json`, the classification produces exactly the expected matched, partial and missing sets. The expected sets are written into the test and reviewed by you before implementation.
2. **Coverage:** every JD required and preferred skill appears in exactly one of matched, partial or missing (no skill dropped, none in two lists). Test over the sample data and at least five more synthetic JDs.
3. **Evidence:** 100% of matched and partial items have a JD sentence. Matched items have a profile skill entry. Partial items have a profile location.
4. **No AI calls:** a call counter on the LLM client is zero for the whole flow (test).
5. **Isolation:** the owner-scoped test in section 6 passes.
6. **Word boundaries:** the pairs "SQL"/"NoSQL" and "R"/"React" are not confused (test).
7. **Existing behaviour unchanged:** the aggregate Skills Gap page and all existing tests still pass.
8. **Migration (only if D2 = A):** schema 4 migration tests pass; a scratch copy of the real database migrates with identical row counts and identical `applications` rows.
9. **Browser check on a scratch copy:** two accounts, each sees only its own runs in the selector and its own breakdown; the page shows the three lists and evidence.
10. **Full offline suite passes.**

## 8. Testing plan

- Red tests first: golden classification, word boundaries, evidence presence, zero-call counter, owner isolation.
- Unit tests for the classifier as a pure function (no database).
- Repository and migration tests if D2 = A.
- View test with AppTest for the selector and the three lists.
- Scratch browser run with two accounts, extending the F1 harness.

## 9. Out of scope

- AI-based partial matching (the LLM path already exists and stays optional).
- Saved jobs without an analysis (no match result to classify).
- Certifications and learning roadmap (listed as later items).
- F3 interview preparation (next milestone after F2 is completed).

## 10. What I need from you

1. Decide D1 to D5 (or accept my recommendations).
2. Approve the golden expected sets once I draft them from the sample data, before any implementation.
3. Approve implementation. If D2 = A, approve the schema 4 migration separately, as before.

No code, migration, commit or push has been done for this proposal.
