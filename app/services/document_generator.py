"""Generate cover letters as Word and PDF documents."""

from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.config import settings


def generate_outputs(
    analysis: dict[str, Any],
    job_title: str,
    job_id: str | None = None,
) -> dict[str, str]:
    settings.ensure_dirs()
    job_id = job_id or uuid.uuid4().hex[:12]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_name = f"cover_letter_{timestamp}_{job_id}"

    docx_path = settings.outputs_dir / f"{base_name}.docx"
    pdf_path = settings.outputs_dir / f"{base_name}.pdf"

    _write_docx(docx_path, analysis, job_title)
    _write_pdf(pdf_path, analysis, job_title)

    return {
        "job_id": job_id,
        "docx_path": str(docx_path),
        "pdf_path": str(pdf_path),
        "docx_filename": docx_path.name,
        "pdf_filename": pdf_path.name,
    }


def _format_date() -> str:
    return datetime.now(timezone.utc).strftime("%B %d, %Y")


def _contact_lines(analysis: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    name = analysis.get("candidate_name", "").strip()
    if name:
        lines.append(name)
    location = analysis.get("candidate_location", "").strip()
    if location:
        lines.append(location)
    email = analysis.get("candidate_email", "").strip()
    if email:
        lines.append(email)
    phone = analysis.get("candidate_phone", "").strip()
    if phone:
        lines.append(phone)
    return lines


def _write_docx(path: Path, analysis: dict[str, Any], job_title: str) -> None:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    for line in _contact_lines(analysis):
        p = doc.add_paragraph(line)
        p.paragraph_format.space_after = Pt(0)

    doc.add_paragraph()
    date_p = doc.add_paragraph(_format_date())
    date_p.paragraph_format.space_after = Pt(12)

    company = analysis.get("company_name", "").strip()
    role = analysis.get("job_title", job_title).strip()
    if company:
        doc.add_paragraph(company)
    if role:
        doc.add_paragraph(f"Re: {role}")

    doc.add_paragraph()

    salutation = doc.add_paragraph(analysis.get("salutation", "Dear Hiring Manager,"))
    salutation.paragraph_format.space_after = Pt(12)

    for block in analysis.get("cover_letter_body", "").split("\n\n"):
        block = block.strip()
        if block:
            p = doc.add_paragraph(block)
            p.paragraph_format.space_after = Pt(10)
            p.paragraph_format.line_spacing = 1.15

    doc.add_paragraph()
    closing = doc.add_paragraph(analysis.get("closing", "Sincerely,"))
    closing.paragraph_format.space_after = Pt(24)

    name = analysis.get("candidate_name", "").strip()
    if name:
        doc.add_paragraph(name)

    doc.add_page_break()
    _add_analysis_appendix(doc, analysis, job_title)

    doc.save(path)


def _add_analysis_appendix(doc: Document, analysis: dict[str, Any], job_title: str) -> None:
    title = doc.add_heading("Cover Letter Analysis", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run(f"Role: {analysis.get('job_title', job_title)}\n")
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(80, 80, 80)
    run2 = meta.add_run(f"Match Score: {analysis.get('match_score', 0)}%")
    run2.font.size = Pt(10)
    run2.bold = True

    doc.add_paragraph()
    _add_section(doc, "Fit Summary", analysis.get("summary", ""))
    _add_bullet_section(doc, "Key Qualifications Matched", analysis.get("key_qualifications", []))
    _add_bullet_section(doc, "Talking Points Used", analysis.get("talking_points", []))
    _add_bullet_section(doc, "Customization Tips", analysis.get("customization_tips", []))


def _add_section(doc: Document, heading: str, text: str) -> None:
    doc.add_heading(heading, level=1)
    doc.add_paragraph(text)


def _add_bullet_section(doc: Document, heading: str, items: list[str]) -> None:
    if not items:
        return
    doc.add_heading(heading, level=1)
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def _write_pdf(path: Path, analysis: dict[str, Any], job_title: str) -> None:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=1.0 * inch,
        rightMargin=1.0 * inch,
        topMargin=1.0 * inch,
        bottomMargin=1.0 * inch,
    )

    styles = getSampleStyleSheet()
    contact_style = ParagraphStyle(
        "Contact",
        parent=styles["Normal"],
        fontSize=11,
        leading=14,
        spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "LetterBody",
        parent=styles["Normal"],
        fontSize=11,
        leading=16,
        spaceAfter=10,
        alignment=0,
    )
    heading_style = ParagraphStyle(
        "AppendixHeading",
        parent=styles["Heading2"],
        fontSize=13,
        spaceBefore=14,
        spaceAfter=6,
        textColor=colors.HexColor("#2c5282"),
    )
    bullet_style = ParagraphStyle(
        "Bullet",
        parent=styles["Normal"],
        fontSize=10,
        leading=13,
        leftIndent=18,
        spaceAfter=4,
    )

    story: list[Any] = []

    for line in _contact_lines(analysis):
        story.append(Paragraph(_escape(line), contact_style))

    story.append(Spacer(1, 12))
    story.append(Paragraph(_escape(_format_date()), body_style))
    story.append(Spacer(1, 12))

    company = analysis.get("company_name", "").strip()
    role = analysis.get("job_title", job_title).strip()
    if company:
        story.append(Paragraph(_escape(company), body_style))
    if role:
        story.append(Paragraph(f"Re: {_escape(role)}", body_style))

    story.append(Spacer(1, 12))
    story.append(Paragraph(_escape(analysis.get("salutation", "Dear Hiring Manager,")), body_style))

    for block in analysis.get("cover_letter_body", "").split("\n\n"):
        block = block.strip()
        if block:
            story.append(Paragraph(_escape(block), body_style))

    story.append(Spacer(1, 12))
    story.append(Paragraph(_escape(analysis.get("closing", "Sincerely,")), body_style))
    story.append(Spacer(1, 24))

    name = analysis.get("candidate_name", "").strip()
    if name:
        story.append(Paragraph(_escape(name), body_style))

    story.append(Spacer(1, 36))
    story.append(Paragraph("— Analysis —", heading_style))
    story.append(
        Paragraph(
            f"<b>Match Score:</b> {analysis.get('match_score', 0)}%",
            bullet_style,
        )
    )
    story.append(Paragraph(_escape(analysis.get("summary", "")), bullet_style))

    for section_title, key in [
        ("Key Qualifications", "key_qualifications"),
        ("Talking Points", "talking_points"),
        ("Customization Tips", "customization_tips"),
    ]:
        items = analysis.get(key, [])
        if items:
            story.append(Paragraph(section_title, heading_style))
            for item in items:
                story.append(Paragraph(f"• {_escape(item)}", bullet_style))

    doc.build(story)
    path.write_bytes(buffer.getvalue())


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )
