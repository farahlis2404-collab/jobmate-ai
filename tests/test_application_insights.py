from datetime import datetime

from src.tools.application_insights import gaps_from_report, recurring_gaps, waiting_too_long

REPORT_TEMPLATE = """# Job Matching Report

## Potential Gaps

{items}

## Matched Required Qualifications

- Python
"""


def _report(*items: str) -> str:
    return REPORT_TEMPLATE.format(items="\n".join(f"- {item}" for item in items))


def test_gaps_strip_the_limited_evidence_prefix_and_skip_placeholders():
    text = _report("Limited direct evidence for: Docker", "Limited direct evidence for: Kubernetes")

    assert gaps_from_report(text) == ["Docker", "Kubernetes"]


def test_placeholder_gaps_are_ignored():
    text = "## Potential Gaps\n\nListing top 0 gaps.\n- Not specified\n"

    assert gaps_from_report(text) == []


def test_recurring_gaps_count_each_gap_once_per_report():
    reports = [
        _report("Limited direct evidence for: Docker", "Limited direct evidence for: Docker"),
        _report("Limited direct evidence for: Docker", "Limited direct evidence for: AWS"),
        _report("Limited direct evidence for: AWS"),
    ]

    assert recurring_gaps(reports, top=2) == [("Docker", 2), ("AWS", 2)]


def test_waiting_too_long_returns_only_old_applied_records_oldest_first():
    today = datetime(2026, 12, 28, 12, 0)
    apps = [
        {"company": "New", "status": "applied", "created_at": "2026-12-26 09:00:00"},
        {"company": "Old", "status": "applied", "created_at": "2026-12-10 09:00:00"},
        {"company": "Older", "status": "applied", "created_at": "2026-12-01 09:00:00"},
        {"company": "Interviewing", "status": "interviewing", "created_at": "2026-12-01 09:00:00"},
    ]

    result = waiting_too_long(apps, today, days=7)

    assert [app["company"] for app in result] == ["Older", "Old"]
