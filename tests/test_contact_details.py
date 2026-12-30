from src.tools.contact_details import (
    DEFAULT_NAME,
    candidate_name,
    contact_from_profile,
    extract_contact,
    missing_contact_fields,
)

RESUME_TEXT = """Farah Example
farah.example@mail.com | +60 12-345 6789
Education
B.S. in Computer Science, 2019-2023
"""


def test_extract_contact_finds_name_email_and_phone():
    contact = extract_contact(RESUME_TEXT)

    assert contact == {
        "name": "Farah Example",
        "email": "farah.example@mail.com",
        "phone": "+60 12-345 6789",
    }


def test_extract_contact_ignores_year_ranges_as_phone():
    contact = extract_contact("Jane Doe\n2019-2023 University\n")

    assert contact["phone"] == ""


def test_extract_contact_leaves_name_blank_for_heading_lines():
    contact = extract_contact("Curriculum Vitae\nname here\n")

    assert contact["name"] == ""


def test_contact_from_profile_defaults_missing_fields_to_empty():
    assert contact_from_profile({}) == {"name": "", "email": "", "phone": ""}


def test_missing_contact_fields_lists_only_blank_fields():
    profile = {"contact": {"name": "Farah", "email": "", "phone": "  "}}

    assert missing_contact_fields(profile) == ["email", "phone number"]


def test_candidate_name_prefers_contact_then_legacy_name_then_default():
    assert candidate_name({"contact": {"name": "Farah"}, "name": "Old"}) == "Farah"
    assert candidate_name({"name": "Old"}) == "Old"
    assert candidate_name({}) == DEFAULT_NAME


def test_parsed_contact_fills_the_form_widgets():
    from src.ui.profile_form import CONTACT_WIDGET_KEYS, apply_profile_to_form

    state: dict = {}
    apply_profile_to_form(state, {"contact": {"name": "Farah", "email": "f@example.com", "phone": "012-3456789"}})

    assert state[CONTACT_WIDGET_KEYS["name"]] == "Farah"
    assert state[CONTACT_WIDGET_KEYS["email"]] == "f@example.com"
    assert state[CONTACT_WIDGET_KEYS["phone"]] == "012-3456789"
