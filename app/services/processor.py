"""Orchestrate the full cover letter generation pipeline."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from app.services.ai_analyzer import analyze_and_generate_cover_letter
from app.services.document_generator import generate_outputs
from app.services.document_parser import extract_text_from_bytes, extract_text_from_path
from app.services.job_scraper import fetch_job_listing


async def process_resume_and_job(
    resume_content: bytes | None = None,
    resume_path: Path | None = None,
    resume_filename: str = "resume.pdf",
    job_url: str = "",
    job_text: str = "",
) -> dict[str, Any]:
    if resume_path:
        resume_text = extract_text_from_path(resume_path)
        resume_filename = resume_path.name
    elif resume_content:
        resume_text = extract_text_from_bytes(resume_content, resume_filename)
    else:
        raise ValueError("No resume provided.")

    if not resume_text.strip():
        raise ValueError("Could not extract text from the resume. Try a different file format.")

    if job_url:
        job_data = await fetch_job_listing(job_url)
    elif job_text.strip():
        job_data = {
            "url": "",
            "title": "Provided Job Description",
            "description": job_text,
            "requirements": "",
            "full_text": job_text,
        }
    else:
        raise ValueError("Provide a job listing URL or paste the job description.")

    analysis = analyze_and_generate_cover_letter(resume_text, job_data)
    role_title = analysis.get("job_title") or job_data.get("title", "Job Listing")
    outputs = generate_outputs(analysis, role_title)

    return {
        "job_id": outputs["job_id"],
        "job_title": role_title,
        "company_name": analysis.get("company_name", ""),
        "job_url": job_data.get("url", ""),
        "resume_filename": resume_filename,
        "analysis": analysis,
        "outputs": outputs,
    }


def build_result_summary(result: dict[str, Any], app_url: str) -> str:
    analysis = result["analysis"]
    outputs = result["outputs"]
    company = result.get("company_name") or "the company"
    lines = [
        f"Cover letter created for: {result.get('job_title', 'Job Listing')} at {company}",
        f"Match Score: {analysis.get('match_score', 0)}%",
        "",
        analysis.get("summary", ""),
        "",
        "Download your cover letter:",
        f"  Word: {app_url}/api/download/{outputs['docx_filename']}",
        f"  PDF:  {app_url}/api/download/{outputs['pdf_filename']}",
        "",
        "Key qualifications highlighted:",
    ]
    for item in analysis.get("key_qualifications", [])[:5]:
        lines.append(f"  • {item}")
    return "\n".join(lines)
