"""REST API routes for cover letter generation."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.config import settings
from app.services.document_parser import SUPPORTED_EXTENSIONS
from app.services.processor import build_result_summary, process_resume_and_job
from app.services.notifications import send_email, send_sms

router = APIRouter(prefix="/api", tags=["api"])


@router.post("/cover-letter")
async def generate_cover_letter(
    resume: UploadFile = File(..., description="Resume PDF or Word document"),
    job_url: str = Form("", description="URL of the job listing"),
    job_text: str = Form("", description="Optional pasted job description"),
    notify_email: str = Form("", description="Optional email for results"),
    notify_phone: str = Form("", description="Optional phone for SMS results"),
):
    return await _process_request(resume, job_url, job_text, notify_email, notify_phone)


@router.post("/tailor")
async def tailor_resume_alias(
    resume: UploadFile = File(..., description="Resume PDF or Word document"),
    job_url: str = Form("", description="URL of the job listing"),
    job_text: str = Form("", description="Optional pasted job description"),
    notify_email: str = Form("", description="Optional email for results"),
    notify_phone: str = Form("", description="Optional phone for SMS results"),
):
    """Backward-compatible alias for /api/cover-letter."""
    return await _process_request(resume, job_url, job_text, notify_email, notify_phone)


async def _process_request(
    resume: UploadFile,
    job_url: str,
    job_text: str,
    notify_email: str,
    notify_phone: str,
):
    suffix = Path(resume.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Upload PDF or Word (.docx). Got: {suffix or 'unknown'}",
        )

    if not job_url.strip() and not job_text.strip():
        raise HTTPException(status_code=400, detail="Provide a job listing URL or paste the job description.")

    content = await resume.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum size is 10 MB.")

    try:
        result = await process_resume_and_job(
            resume_content=content,
            resume_filename=resume.filename or "resume.pdf",
            job_url=job_url.strip(),
            job_text=job_text.strip(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Processing failed: {exc}") from exc

    summary = build_result_summary(result, settings.app_url.rstrip("/"))
    role = result.get("job_title", "Job Match")

    if notify_email.strip():
        send_email(
            notify_email.strip(),
            f"Your Cover Letter — {role}",
            summary,
        )

    if notify_phone.strip():
        send_sms(notify_phone.strip(), summary)

    outputs = result["outputs"]
    analysis = result["analysis"]
    base = settings.app_url.rstrip("/")
    return {
        "success": True,
        "job_id": result["job_id"],
        "job_title": result["job_title"],
        "company_name": result.get("company_name", ""),
        "match_score": analysis["match_score"],
        "summary": analysis["summary"],
        "cover_letter_body": analysis["cover_letter_body"],
        "salutation": analysis["salutation"],
        "closing": analysis["closing"],
        "candidate_name": analysis["candidate_name"],
        "key_qualifications": analysis["key_qualifications"],
        "talking_points": analysis["talking_points"],
        "customization_tips": analysis["customization_tips"],
        "downloads": {
            "docx": f"{base}/api/download/{outputs['docx_filename']}",
            "pdf": f"{base}/api/download/{outputs['pdf_filename']}",
        },
    }


@router.get("/download/{filename}")
async def download_file(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    path = settings.outputs_dir / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found.")

    media = "application/pdf" if filename.endswith(".pdf") else (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path, media_type=media, filename=filename)


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "cover-letter-ai",
        "ai_configured": bool(settings.anthropic_api_key or settings.openai_api_key),
        "provider": "anthropic" if settings.anthropic_api_key else ("openai" if settings.openai_api_key else None),
        "sms_configured": bool(settings.twilio_account_sid),
        "email_configured": bool(settings.smtp_host),
    }
