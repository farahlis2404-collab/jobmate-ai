# F2b: expected per-job skills classification (sample job and example profile)

Status: **draft for your review. Nothing implemented, no migration, no commit.**

Written for: you, to confirm the expected behaviour before any F2b code is written.

Inputs (both read from the repository, nothing else used):
- Job: `data/sample_jd.txt` (title "AI Project Intern", company "ExampleTech").
- Profile: `data/candidate_profile.example.json` (demo candidate).

## 0. How the rules apply (your decisions D1–D5)

- **D3 matched:** the vocabulary skill (or an explicitly listed alias) appears in the profile's listed skills (`skills.*` lists).
- **D3 partial:** not in the listed skills, but an explicitly listed alias appears in a project or experience **description** (`projects[].description`). Project `keywords` do not count.
- **D3 missing:** no listed skill and no alias in any description.
- **D4 aliases:** only the explicit table in section 2. The matcher's existing broad alias table (`SKILL_ALIASES` in `src/agents/profile_matcher.py`, with entries such as "agent", "workflow", "automation") is **not** reused.
- **Scope:** only requirements under "Required Qualifications" and "Preferred Qualifications" are classified. Responsibilities and the internship details section are not.
- **Matching:** whole-word, case-insensitive. "document ai" does not match "documentation".

## 1. Expected result

In-vocabulary items found in the job's requirements: **13**. Each appears in exactly one category.

### Matched (9)

| Skill | JD requirement (exact text) | Profile evidence (exact text) |
|---|---|---|
| Python | "Experience with Python and machine learning libraries." (Required) | `skills.programming`: "Python" |
| Machine Learning | "Experience with Python and machine learning libraries." (Required) | `skills.machine_learning`: "Machine Learning" |
| Computer Vision | "Familiarity with computer vision, image processing, or deep learning." (Required) | `skills.machine_learning`: "Computer Vision" |
| Image Processing | "Familiarity with computer vision, image processing, or deep learning." (Required) | `skills.machine_learning`: "Image Processing" |
| Deep Learning | "Familiarity with computer vision, image processing, or deep learning." (Required) | `skills.machine_learning`: "Deep Learning" |
| PyTorch | "Experience with PyTorch, OpenCV, or similar tools." (Preferred) | `skills.machine_learning`: "PyTorch" |
| OpenCV | "Experience with PyTorch, OpenCV, or similar tools." (Preferred) | `skills.tools`: "OpenCV" |
| LLM | "Familiarity with LLM-based workflows or AI agents." (Preferred) | `skills.agent_ai`: "LLM Agents" (alias "llm agents" → LLM) |
| AI Agents | "Familiarity with LLM-based workflows or AI agents." (Preferred) | `skills.agent_ai`: "LLM Agents" (alias "llm agents" → AI Agents) |

### Partially matched (1)

| Skill | JD requirement (exact text) | Profile evidence (exact text) |
|---|---|---|
| Data Preprocessing | "Ability to work with unstructured data and design preprocessing pipelines." (Required) | `projects[0].description` (Paper Reproduction): "Reproduced a remaining useful life prediction pipeline and provided a preprocessing workflow for model comparison." Alias "preprocessing" found in the description. |

The phrase "data preprocessing" appears only in the project's **keywords**, so under D3 it does not count as evidence here. If you want keywords to count, this stays partial, but the rule would need changing.

### Missing (3)

| Skill | JD requirement (exact text) | Profile evidence |
|---|---|---|
| OCR | "Experience with OCR, document AI, or multimodal AI systems." (Preferred) | None. "ocr" does not appear anywhere in the profile. |
| Document AI | same sentence (Preferred) | None. "document" does not appear anywhere in the profile. |
| Multimodal AI | same sentence (Preferred) | None. "multimodal" does not appear anywhere in the profile. |

### Unclassified (requirement sentences with no vocabulary term, reported, not dropped)

The code counts whole sentences, not phrases. Actual output on the sample job: **3 unclassified sentences**.

| Sentence | Why unclassified |
|---|---|
| "Currently pursuing or recently completed a degree in Computer Science, Electrical Engineering, Data Science, or a related field." (Required) | Degree requirement, not a skill. The code does not exclude it yet (see decision below). |
| "Strong communication and documentation skills." (Required) | Soft skill, no vocabulary entry. "documentation" is not matched to "Document AI". |
| "Experience building end-to-end prototypes." (Preferred) | No vocabulary entry. |

"unstructured data" is in a requirement sentence that also matches a vocabulary skill, so it is not counted as unclassified.

### Decision needed: the degree line

The code currently reports the degree sentence as unclassified. The original plan excluded it as not a skill. Keep it as unclassified (current behaviour) or exclude it (needs a rule and a test).

### Check

Matched 9 + partial 1 + missing 3 = **13** in-vocabulary items. Every item is in exactly one category.

## 2. Proposed explicit vocabulary (D4)

