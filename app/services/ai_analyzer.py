"""AI-powered resume-to-job comparison and cover letter generation."""

from __future__ import annotations

import json
import re
from typing import Any

from app.config import settings


SYSTEM_PROMPT = """You are an expert career coach and professional writer who crafts compelling, personalized cover letters.

Your job is to compare a candidate's resume against a specific job listing and write a tailored cover letter that:
- Opens with a strong, specific hook tied to the company or role (not generic fluff)
- Highlights 2-3 concrete achievements from the resume that directly match job requirements
- Uses keywords and language from the job description naturally
- Demonstrates genuine interest in the company and role
- Maintains a professional, confident tone — not arrogant or desperate
- Is concise: 3-4 paragraphs, roughly 250-400 words total
- Never invents experience, degrees, skills, or employers the candidate does not have

Extract the candidate's name and contact details from the resume when available.

Respond ONLY with valid JSON matching this schema:
{
  "match_score": <0-100 integer reflecting resume-to-job fit>,
  "summary": "<2-3 sentence overview of why this candidate is a strong fit>",
  "candidate_name": "<full name from resume, or empty string>",
  "candidate_email": "<email from resume, or empty string>",
  "candidate_phone": "<phone from resume, or empty string>",
  "candidate_location": "<city/state from resume, or empty string>",
  "company_name": "<company from job listing>",
  "job_title": "<role title from job listing>",
  "salutation": "<e.g. Dear Hiring Manager, or Dear [Name] Team,>",
  "cover_letter_body": "<full cover letter body as plain text with paragraphs separated by blank lines — do NOT include salutation, closing, or signature>",
  "closing": "Sincerely,",
  "key_qualifications": ["<qualification matched to job requirement>"],
  "talking_points": ["<specific resume achievement tied to a job need>"],
  "customization_tips": ["<actionable tip to personalize further before sending>"]
}"""


def analyze_and_generate_cover_letter(resume_text: str, job_data: dict[str, str]) -> dict[str, Any]:
    user_prompt = f"""JOB LISTING
URL: {job_data.get('url', 'N/A')}
Title: {job_data.get('title', 'Unknown')}

{job_data.get('full_text', '')}

---

CANDIDATE RESUME

{resume_text}

---

Compare this resume to the job listing and write a tailored cover letter. Return JSON only."""

    if settings.anthropic_api_key:
        content = _call_anthropic(user_prompt)
    elif settings.openai_api_key:
        content = _call_openai(user_prompt)
    else:
        raise ValueError(
            "No AI API key configured. Add ANTHROPIC_API_KEY or OPENAI_API_KEY to your .env file."
        )

    return _parse_analysis(content)


def _call_anthropic(user_prompt: str) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
        temperature=0.4,
    )
    return response.content[0].text


def _call_openai(user_prompt: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.4,
        response_format={"type": "json_object"},
    )
    return response.choices[0].message.content or "{}"


def _parse_analysis(content: str) -> dict[str, Any]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", content)
        if not match:
            raise ValueError("AI returned an invalid response. Please try again.")
        data = json.loads(match.group())

    return {
        "match_score": int(data.get("match_score", 0)),
        "summary": data.get("summary", ""),
        "candidate_name": data.get("candidate_name", ""),
        "candidate_email": data.get("candidate_email", ""),
        "candidate_phone": data.get("candidate_phone", ""),
        "candidate_location": data.get("candidate_location", ""),
        "company_name": data.get("company_name", ""),
        "job_title": data.get("job_title", ""),
        "salutation": data.get("salutation", "Dear Hiring Manager,"),
        "cover_letter_body": data.get("cover_letter_body", ""),
        "closing": data.get("closing", "Sincerely,"),
        "key_qualifications": data.get("key_qualifications", []),
        "talking_points": data.get("talking_points", []),
        "customization_tips": data.get("customization_tips", []),
    }
