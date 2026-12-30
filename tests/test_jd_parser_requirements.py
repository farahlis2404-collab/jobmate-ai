from src.agents.jd_parser import JDParser

PLAIN_POST = """Data Analyst Intern
Brightwave Retail Group
Petaling Jaya (On-site)

Requirements

SQL and Python
Comfortable with HTML/CSS/JavaScript and APIs

Preferred

Power BI
Tableau

Benefits

Medical leave
"""

BULLET_POST = """Data Analyst Intern
Brightwave Retail Group

Requirements:
- SQL
- Python

Preferred Qualifications:
- Power BI
"""


def test_plain_line_requirements_are_collected():
    parsed = JDParser().parse(PLAIN_POST)

    assert parsed.required_skills == [
        "SQL and Python",
        "Comfortable with HTML/CSS/JavaScript and APIs",
    ]


def test_plain_line_preferred_items_are_collected():
    parsed = JDParser().parse(PLAIN_POST)

    assert parsed.preferred_skills == ["Power BI", "Tableau"]


def test_section_stops_at_benefits_heading():
    parsed = JDParser().parse(PLAIN_POST)

    assert "Medical leave" not in parsed.required_skills
    assert "Medical leave" not in parsed.preferred_skills


def test_bulleted_requirements_still_work():
    parsed = JDParser().parse(BULLET_POST)

    assert parsed.required_skills == ["SQL", "Python"]
    assert parsed.preferred_skills == ["Power BI"]
