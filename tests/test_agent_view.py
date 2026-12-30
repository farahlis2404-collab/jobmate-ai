from src.ui.agent_view import EMPTY_TEXT, MAX_LIST_ITEMS, format_fields


def test_scalar_fields_become_label_value_lines():
    text = format_fields({"match_score": 0.74, "company": "ExampleTech"})

    assert "**Match score:** 0.74" in text
    assert "**Company:** ExampleTech" in text


def test_string_list_becomes_bullets():
    text = format_fields({"strengths": ["Python", "PyTorch"]})

    assert "- Python" in text
    assert "- PyTorch" in text


def test_long_list_is_truncated_with_count():
    items = [f"item {i}" for i in range(MAX_LIST_ITEMS + 3)]

    text = format_fields({"gaps": items})

    assert "_and 3 more_" in text


def test_empty_dict_shows_placeholder():
    assert format_fields({}) == EMPTY_TEXT


def test_empty_value_shows_placeholder():
    assert "**Location:** _None_" in format_fields({"location": ""})


def test_boolean_is_yes_or_no():
    text = format_fields({"saved": True, "cover_letter": False})

    assert "**Saved:** Yes" in text
    assert "**Cover letter:** No" in text
