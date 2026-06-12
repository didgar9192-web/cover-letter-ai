"""Inbound email webhook for SendGrid Inbound Parse."""

from __future__ import annotations

import re
from email import policy
from email.parser import BytesParser
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Request

from app.config import settings
from app.services.processor import build_result_summary, process_resume_and_job
from app.services.notifications import send_email

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


@router.post("/email")
async def inbound_email(request: Request):
    """
    Receives inbound email via SendGrid Inbound Parse or similar.

    Expected format (multipart/form-data):
    - from: sender email
    - subject: email subject (optional job URL can be here)
    - text: plain text body (can contain job URL)
    - attachment1, attachment2, ...: resume files
    """
    if settings.sendgrid_inbound_secret:
        secret = request.headers.get("X-Inbound-Secret", "")
        if secret != settings.sendgrid_inbound_secret:
            raise HTTPException(status_code=401, detail="Invalid webhook secret.")

    form = await request.form()
    sender = str(form.get("from", "")).strip()
    subject = str(form.get("subject", "")).strip()
    body = str(form.get("text", "") or form.get("html", "")).strip()

    job_url = _extract_job_url(subject + " " + body)
    if not job_url:
        if sender:
            send_email(
                sender,
                "Cover Letter AI — Job URL Required",
                "Please include a job listing URL in your email subject or body, "
                "and attach your resume as a PDF or Word document.",
            )
        return {"status": "missing_job_url"}

    resume_file = None
    resume_filename = ""
    for key, value in form.multi_items():
        if not key.startswith("attachment"):
            continue
        if hasattr(value, "filename") and value.filename:
            suffix = Path(value.filename).suffix.lower()
            if suffix in {".pdf", ".docx", ".doc"}:
                resume_file = await value.read()
                resume_filename = value.filename
                break

    if not resume_file:
        if sender:
            send_email(
                sender,
                "Cover Letter AI — Resume Required",
                "No resume attachment found. Please attach your resume as a PDF or Word (.docx) file.",
            )
        return {"status": "missing_resume"}

    try:
        result = await process_resume_and_job(
            resume_content=resume_file,
            resume_filename=resume_filename,
            job_url=job_url,
        )
    except Exception as exc:
        if sender:
            send_email(sender, "Cover Letter AI — Processing Error", f"Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    summary = build_result_summary(result, settings.app_url.rstrip("/"))
    if sender:
        send_email(
            sender,
            f"Your Cover Letter — {result.get('job_title', 'Job Match')}",
            summary,
        )

    return {"status": "success", "job_id": result["job_id"]}


@router.post("/email/raw")
async def inbound_email_raw(request: Request):
    """Alternative endpoint for raw MIME email (Mailgun, Postmark, etc.)."""
    raw = await request.body()
    message = BytesParser(policy=policy.default).parsebytes(raw)

    sender = message.get("From", "")
    subject = message.get("Subject", "")
    body = ""
    resume_content = None
    resume_filename = "resume.pdf"

    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain" and not body:
                body = part.get_content()
            disposition = str(part.get("Content-Disposition", ""))
            if "attachment" in disposition:
                filename = part.get_filename() or ""
                if Path(filename).suffix.lower() in {".pdf", ".docx", ".doc"}:
                    resume_content = part.get_payload(decode=True)
                    resume_filename = filename
    else:
        body = message.get_content()

    job_url = _extract_job_url(f"{subject} {body}")
    if not job_url or not resume_content:
        return {"status": "incomplete", "has_url": bool(job_url), "has_resume": bool(resume_content)}

    result = await process_resume_and_job(
        resume_content=resume_content,
        resume_filename=resume_filename,
        job_url=job_url,
    )
    summary = build_result_summary(result, settings.app_url.rstrip("/"))
    if sender:
        send_email(sender, f"Your Cover Letter — {result.get('job_title')}", summary)

    return {"status": "success", "job_id": result["job_id"]}


def _extract_job_url(text: str) -> str:
    matches = URL_PATTERN.findall(text)
    for url in matches:
        cleaned = url.rstrip(".,;)")
        if any(
            host in cleaned.lower()
            for host in [
                "linkedin.com",
                "indeed.com",
                "glassdoor.com",
                "monster.com",
                "ziprecruiter.com",
                "greenhouse.io",
                "lever.co",
                "workday.com",
                "jobs.",
                "careers.",
                "apply.",
            ]
        ):
            return cleaned
    return matches[0].rstrip(".,;)") if matches else ""
