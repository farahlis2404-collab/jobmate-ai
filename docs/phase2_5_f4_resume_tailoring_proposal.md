# F4: Resume tailoring suggestions per application (proposal)

Status: **draft for your review. Nothing implemented, no migration, no commit, no AI call.**

Source: [phase2_5_scope_proposal.md](phase2_5_scope_proposal.md) section 5, F4. This turns the plan into a buildable design and lists the decisions I need from you.

## 1. Goal

For one tracked application, show where the job's skills appear in the user's profile and what they could change. Suggestions come from stored analysis data and are rule-based. An optional AI rewrite of one bullet is available only on request, and only in the future (see decision D3).

Out of scope for F4: rewriting the whole resume, changing the stored profile automatically, and any claim the profile does not already support.

## 2. What exists today

- **Stored analyses:** each run is in `analysis_runs` with its parsed JD, match result, and (since F2b) a skill breakdown: matched, partial and missing skills, each with JD and profile evidence. A run links to its tracked application through `application_id` when it has one.
- **Existing bullets generator:** `generate_resume_bullets` in `src/agents/material_generator.py` (line 133). It needs an LLM client and returns text. It is not used by the tracker view today.
- **Tracker view:** `src/ui/application_tracker_view.py` lists applications and their details. F4 adds a section there.
- **Rule matcher:** `missing_required_skills` in `match_result_json` comes from the rule-based matcher. That matcher uses broad substring matching, so F4 will use the F2b breakdown as its source, which is the same source the Skills Gap pages use.

## 3. Proposed design

### 3.1 Flow

1. On an application's detail area, the user opens **Resume suggestions**.
2. The page reads the latest completed analysis linked to that application. If there is none, it says so and does nothing else.
3. The page shows, for each skill in the breakdown that is not matched:
   - **Partial** (described in a project or experience, not listed): suggest listing the skill in the skills section and naming it in that entry's bullet. Show the existing profile line it came from.
   - **Missing** (no evidence): do not suggest adding it. Show the sentence from the job post and say: add this only if it is true, and prepare a real example.
4. Matched skills are shown as already covered, with the profile line they come from.

### 3.2 Deterministic first

Every suggestion is produced by rules from stored data. No model call is made in F4's core. The optional AI rewrite is not part of this proposal's build (decision D3).

### 3.3 Storage

No new table. F4 reads `analysis_runs` and the profile. If the user accepts a suggestion, it is not saved; the page is a checklist for the user to act on in their own profile. This keeps the profile as the single source of truth and avoids a second copy of the data.

## 4. Decisions I need from you

**D1. Suggestions are a checklist, not auto-edits.** Recommended: yes. The user makes the edits in their profile. F4 never changes the profile.

**D2. Which analysis to use.** Recommended: the latest completed analysis linked to the application. If it has no breakdown (ran before F2b), show "not available" and do not recalculate.

**D3. AI bullet rewrite.** Recommended: leave it out of F4. The plan lists it as optional. If you want it, it would be a separate approved step with the same call-count and opt-in rules as F3, and it would need its own proposal.

**D4. Scope of "partial".** Recommended: a partial skill counts only when the profile describes it in a project or experience description (the F2b rule). Skills mentioned only in the profile's listed skills are already matched and are not repeated.

**D5. Where it appears.** Recommended: on the application detail area in the tracker view, not a new page. The Skills Gap page already covers the cross-job view.

## 5. Acceptance criteria

1. Every missing required skill for an application has at least one suggestion or a gap note, and no suggestion invents experience the profile does not contain (tested on sample data, as in the scope plan).
2. A partial skill's suggestion quotes the profile line it came from, and that line is in the stored profile at the time of the analysis (checked against the sample profile).
3. Missing skills never get an "add this" suggestion without the "only if true" condition.
4. An application with no linked analysis shows the empty message and no suggestions.
5. Another account cannot see suggestions for an application it does not own (two-account test).
6. No model call is made (call-count test with a counting client that is never invoked).
7. No schema change; the existing schema test still passes at version 5.

## 6. Testing plan

- **Unit:** suggestion rules on fixed breakdowns (matched, partial, missing); the "only if true" wording for every missing item; empty breakdown.
- **Service:** latest-analysis selection for an application; owner filter; application with no run.
- **UI (AppTest):** the section renders for an application with a run, the empty state renders without one, and no selectbox or button makes a model call.
- **Browser (scratch copy):** two accounts, each with a tracked application and a run, plus an empty account; check that each sees only its own suggestions.

## 7. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| User adds a skill they do not have | Medium | High | "Only if true" wording on every missing item; no suggestion to add a missing skill as a claim |
| Partial rule misses real experience | Medium | Low | Uses the same rule as F2b, which is explicit and tested; the user sees the source line |
| Suggestions go stale after the profile changes | Medium | Medium | Show the analysis date and the profile version used if stored; note that suggestions reflect the analysis |
| Rule matcher and breakdown disagree | Low | Low | F4 uses the breakdown only and says so on the page |

## 8. Estimated size

- New: `src/tools/resume_tailoring.py` (pure rules), `src/services/resume_tailoring.py` (latest-analysis lookup with owner filter), a section in `src/ui/application_tracker_view.py`, and tests.
- Changed: the tracker view only. No model, schema or migration changes.

## 9. What I need from you

1. Approve or change D1 to D5. Defaults are recommended in section 4.
2. Confirm that F4 is built after this proposal is approved, and that the AI bullet rewrite (D3) stays out of F4.
