"""Simple insights over saved applications: repeated gaps, and applications waiting for a reply."""

import re
from collections import Counter
from datetime import datetime, timedelta

GAPS_HEADING = "## Potential Gaps"
NOT_LISTED_MARKERS = ("not specified", "listing top 0")
WAITING_STATUS = "applied"
FOLLOW_UP_DAYS = 7
CREATED_AT_FORMAT = "%Y-%m-%d %H:%M:%S"
GAP_PREFIX_PATTERN = re.compile(r"^limited direct evidence for:\s*", re.IGNORECASE)


def gaps_from_report(report_text: str) -> list[str]:
    """Bullet items under the 'Potential Gaps' heading of a match report."""
    if GAPS_HEADING not in report_text:
        return []
    section = report_text.split(GAPS_HEADING, 1)[1]
    section = re.split(r"\n## ", section, maxsplit=1)[0]

    gaps = []
    for line in section.splitlines():
        item = line.strip()
        if not item.startswith("-"):
            continue
        text = GAP_PREFIX_PATTERN.sub("", item.lstrip("-").strip()).strip()
        if text and not any(marker in text.lower() for marker in NOT_LISTED_MARKERS):
            gaps.append(text)
    return gaps


def recurring_gaps(report_texts: list[str], top: int = 5) -> list[tuple[str, int]]:
    """The gaps that appear in the most reports, most frequent first."""
    counts: Counter[str] = Counter()
    for text in report_texts:
        counts.update(set(gaps_from_report(text)))
    return counts.most_common(top)


def waiting_too_long(applications: list[dict], today: datetime, days: int = FOLLOW_UP_DAYS) -> list[dict]:
    """Applications still at 'applied' for more than `days` days. Oldest first."""
    cutoff = today - timedelta(days=days)
    waiting = []
    for app in applications:
        if app.get("status") != WAITING_STATUS:
            continue
        created = app.get("created_at")
        if not created:
            continue
        if datetime.strptime(created, CREATED_AT_FORMAT) <= cutoff:
            waiting.append(app)
    return sorted(waiting, key=lambda app: app["created_at"])
