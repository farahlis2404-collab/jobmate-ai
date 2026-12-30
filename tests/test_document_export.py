from io import BytesIO

from docx import Document

from src.tools.document_export import cover_letter_to_docx, cover_letter_to_pdf

LETTER = """Dear Hiring Manager,

I am applying for the Data Analyst (Intern) role at Brightwave Analytics.

**Why me:** I built a sales dashboard with SQL and pandas.

Kind regards,
Sample Candidate
"""


def test_docx_is_a_zip_word_file_with_the_letter_text():
    data = cover_letter_to_docx(LETTER)

    assert data[:2] == b"PK"
    paragraphs = [p.text for p in Document(BytesIO(data)).paragraphs]
    assert "Dear Hiring Manager," in paragraphs
    assert any("Brightwave Analytics" in p for p in paragraphs)


def test_docx_removes_markdown_bold_marks():
    paragraphs = [p.text for p in Document(BytesIO(cover_letter_to_docx(LETTER))).paragraphs]

    assert not any("**" in p for p in paragraphs)
    assert any(p.startswith("Why me:") for p in paragraphs)


def test_pdf_is_a_pdf_file():
    data = cover_letter_to_pdf(LETTER)

    assert data.startswith(b"%PDF")
    assert len(data) > 500


def test_pdf_handles_curly_quotes_and_unsupported_characters():
    tricky = "I\u2019m excited \u2014 \u201cdata\u201d matters \u2605"

    data = cover_letter_to_pdf(tricky)

    assert data.startswith(b"%PDF")
