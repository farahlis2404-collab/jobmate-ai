import pytest
from docx import Document

from src.tools.file_loader import load_json, load_text, save_json, save_text
from src.tools.resume_loader import load_resume_text

LONG_TEXT = "Built data pipelines and reports for the analytics team. " * 4


def test_text_resume_is_loaded_when_long_enough(tmp_path):
    resume = tmp_path / "resume.txt"
    resume.write_text(LONG_TEXT, encoding="utf-8")

    assert load_resume_text(str(resume)) == LONG_TEXT


def test_very_short_resume_is_rejected_as_unreadable(tmp_path):
    resume = tmp_path / "resume.txt"
    resume.write_text("Too short", encoding="utf-8")

    with pytest.raises(ValueError, match="too short"):
        load_resume_text(str(resume))


def test_missing_resume_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_resume_text(str(tmp_path / "missing.txt"))


def test_unsupported_resume_type_is_rejected(tmp_path):
    resume = tmp_path / "resume.rtf"
    resume.write_text(LONG_TEXT, encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported resume file type"):
        load_resume_text(str(resume))


def test_docx_resume_paragraphs_are_extracted_in_order(tmp_path):
    resume = tmp_path / "resume.docx"
    document = Document()
    document.add_paragraph("First paragraph of the resume.")
    document.add_paragraph("   ")
    document.add_paragraph(LONG_TEXT.strip())
    document.save(str(resume))

    text = load_resume_text(str(resume))

    assert text.splitlines()[0] == "First paragraph of the resume."
    assert LONG_TEXT.strip() in text
    assert "   " not in text.splitlines()


def test_save_and_load_text_and_json_round_trip(tmp_path):
    text_path = tmp_path / "nested" / "note.txt"
    json_path = tmp_path / "nested" / "data.json"

    save_text(str(text_path), "hello")
    save_json(str(json_path), '{"ok": true}')

    assert load_text(str(text_path)) == "hello"
    assert load_json(str(json_path)) == {"ok": True}
