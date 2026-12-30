from datetime import datetime

from src.tools.todays_actions import MAX_ACTIONS, todays_actions

TODAY = datetime(2026, 12, 28, 9, 0, 0)
COMPLETE_PROFILE = {"contact": {"name": "Farah", "email": "f@example.com", "phone": "+60123456789"}}


def _app(status: str, company: str = "Acme", role: str = "Data Intern", created_at: str = "2026-12-27 10:00:00"):
    return {"status": status, "company": company, "role": role, "created_at": created_at}


def test_no_applications_and_complete_profile_gives_no_actions():
    assert todays_actions([], TODAY, COMPLETE_PROFILE) == []


def test_offer_comes_before_interview_and_follow_up():
    apps = [
        _app("applied", company="Late", created_at="2026-12-10 10:00:00"),
        _app("interviewing", company="Mid"),
        _app("offer", company="Top"),
    ]

    actions = todays_actions(apps, TODAY, COMPLETE_PROFILE)

    assert actions[0]["action"] == "Respond to the offer from Top"
    assert actions[1]["action"].endswith("at Mid")
    assert actions[2]["action"] == "Follow up with Late"


def test_recent_applied_application_is_not_a_follow_up():
    actions = todays_actions([_app("applied", created_at="2026-12-27 10:00:00")], TODAY, COMPLETE_PROFILE)

    assert actions == []


def test_interested_application_asks_for_a_decision():
    actions = todays_actions([_app("interested")], TODAY, COMPLETE_PROFILE)

    assert actions == [{
        "action": "Decide whether to apply: Data Intern at Acme",
        "reason": "Saved but not applied yet.",
    }]


def test_missing_profile_asks_to_build_it():
    actions = todays_actions([], TODAY, None)

    assert actions[0]["action"] == "Build your profile on the Resume page"


def test_missing_contact_details_are_named_in_the_action():
    profile = {"contact": {"name": "Farah", "email": "", "phone": ""}}

    actions = todays_actions([], TODAY, profile)

    assert actions[0]["action"] == "Add your email and phone number on the Resume page"


def test_missing_company_or_role_shows_not_specified():
    actions = todays_actions([{"status": "interested"}], TODAY, COMPLETE_PROFILE)

    assert actions[0]["action"] == "Decide whether to apply: not specified at not specified"


def test_actions_are_capped_at_the_limit():
    apps = [_app("interested", company=f"Co{i}") for i in range(MAX_ACTIONS + 3)]

    assert len(todays_actions(apps, TODAY, COMPLETE_PROFILE)) == MAX_ACTIONS
