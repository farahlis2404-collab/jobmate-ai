import json

import pytest

from src.tools.application_tracker import ApplicationTracker

RECORD = {
    "id": "acme-data-intern-1234",
    "company": "Acme",
    "role": "Data Intern",
    "status": "applied",
    "match_score": 0.6,
    "match_report_path": "outputs/none.md",
    "notes": [],
    "created_at": "2026-12-20 10:00:00",
    "updated_at": "2026-12-20 10:00:00",
}


@pytest.fixture
def tracker_file(tmp_path):
    path = tmp_path / "applications.json"
    path.write_text(json.dumps([RECORD]), encoding="utf-8")
    return str(path)


def test_update_details_changes_company_role_and_notes(tracker_file):
    ApplicationTracker(tracker_file).update_details(
        RECORD["id"], company="Acme Labs", role="ML Intern", notes=["Ask about the RAG project"]
    )

    saved = json.loads(open(tracker_file, encoding="utf-8").read())[0]

    assert saved["company"] == "Acme Labs"
    assert saved["role"] == "ML Intern"
    assert saved["notes"] == ["Ask about the RAG project"]
    assert saved["status"] == "applied"


def test_update_details_refreshes_updated_at_and_keeps_created_at(tracker_file):
    ApplicationTracker(tracker_file).update_details(RECORD["id"], notes=["follow up"])

    saved = json.loads(open(tracker_file, encoding="utf-8").read())[0]

    assert saved["created_at"] == RECORD["created_at"]
    assert saved["updated_at"] != RECORD["updated_at"]


def test_update_details_rejects_fields_that_are_not_editable(tracker_file):
    with pytest.raises(ValueError, match="match_score"):
        ApplicationTracker(tracker_file).update_details(RECORD["id"], match_score=1.0)


def test_update_details_reports_unknown_application(tracker_file):
    with pytest.raises(ValueError, match="not found"):
        ApplicationTracker(tracker_file).update_details("missing-id", company="X")


def test_notes_text_joins_list_notes_one_per_line():
    from src.ui.application_tracker_view import _notes_text

    assert _notes_text({"notes": ["first", "second"]}) == "first\nsecond"


def test_notes_text_accepts_plain_string_and_missing_notes():
    from src.ui.application_tracker_view import _notes_text

    assert _notes_text({"notes": "plain text"}) == "plain text"
    assert _notes_text({}) == ""


def test_match_report_bytes_is_none_when_report_is_missing(tmp_path):
    from src.ui.application_tracker_view import _match_report_bytes

    assert _match_report_bytes({"match_report_path": str(tmp_path / "missing.md")}) is None
    assert _match_report_bytes({}) is None


def test_match_report_bytes_reads_saved_report(tmp_path):
    from src.ui.application_tracker_view import _match_report_bytes

    report = tmp_path / "match_report.md"
    report.write_bytes(b"# Report")

    assert _match_report_bytes({"match_report_path": str(report)}) == b"# Report"
