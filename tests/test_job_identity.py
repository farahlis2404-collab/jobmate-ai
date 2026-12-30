from src.tools.job_identity import normalise_url, same_company_and_role


def test_links_that_differ_only_in_case_fragment_tracking_or_trailing_slash_are_the_same():
    base = normalise_url("https://jobs.example/posts/42")

    assert normalise_url("HTTPS://Jobs.Example/posts/42/") == base
    assert normalise_url("https://jobs.example/posts/42#apply") == base
    assert normalise_url("https://jobs.example/posts/42?utm_source=x&utm_medium=y") == base


def test_other_query_parameters_still_tell_postings_apart():
    assert normalise_url("https://jobs.example/view?id=1") != normalise_url("https://jobs.example/view?id=2")


def test_blank_or_missing_link_normalises_to_empty():
    assert normalise_url(None) == ""
    assert normalise_url("   ") == ""


def test_company_and_role_match_ignores_case_and_extra_spaces():
    assert same_company_and_role(" Acme  Corp ", "Data  Analyst", "acme corp", "DATA ANALYST")
    assert not same_company_and_role("Acme", "Data Analyst", "Acme", "Data Engineer")
