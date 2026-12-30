from src.agents.jd_parser import JDParser, infer_role_from_lines, looks_like_title
from src.workflows.job_analysis_workflow import UNKNOWN_FIELD, tracker_safe_field

SENTENCE_LINE = "We are looking for a motivated Junior Software Engineer with an interest in AI."
PASTED_JD_WITHOUT_LABELS = "\n".join([
    SENTENCE_LINE,
    "",
    "Responsibilities:",
    "- Build prototypes.",
])


def test_looks_like_title_accepts_short_title():
    assert looks_like_title("AI Project Intern")


def test_looks_like_title_rejects_sentence():
    assert not looks_like_title(SENTENCE_LINE)


def test_looks_like_title_rejects_line_ending_with_period():
    assert not looks_like_title("Junior Engineer.")


def test_infer_role_skips_sentence_and_returns_title():
    lines = [SENTENCE_LINE, "AI Project Intern", "Company: ExampleTech"]

    assert infer_role_from_lines(lines) == "AI Project Intern"


def test_infer_role_returns_not_specified_when_only_sentences():
    assert infer_role_from_lines([SENTENCE_LINE]) == UNKNOWN_FIELD


def test_rule_parser_does_not_use_sentence_as_role():
    parsed = JDParser().rule_based_parse(PASTED_JD_WITHOUT_LABELS)

    assert parsed.role == UNKNOWN_FIELD


def test_tracker_safe_field_keeps_real_name():
    assert tracker_safe_field("  ExampleTech ") == "ExampleTech"


def test_tracker_safe_field_replaces_sentence_with_not_specified():
    assert tracker_safe_field(SENTENCE_LINE) == UNKNOWN_FIELD


def test_tracker_safe_field_replaces_empty_with_not_specified():
    assert tracker_safe_field("") == UNKNOWN_FIELD
