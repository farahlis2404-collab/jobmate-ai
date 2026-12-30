import pandas as pd

from src.ui.dashboard_view import (
    daily_counts,
    donut_chart,
    role_bar_chart,
    status_counts,
    summarise,
    top_roles,
)

APPLICATIONS = [
    {"role": "Data Analyst", "status": "applied", "match_score": 0.5, "created_at": "2026-12-20 09:00:00"},
    {"role": "Data Analyst", "status": "interviewing", "match_score": 0.9, "created_at": "2026-12-20 10:00:00"},
    {"role": "ML Intern", "status": "rejected", "match_score": 0.3, "created_at": "2026-12-22 11:00:00"},
    {"role": "not specified", "status": "withdrawn", "match_score": 0.7, "created_at": "not specified"},
]


def test_summary_counts_and_average_percent():
    stats = summarise(APPLICATIONS)

    assert stats["total"] == 4
    assert stats["average_percent"] == 60  # (0.5 + 0.9 + 0.3 + 0.7) / 4 = 0.6
    assert stats["positive"] == 1
    assert stats["active"] == 2  # rejected and withdrawn are closed


def test_summary_of_empty_list_is_zero():
    stats = summarise([])

    assert stats == {"total": 0, "average_percent": 0, "positive": 0, "active": 0}


def test_status_counts_group_each_status_once():
    df = status_counts(APPLICATIONS).set_index("status")["count"].to_dict()

    assert df == {"applied": 1, "interviewing": 1, "rejected": 1, "withdrawn": 1}


def test_top_roles_skip_unspecified_and_sort_by_count():
    df = top_roles(APPLICATIONS)

    assert list(df["role"]) == ["Data Analyst", "ML Intern"]
    assert list(df["count"]) == [2, 1]


def test_daily_counts_use_the_date_part_and_skip_unknown_dates():
    df = daily_counts(APPLICATIONS)

    assert list(df["date"]) == ["2026-12-20", "2026-12-22"]
    assert list(df["applications"]) == [2, 1]


def test_empty_inputs_give_empty_frames_not_errors():
    assert top_roles([]).empty
    assert daily_counts([]).empty


def test_charts_build_from_the_frames():
    status_df = status_counts(APPLICATIONS)
    roles_df = top_roles(APPLICATIONS)

    assert donut_chart(status_df).to_dict()["mark"]["type"] == "arc"
    assert role_bar_chart(roles_df).to_dict()["mark"]["type"] == "bar"
    assert isinstance(status_df, pd.DataFrame)
