from src.tools.activity_feed import activity_rows


def test_activity_rows_keep_the_order_given_and_label_each_event():
    events = [
        {"company": "Acme", "role": "Analyst", "event_type": "status_changed",
         "detail": "applied -> interviewing", "created_at": "2026-12-20 09:30:00"},
        {"company": "Acme", "role": "Analyst", "event_type": "created",
         "detail": "Acme - Analyst", "created_at": "2026-12-01 10:00:00"},
    ]

    rows = activity_rows(events)

    assert [row["Event"] for row in rows] == ["Status changed", "Application created"]
    assert rows[0] == {
        "When": "2026-12-20 09:30",
        "Company": "Acme",
        "Role": "Analyst",
        "Event": "Status changed",
        "Detail": "applied -> interviewing",
    }


def test_activity_rows_fill_missing_fields_and_keep_unknown_event_types():
    rows = activity_rows([{"event_type": "custom"}])

    assert rows == [{"When": "", "Company": "not specified", "Role": "not specified",
                     "Event": "custom", "Detail": ""}]


def test_activity_rows_is_empty_for_no_events():
    assert activity_rows([]) == []
