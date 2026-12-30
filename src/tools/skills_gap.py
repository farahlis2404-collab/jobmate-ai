"""Skills gap across an account's completed analyses: which missing skills come up most often, and for which jobs.

Deterministic: reads stored match results only. No AI call. A job counts once, however many times it was analysed.
"""

import json

from src.services.analysis_history import runs_for

RUNS_SCAN_LIMIT = 1000
REQUIRED = "required"
PREFERRED = "preferred"
GAP_FIELDS = ((REQUIRED, "missing_required_skills"), (PREFERRED, "missing_preferred_skills"))
UNSPECIFIED = "not specified"


def _skill_key(skill: str) -> str:
    return " ".join(skill.split()).casefold()


def _job_title(parsed: dict) -> str:
    return f"{parsed.get('company') or UNSPECIFIED} - {parsed.get('role') or UNSPECIFIED}"


def skills_gap(runs: list[dict]) -> list[dict]:
    """One row per (missing skill, kind): how many jobs it blocks and which ones.

    runs: records with parsed_jd_json and match_result_json. Most frequent first, then by name.
    """
    entries: dict[tuple[str, str], dict] = {}
    for run in runs:
        parsed = json.loads(run["parsed_jd_json"])
        result = json.loads(run["match_result_json"])
        title = _job_title(parsed)
        for kind, field in GAP_FIELDS:
            for skill in result.get(field) or []:
                key = (kind, _skill_key(skill))
                if not key[1]:
                    continue
                entry = entries.setdefault(key, {"skill": " ".join(skill.split()), "titles": {}})
                entry["titles"][title] = None
    rows = [
        {"skill": entry["skill"], "kind": kind, "jobs": len(entry["titles"]),
         "job_titles": list(entry["titles"])}
        for (kind, _key), entry in entries.items()
    ]
    return sorted(rows, key=lambda row: (-row["jobs"], row["skill"].casefold(), row["kind"]))


def skills_for_owner(owner_email: str, database_url: str | None = None) -> list[dict]:
    """The skills gap for one account, from its completed analyses only."""
    runs = runs_for(owner_email, limit=RUNS_SCAN_LIMIT, database_url=database_url)
    return skills_gap([run for run in runs if run["status"] == "completed"])
