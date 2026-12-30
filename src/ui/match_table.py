"""Rank saved Job Finder analyses by match score, for the Past applications page."""

from src.ui.dashboard_view import NOT_SPECIFIED

PERCENT_SCALE = 100


def ranked_matches(applications: list[dict], min_percent: int) -> list[dict]:
    """Applications at or above min_percent, best match first. Returns new dicts."""
    rows = []
    for app in applications:
        percent = round(float(app.get("match_score") or 0.0) * PERCENT_SCALE)
        if percent < min_percent:
            continue
        rows.append({
            "Match": percent,
            "Company": app.get("company") or NOT_SPECIFIED,
            "Role": app.get("role") or NOT_SPECIFIED,
            "Status": app.get("status") or NOT_SPECIFIED,
            "Saved on": (app.get("created_at") or NOT_SPECIFIED)[:10],
        })
    return sorted(rows, key=lambda row: row["Match"], reverse=True)
