from src.tools.job_search_links import build_job_search_links


def test_builds_linkedin_and_jobstreet_links_for_role():
    links = dict(build_job_search_links("AI Engineer Intern"))

    assert links["Search LinkedIn"] == (
        "https://www.linkedin.com/jobs/search/?keywords=AI+Engineer+Intern&location=Malaysia"
    )
    assert links["Search JobStreet"] == "https://my.jobstreet.com/ai-engineer-intern-jobs"


def test_role_with_symbols_is_slugged_cleanly():
    links = dict(build_job_search_links("  Data Analyst (Intern) / BI  "))

    assert links["Search JobStreet"] == "https://my.jobstreet.com/data-analyst-intern-bi-jobs"


def test_unknown_role_returns_no_links():
    assert build_job_search_links("not specified") == []
    assert build_job_search_links("   ") == []
