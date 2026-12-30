import pytest
from sqlalchemy.exc import IntegrityError

from src.db.database import session_scope
from src.db.models import Job
from src.db.repositories import JobRepository, UserRepository, job_key
from src.services.user_library import (
    PossibleDuplicateError,
    list_saved_jobs,
    remove_saved_job,
    save_job,
)

ALICE = "alice-saved@example.com"
BOB = "bob-saved@example.com"
URL_ONE = "https://jobs.example/1"


def test_saving_a_job_puts_it_in_the_saved_list():
    save_job(ALICE, "Acme", "Data Analyst", source_url=URL_ONE, jd_text="Requirements")

    saved = list_saved_jobs(ALICE)

    assert [(job["company"], job["role"], job["source_url"], job["jd_text"]) for job in saved] == [
        ("Acme", "Data Analyst", URL_ONE, "Requirements"),
    ]
    assert saved[0]["saved_at"]


def test_saving_the_same_link_again_returns_the_same_job_and_does_not_duplicate_it():
    first = save_job(ALICE, "Acme", "Data Analyst", source_url=URL_ONE)
    second = save_job(ALICE, "Acme", "Data Analyst", source_url=URL_ONE)

    assert first == second
    assert len(list_saved_jobs(ALICE)) == 1


def test_same_link_is_a_definite_duplicate_after_normalising():
    save_job(ALICE, "Acme", "Data Analyst", source_url="https://jobs.example/1/?utm_source=mail#top")
    again = save_job(ALICE, "Acme", "Senior Data Analyst", source_url="HTTPS://JOBS.EXAMPLE/1")

    assert len(list_saved_jobs(ALICE)) == 1
    assert again == list_saved_jobs(ALICE)[0]["id"]


def test_different_links_are_different_postings_even_for_the_same_role():
    save_job(ALICE, "Acme", "Data Analyst", source_url="https://jobs.example/1")
    save_job(ALICE, "Acme", "Data Analyst", source_url="https://jobs.example/2")

    assert len(list_saved_jobs(ALICE)) == 2


def test_without_a_link_the_same_company_and_role_is_only_a_possible_duplicate():
    existing = save_job(ALICE, "Acme", "Data Analyst")

    with pytest.raises(PossibleDuplicateError) as raised:
        save_job(ALICE, "  ACME ", "data   analyst")

    assert [match["id"] for match in raised.value.matches] == [existing]
    assert len(list_saved_jobs(ALICE)) == 1


def test_the_user_can_confirm_that_a_possible_duplicate_is_a_different_job():
    first = save_job(ALICE, "Acme", "Data Analyst")
    second = save_job(ALICE, "Acme", "Data Analyst", confirm_different=True)

    assert first != second
    assert len(list_saved_jobs(ALICE)) == 2


def test_a_different_role_at_the_same_company_is_not_a_duplicate():
    save_job(ALICE, "Acme", "Data Analyst")

    save_job(ALICE, "Acme", "Backend Engineer")

    assert len(list_saved_jobs(ALICE)) == 2


def test_a_possible_duplicate_only_looks_at_this_accounts_saved_jobs():
    save_job(BOB, "Shared Co", "Analyst")

    save_job(ALICE, "Shared Co", "Analyst")

    assert [job["company"] for job in list_saved_jobs(ALICE)] == ["Shared Co"]


def test_a_job_needs_a_company_and_a_role():
    with pytest.raises(ValueError, match="needs a company and a role"):
        save_job(ALICE, "  ", "Analyst")
    with pytest.raises(ValueError):
        save_job(ALICE, "Acme", "")
    assert list_saved_jobs(ALICE) == []


def test_saved_list_is_most_recent_first():
    save_job(ALICE, "First Co", "Analyst", source_url="https://jobs.example/a")
    save_job(ALICE, "Second Co", "Analyst", source_url="https://jobs.example/b")

    assert [job["company"] for job in list_saved_jobs(ALICE)] == ["Second Co", "First Co"]


def test_removing_a_saved_job_unsaves_it_once():
    job_id = save_job(ALICE, "Acme", "Analyst", source_url=URL_ONE)

    assert remove_saved_job(ALICE, job_id) is True
    assert list_saved_jobs(ALICE) == []
    assert remove_saved_job(ALICE, job_id) is False


def test_removing_keeps_the_posting_so_saving_the_same_link_again_reuses_it():
    job_id = save_job(ALICE, "Acme", "Analyst", source_url=URL_ONE)
    remove_saved_job(ALICE, job_id)

    assert save_job(ALICE, "Acme", "Analyst", source_url=URL_ONE) == job_id


def test_one_account_cannot_remove_another_accounts_saved_job():
    job_id = save_job(BOB, "BobCo", "Analyst", source_url=URL_ONE)

    assert remove_saved_job(ALICE, job_id) is False
    assert [job["company"] for job in list_saved_jobs(BOB)] == ["BobCo"]


def test_the_same_link_saved_by_two_accounts_is_kept_separately():
    alice_id = save_job(ALICE, "Shared Co", "Analyst", source_url=URL_ONE)
    bob_id = save_job(BOB, "Shared Co", "Analyst", source_url=URL_ONE)

    assert alice_id != bob_id
    remove_saved_job(ALICE, alice_id)
    assert list_saved_jobs(ALICE) == []
    assert [job["id"] for job in list_saved_jobs(BOB)] == [bob_id]


def test_database_refuses_a_second_row_for_the_same_link():
    save_job(ALICE, "Acme", "Analyst", source_url=URL_ONE)
    with pytest.raises(IntegrityError):
        with session_scope() as session:
            owner_id = session.query(Job).first().owner_id
            session.add(Job(owner_id=owner_id, job_key=job_key(URL_ONE),
                            company="Acme", role="Analyst", created_at="2026-12-01 10:00:00"))
            session.flush()


def test_job_key_is_the_same_for_equivalent_links():
    assert job_key("https://x/1") == job_key("HTTPS://X/1/?utm_campaign=a")
    assert job_key("https://x/1") != job_key("https://x/2")


def test_job_key_is_unique_for_postings_without_a_link():
    assert job_key(None) != job_key(None)


def test_find_or_create_fills_in_a_missing_description_on_reuse():
    with session_scope() as session:
        owner = UserRepository(session).ensure(ALICE)
        first = JobRepository(session).find_or_create(owner.id, "Acme", "Analyst", source_url=URL_ONE)
        second = JobRepository(session).find_or_create(owner.id, "Acme", "Analyst", source_url=URL_ONE,
                                                       jd_text="Now with text")
        assert first == second
        assert session.get(Job, first).jd_text == "Now with text"
