"""Turn a generated cover letter (plain text / simple Markdown) into Word or PDF bytes."""

import re
from io import BytesIO

from docx import Document
from fpdf import FPDF

PDF_FONT = "Helvetica"
PDF_FONT_SIZE = 11
PDF_LINE_HEIGHT_MM = 6
PDF_PARAGRAPH_GAP_MM = 3
PDF_MARGIN_MM = 20
PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")
MARKDOWN_MARKS = re.compile(r"\*\*|__|^#+\s*", re.MULTILINE)
SAFE_REPLACEMENTS = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2022": "-", "\u2026": "...",
}
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"


def _paragraphs(text: str) -> list[str]:
    """Split on blank lines and drop simple Markdown marks the PDF/Word file would show as-is."""
    cleaned = MARKDOWN_MARKS.sub("", text)
    return [block.strip() for block in PARAGRAPH_SPLIT.split(cleaned) if block.strip()]


def _latin1_safe(text: str) -> str:
    """The built-in PDF font only covers Latin-1, so map common punctuation and drop the rest."""
    for source, target in SAFE_REPLACEMENTS.items():
        text = text.replace(source, target)
    return text.encode("latin-1", "replace").decode("latin-1")


def cover_letter_to_docx(text: str) -> bytes:
    document = Document()
    for paragraph in _paragraphs(text):
        document.add_paragraph(paragraph)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def cover_letter_to_pdf(text: str) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_margins(PDF_MARGIN_MM, PDF_MARGIN_MM, PDF_MARGIN_MM)
    pdf.set_auto_page_break(True, margin=PDF_MARGIN_MM)
    pdf.add_page()
    pdf.set_font(PDF_FONT, size=PDF_FONT_SIZE)
    for paragraph in _paragraphs(text):
        pdf.multi_cell(0, PDF_LINE_HEIGHT_MM, _latin1_safe(paragraph), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(PDF_PARAGRAPH_GAP_MM)
    return bytes(pdf.output())