Only these terms are classified. Each has explicit aliases. Nothing is inferred beyond this list.

| Canonical skill | Explicit aliases (whole word, case-insensitive) |
|---|---|
| Python | python |
| Machine Learning | machine learning |
| Deep Learning | deep learning |
| Computer Vision | computer vision |
| Image Processing | image processing |
| PyTorch | pytorch |
| OpenCV | opencv |
| Data Preprocessing | data preprocessing, preprocessing |
| OCR | ocr |
| Document AI | document ai |
| Multimodal AI | multimodal ai, multimodal |
| LLM | llm, llm agents, large language model |
| AI Agents | ai agents, ai agent, llm agents |

Profile lists that count as "listed skills" are the four `skills.*` lists. Education focus and target roles are not used (see ambiguities).

## 3. Ambiguous cases and how the rules handle them

1. **"machine learning libraries"** → Machine Learning matched on the words "machine learning". Rule: the skill name is enough, and "libraries" is not required.
2. **"LLM-based workflows or AI agents"** → LLM and AI Agents both matched through the listed "LLM Agents". "workflows" is **not** a vocabulary term, so it cannot pull in "Workflow Automation" by itself.
3. **"preprocessing pipelines"** → Data Preprocessing is partial. The evidence is the description word "preprocessing", not the keyword "data preprocessing".
4. **"documentation skills"** → not matched to "Document AI". Whole-word matching and the exact alias "document ai" prevent it.
5. **Degree line** → not a skill, but currently reported as an unclassified sentence (see the decision above).
6. **"Object detection, tracking, or event recognition"** → appears in **Responsibilities**, outside the requirement sections, so it is not classified. Decision needed: should responsibilities count? My recommendation is no, to keep the meaning of "requirement".
7. **Education focus "Computer Vision", "Machine Learning", "Robotics"** → an education field, not a project or experience description, so it does not produce partial evidence. Decision needed: keep excluded (recommended) or count as partial?
8. **"Time-series Prediction" and other listed skills not in the JD** → not reported, because only JD requirements are classified.
9. **Degree line, "Strong communication and documentation skills.", "Experience building end-to-end prototypes."** → no vocabulary term, so reported as unclassified sentences, not silently dropped.

## 4. Schema 4 assessment (D2)

**Change:** one nullable column, `skill_breakdown_json TEXT NULL`, added to `analysis_runs`. Migration step 4 runs `ALTER TABLE analysis_runs ADD COLUMN skill_breakdown_json TEXT`. SQLite adds nullable columns without rewriting rows.

**Existing records:**
- Completed runs created before F2b keep every existing column unchanged. Their new column is NULL.
- The UI shows "Per-job breakdown not available: this analysis ran before F2b." It does **not** recalculate them.
- They are not backfilled. The profile used at analysis time is not stored (only the parsed job and match result are), so a faithful backfill is impossible. A backfill with today's profile would be wrong for old runs and is not recommended.
- Failed runs stay NULL and are unaffected.
- Existing readers (`runs_for`, skills gap, previous-runs list, insights) ignore the new column, so they keep working unchanged. `run_to_record` gains the new key.

**Migration safety (same controls as F1):**
- The existing verified backup runs before any change, with row counts checked.
- The step is additive. No data is rewritten or deleted.
- A chain from schema 2 or 3 to 4 runs in order, as the existing `MIGRATIONS` dictionary does.

**Rollback:** code from before F2b refuses a newer schema (it raises "newer than this code"). So rolling back means restoring the backup taken before the migration, not running old code against the new file. Rollback is therefore a file restore, and nothing written after the migration would be kept. This is the same procedure as F1.

**Real database:** currently schema 3. The migration needs your approval, and I'll rehearse it on a scratch copy first, checking table row counts, `applications` rows identical, and all existing `analysis_runs` columns identical, with the new column NULL.

**Write path:** the breakdown must be computed when the analysis runs, inside `_analyse`, where the profile is loaded. It is then passed into the `analysis_runs` insert. This is a small change to the wrapper, not a new storage path.

## 5. Acceptance criteria (for the golden test)

1. The classification of this sample job and profile produces: matched 9, partial 1, missing 3, unclassified 3 sentences (the code's actual output, checked by tests/test_f2b_classifier.py).
2. Every in-vocabulary item is in exactly one category.
3. Every matched and partial item has the JD sentence and profile location above, character for character.
4. "documentation" does not match "Document AI". "workflows" alone does not match anything.
5. Zero AI or LLM calls during classification.
6. Old runs show the "not available" message, with no recalculation.

## 6. What I need from you

1. Confirm section 1 (or tell me which item you expect differently).
2. Decide the two open questions: responsibilities counted (recommended no), and education focus counted as partial (recommended no).
3. Confirm the vocabulary in section 2 (you can add or remove terms).
4. Approve implementation. Approve the schema 4 migration separately, as before.
