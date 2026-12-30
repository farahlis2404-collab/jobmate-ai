from types import SimpleNamespace

from src.tools.material_validator import MaterialValidator

JD = SimpleNamespace(company="AcmeCo", role="Data Analyst")
PROFILE = {}


def _words(count: int) -> str:
    return " ".join(["experience"] * count)


def test_empty_cover_letter_fails_validation():
    result = MaterialValidator().validate_cover_letter("", JD, PROFILE)

    assert result["passed"] is False
    assert result["errors"] == ["empty text"]


def test_short_cover_letter_is_an_error():
    result = MaterialValidator().validate_cover_letter(_words(50), JD, PROFILE)

    assert result["passed"] is False
    assert "word count < 120" in result["errors"]


def test_long_cover_letter_is_only_a_warning():
    result = MaterialValidator().validate_cover_letter(_words(500), JD, PROFILE)

    assert result["passed"] is True
    assert "word count > 450" in result["warnings"]


def test_placeholder_and_missing_company_or_role_are_warnings():
    text = _words(130) + " [Company] apply"

    result = MaterialValidator().validate_cover_letter(text, JD, PROFILE)

    assert result["passed"] is True
    assert "contains placeholder" in result["warnings"]
    assert "does not mention company" in result["warnings"]
    assert "does not mention role" in result["warnings"]


def test_company_and_role_mentions_are_case_insensitive():
    text = _words(130) + " acmeco data analyst"

    result = MaterialValidator().validate_cover_letter(text, JD, PROFILE)

    assert "does not mention company" not in result["warnings"]
    assert "does not mention role" not in result["warnings"]
    assert result["word_count"] == 133
