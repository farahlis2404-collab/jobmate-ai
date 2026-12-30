"""Saved Jobs reads the saved_jobs table and Activity reads application_events. Both are per account."""

from streamlit.testing.v1 import AppTest

from src.db.stores import DbApplicationStore
from src.services.user_library import list_saved_jobs, save_job
from src.tools.application_tracker import ApplicationTracker

OWNER = "saver@example.com"
OTHER = "stranger@example.com"


def _record(app_id, status, company):
    return {
        "id": app_id,
        "company": company,
        "role": "Data Intern",
        "status": status,
        "match_score": 0.66,
        "notes": [],
        "created_at": "2026-12-03 09:00:00",
        "updated_at": "2026-12-04 09:00:00",
    }


def _render(page_name: str, email: str) -> AppTest:
    source = (
        "import streamlit as st\n"
        "import src.ui.workspace_pages as wp\n"
        f"st.session_state['signed_in_email'] = {email!r}\n"
        f"wp.{page_name}()\n"
    )
    app = AppTest.from_string(source, default_timeout=60)
    app.run()
    return app


def _saved_company_names(app: AppTest) -> list[str]:
    return [
        element.value
        for element in app.markdown
        if element.value.startswith("**")
    ]


# ---- Saved Jobs ---------------------------------------------------------------

def test_saved_jobs_page_lists_saved_postings_not_interested_applications():
    save_job(OWNER, "SavedCo", "Data Intern")
    ApplicationTracker(DbApplicationStore(OWNER)).add_application(_record("int-1", "interested", "InterestedOnlyCo"))

    app = _render("page_saved_jobs", OWNER)

    assert not app.exception
    names = _saved_company_names(app)
    assert any("SavedCo" in name for name in names)
    assert not any("InterestedOnlyCo" in name for name in names)


def test_saved_jobs_page_shows_empty_state_when_nothing_is_saved():
    app = _render("page_saved_jobs", OWNER)

    assert not app.exception
    assert any("No saved jobs yet" in info.value for info in app.info)


def test_saved_jobs_form_saves_a_job_and_the_list_updates():
    app = _render("page_saved_jobs", OWNER)

    app.text_input(key="save_job_company").input("FormCo")
    app.text_input(key="save_job_role").input("Analyst")
    app.button(key="save_job_submit").click().run()

    assert not app.exception
    assert [job["company"] for job in list_saved_jobs(OWNER)] == ["FormCo"]
    assert any("Saved Analyst at FormCo" in success.value for success in app.success)


def test_saving_the_same_link_twice_from_the_form_is_a_definite_duplicate():
    save_job(OWNER, "DupCo", "Analyst", source_url="https://jobs.example/1")
    app = _render("page_saved_jobs", OWNER)

    app.text_input(key="save_job_company").input("DupCo")
    app.text_input(key="save_job_role").input("Analyst")
    app.text_input(key="save_job_link").input("https://jobs.example/1")
    app.button(key="save_job_submit").click().run()

    assert len(list_saved_jobs(OWNER)) == 1
    assert any("already in your saved list" in info.value for info in app.info)


def test_form_without_a_link_asks_before_saving_a_possible_duplicate():
    save_job(OWNER, "MaybeCo", "Analyst")
    app = _render("page_saved_jobs", OWNER)

    app.text_input(key="save_job_company").input("MaybeCo")
    app.text_input(key="save_job_role").input("Analyst")
    app.button(key="save_job_submit").click().run()

    assert len(list_saved_jobs(OWNER)) == 1
    assert any("different opportunity" in warning.value for warning in app.warning)
    assert app.button(key="saved_jobs_confirm_different")


def test_confirming_a_possible_duplicate_saves_both_jobs():
    save_job(OWNER, "MaybeCo", "Analyst")
    app = _render("page_saved_jobs", OWNER)
    app.text_input(key="save_job_company").input("MaybeCo")
    app.text_input(key="save_job_role").input("Analyst")
    app.button(key="save_job_submit").click().run()

    app.button(key="saved_jobs_confirm_different").click().run()

    assert not app.exception
    assert len(list_saved_jobs(OWNER)) == 2
    assert any("Saved Analyst at MaybeCo" in success.value for success in app.success)


def test_cancelling_a_possible_duplicate_saves_nothing():
    save_job(OWNER, "MaybeCo", "Analyst")
    app = _render("page_saved_jobs", OWNER)
    app.text_input(key="save_job_company").input("MaybeCo")
    app.text_input(key="save_job_role").input("Analyst")
    app.button(key="save_job_submit").click().run()

    app.button(key="saved_jobs_cancel_different").click().run()

    assert len(list_saved_jobs(OWNER)) == 1
    assert any("Not saved" in info.value for info in app.info)


def test_form_refuses_a_job_without_company_and_role():
    app = _render("page_saved_jobs", OWNER)

    app.button(key="save_job_submit").click().run()

    assert list_saved_jobs(OWNER) == []
    assert any("needs a company and a role" in error.value for error in app.error)


def test_remove_button_unsaves_the_job_and_confirms():
    save_job(OWNER, "GoneCo", "Analyst")
    job_id = list_saved_jobs(OWNER)[0]["id"]
    app = _render("page_saved_jobs", OWNER)

    app.button(key=f"remove_saved_{job_id}").click().run()

    assert not app.exception
    assert list_saved_jobs(OWNER) == []
    assert any("Removed from your saved jobs." in success.value for success in app.success)
    assert any("No saved jobs yet" in info.value for info in app.info)


def test_saved_jobs_page_never_shows_another_accounts_postings():
    save_job(OTHER, "OtherCo", "Analyst")

    app = _render("page_saved_jobs", OWNER)

    assert not app.exception
    assert not any("OtherCo" in name for name in _saved_company_names(app))


# ---- Activity -----------------------------------------------------------------

def test_activity_page_lists_events_newest_first_with_readable_labels():
    store = DbApplicationStore(OWNER)
    tracker = ApplicationTracker(store)
    tracker.add_application(_record("older", "applied", "OlderCo"))
    tracker.update_status("older", "interviewing")

    app = _render("page_activity", OWNER)

    assert not app.exception
    table = app.dataframe[0].value
    assert list(table["Event"]) == ["Status changed", "Application created"]
    assert list(table["Company"]) == ["OlderCo", "OlderCo"]
    assert table["Detail"].tolist()[0] == "applied -> interviewing"


def test_activity_page_shows_detail_edits():
    store = DbApplicationStore(OWNER)
    tracker = ApplicationTracker(store)
    tracker.add_application(_record("edit-1", "applied", "EditCo"))
    tracker.update_details("edit-1", company="EditCo Ltd")

    app = _render("page_activity", OWNER)

    table = app.dataframe[0].value
    assert "Details updated" in list(table["Event"])


def test_activity_page_shows_empty_state_for_a_new_account():
    app = _render("page_activity", "brand-new@example.com")

    assert not app.exception
    assert not app.dataframe
    assert app.info


def test_activity_page_never_shows_another_accounts_events():
    ApplicationTracker(DbApplicationStore(OTHER)).add_application(_record("theirs", "applied", "TheirCo"))

    app = _render("page_activity", OWNER)

    assert not app.dataframe
