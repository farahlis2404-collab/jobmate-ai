from src.tools.overview_stats import profile_completeness, summary_stats, welcome_name

FULL_PROFILE = {
    "contact": {"name": "Farah Example", "email": "f@example.com", "phone": "+60123456789"},
    "education": [{"school": "UTeM", "degree": "BIT"}],
    "skills": {"programming": ["Python"]},
    "projects": [{"name": "Dashboard"}],
}


def test_summary_stats_counts_statuses_and_averages_scores():
    apps = [
        {"status": "interviewing", "match_score": 0.8},
        {"status": "interested", "match_score": 0.4},
        {"status": "applied", "match_score": 0.6},
    ]

    assert summary_stats(apps) == {"total": 3, "interviews": 1, "average_match": 60}


def test_summary_stats_average_is_none_without_scores():
    assert summary_stats([{"status": "applied"}])["average_match"] is None
    assert summary_stats([])["total"] == 0


def test_profile_completeness_is_zero_for_missing_profile():
    assert profile_completeness(None) == 0
    assert profile_completeness({}) == 0


def test_profile_completeness_counts_filled_sections():
    assert profile_completeness(FULL_PROFILE) == 100
    partial = {"contact": {"name": "Farah"}, "projects": [{"name": "X"}]}
    assert profile_completeness(partial) == 33


def test_welcome_name_prefers_contact_first_name_then_email_prefix():
    assert welcome_name({"contact": {"name": "Farah Example"}}, "f@example.com") == "Farah"
    assert welcome_name({}, "farah@example.com") == "farah"
    assert welcome_name(None, "") == "there"
