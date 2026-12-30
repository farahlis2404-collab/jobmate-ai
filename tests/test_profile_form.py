from src.ui.profile_form import (
    PROFILE_FORM_FLAG_KEY,
    apply_profile_to_form,
    form_values_from_profile,
)

PARSED_PROFILE = {
    "education": [
        {"school": "Example University", "degree": "B.S. in Computer Science", "details": "Final year project on CV"},
    ],
    "skills": {
        "programming": ["Python", "SQL"],
        "machine_learning": ["PyTorch"],
        "tools": ["Docker", "Git"],
        "domains": ["Computer Vision"],
        "other": ["Public speaking"],
    },
    "projects": [
        {"name": "Sales Dashboard", "description": "Power BI report", "keywords": ["Power BI", "DAX"]},
    ],
}


def test_form_values_map_parsed_skills_to_form_fields():
    values = form_values_from_profile(PARSED_PROFILE)

    assert values["skills"] == {
        "programming": "Python, SQL",
        "ml_skills": "PyTorch",
        "tools": "Docker, Git",
        "domains": "Computer Vision",
        "others": "Public speaking",
    }


def test_form_values_map_education_details_into_focus():
    values = form_values_from_profile(PARSED_PROFILE)

    assert values["education"] == [
        {
            "degree": "B.S. in Computer Science",
            "school": "Example University",
            "focus": "Final year project on CV",
        }
    ]


def test_form_values_join_project_keywords_into_text():
    values = form_values_from_profile(PARSED_PROFILE)

    assert values["projects"] == [
        {"name": "Sales Dashboard", "description": "Power BI report", "keywords": "Power BI, DAX"}
    ]


def test_form_values_tolerate_missing_or_malformed_sections():
    values = form_values_from_profile({"education": "not a list", "skills": None, "projects": [None, {"name": ""}]})

    assert values["education"] == []
    assert values["projects"] == []
    assert values["skills"] == {
        "programming": "",
        "ml_skills": "",
        "tools": "",
        "domains": "",
        "others": "",
    }


def test_apply_profile_to_form_writes_widget_keys_and_flag():
    state: dict = {}

    apply_profile_to_form(state, PARSED_PROFILE)

    assert state["edu_degree_0"] == "B.S. in Computer Science"
    assert state["edu_school_0"] == "Example University"
    assert state["project_name_0"] == "Sales Dashboard"
    assert state["project_keywords_0"] == "Power BI, DAX"
    assert state["skill_programming"] == "Python, SQL"
    assert state["skill_ml"] == "PyTorch"
    assert state[PROFILE_FORM_FLAG_KEY] is True
    assert state["profile_education"][0]["school"] == "Example University"
    assert state["profile_projects"][0]["name"] == "Sales Dashboard"


def test_apply_profile_to_form_replaces_previous_entries():
    state: dict = {
        "profile_education": [{"degree": "old", "school": "old", "focus": ""}, {"degree": "old2", "school": "x", "focus": ""}],
    }

    apply_profile_to_form(state, PARSED_PROFILE)

    assert len(state["profile_education"]) == 1
    assert state["profile_education"][0]["degree"] == "B.S. in Computer Science"


def test_profile_summary_is_readable_markdown_not_json():
    from src.ui.profile_form import profile_summary_markdown

    text = profile_summary_markdown(PARSED_PROFILE)

    assert "**Education**" in text
    assert "B.S. in Computer Science · Example University" in text
    assert "- **Programming:** Python, SQL" in text
    assert "**Projects**" in text
    assert "**Sales Dashboard**" in text
    assert "{" not in text and '"skills"' not in text


def test_profile_summary_handles_empty_profile():
    from src.ui.profile_form import profile_summary_markdown

    text = profile_summary_markdown({})

    assert text.count("None found") == 2
