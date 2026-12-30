from src.ui.match_table import ranked_matches

APPS = [
    {"company": "A", "role": "Intern", "status": "applied", "match_score": 0.45, "created_at": "2026-12-20 10:00:00"},
    {"company": "B", "role": "Data Analyst", "status": "interviewing", "match_score": 0.93, "created_at": "2026-12-22 09:00:00"},
    {"company": "C", "role": "Accounts", "status": "withdrawn", "match_score": 0.22, "created_at": "2026-12-23 08:00:00"},
    {"company": "", "role": "", "status": "", "match_score": None, "created_at": ""},
]


def test_keeps_only_matches_at_or_above_threshold_best_first():
    rows = ranked_matches(APPS, min_percent=40)

    assert [row["Company"] for row in rows] == ["B", "A"]
    assert [row["Match"] for row in rows] == [93, 45]


def test_zero_threshold_keeps_every_record_and_fills_missing_fields():
    rows = ranked_matches(APPS, min_percent=0)

    assert len(rows) == 4
    assert rows[-1]["Company"] == "not specified"
    assert rows[-1]["Match"] == 0


def test_saved_on_shows_only_the_date_part():
    rows = ranked_matches(APPS, min_percent=90)

    assert rows[0]["Saved on"] == "2026-12-22"


def test_input_records_are_not_mutated():
    before = [dict(app) for app in APPS]

    ranked_matches(APPS, min_percent=0)

    assert APPS == before
