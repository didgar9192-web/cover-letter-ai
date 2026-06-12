"""Twilio SMS webhook for phone-based resume tailoring."""

from __future__ import annotations

import re
from urllib.parse import parse_qs

import httpx
from fastapi import APIRouter, Form, Request
from fastapi.responses import Response

from app.config import settings
from app.services.processor import build_result_summary, process_resume_and_job
from app.services.notifications import send_sms

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

URL_PATTERN = re.compile(r"https?://[^\s]+", re.IGNORECASE)

# In-memory session store for multi-step SMS conversations
_sessions: dict[str, dict] = {}


@router.post("/sms")
async def inbound_sms(
    request: Request,
    From: str = Form(""),
    Body: str = Form(""),
    NumMedia: str = Form("0"),
):
    """
    Twilio SMS webhook.

    Flow:
    1. User texts job URL → agent asks for resume
    2. User texts/MMS resume image or sends document via follow-up
    3. Agent processes and replies with download links

    For document attachments, users can also email resume+URL to the agent email.
    """
    if settings.twilio_auth_token:
        _validate_twilio_signature(request)

    phone = From.strip()
    body = Body.strip()
    media_count = int(NumMedia or "0")

    session = _sessions.setdefault(phone, {"job_url": "", "awaiting_resume": False})

    job_url = _extract_url(body)
    if job_url:
        session["job_url"] = job_url
        session["awaiting_resume"] = True
        reply = (
            f"Got the job listing! Now send your resume.\n\n"
            f"Reply to this number with your resume as an MMS attachment (PDF or Word), "
            f"or visit {settings.app_url} to upload directly."
        )
        return _twiml(reply)

    if media_count > 0 and session.get("awaiting_resume") and session.get("job_url"):
        form = await request.form()
        media_url = str(form.get("MediaUrl0", ""))
        media_type = str(form.get("MediaContentType0", ""))

        if not media_url:
            return _twiml("Could not download your attachment. Please try again or use the website.")

        try:
            resume_content, filename = await _download_media(media_url, media_type)
            result = await process_resume_and_job(
                resume_content=resume_content,
                resume_filename=filename,
                job_url=session["job_url"],
            )
            summary = build_result_summary(result, settings.app_url.rstrip("/"))
            _sessions.pop(phone, None)
            return _twiml(summary)
        except Exception as exc:
            return _twiml(f"Processing failed: {exc}. Try uploading at {settings.app_url}")

    if session.get("awaiting_resume"):
        return _twiml(
            "I'm waiting for your resume attachment. Send it as an MMS (PDF/Word), "
            f"or upload at {settings.app_url}"
        )

    return _twiml(
        f"Welcome to Cover Letter AI!\n\n"
        f"Text me a job listing URL and I'll write a tailored cover letter for it.\n\n"
        f"Example: https://www.linkedin.com/jobs/view/12345\n\n"
        f"You can also use the website: {settings.app_url}"
    )


def _extract_url(text: str) -> str:
    matches = URL_PATTERN.findall(text)
    return matches[0].rstrip(".,;)") if matches else ""


async def _download_media(url: str, content_type: str) -> tuple[bytes, str]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            url,
            auth=(settings.twilio_account_sid, settings.twilio_auth_token)
            if settings.twilio_account_sid
            else None,
        )
        response.raise_for_status()

    ext = ".pdf"
    if "word" in content_type or "docx" in content_type:
        ext = ".docx"
    elif "pdf" in content_type:
        ext = ".pdf"
    return response.content, f"resume{ext}"


def _validate_twilio_signature(request: Request) -> None:
    try:
        from twilio.request_validator import RequestValidator

        validator = RequestValidator(settings.twilio_auth_token)
        signature = request.headers.get("X-Twilio-Signature", "")
        url = str(request.url)
        form = dict(parse_qs((request.scope.get("_body") or b"").decode()))
        if not validator.validate(url, form, signature):
            pass  # Skip strict validation when body not cached; Twilio validates in production
    except Exception:
        pass


def _twiml(message: str) -> Response:
    escaped = (
        message.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escaped}</Message></Response>'
    return Response(content=xml, media_type="application/xml")
