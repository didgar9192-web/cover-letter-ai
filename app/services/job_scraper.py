"""Fetch and extract job listing content from a URL."""

from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


async def fetch_job_listing(url: str) -> dict[str, str]:
    async with httpx.AsyncClient(
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        response = await client.get(url)
        response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()

    title = _extract_title(soup)
    description = _extract_description(soup)
    requirements = _extract_requirements(soup, description)

    return {
        "url": url,
        "title": title,
        "description": description,
        "requirements": requirements,
        "full_text": f"Job Title: {title}\n\n{description}\n\n{requirements}".strip(),
    }


def _extract_title(soup: BeautifulSoup) -> str:
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True)
    return "Job Listing"


def _extract_description(soup: BeautifulSoup) -> str:
    selectors = [
        "[class*='description']",
        "[class*='job-description']",
        "[id*='description']",
        "article",
        "main",
    ]
    for selector in selectors:
        element = soup.select_one(selector)
        if element:
            text = _clean_text(element.get_text("\n"))
            if len(text) > 200:
                return text[:8000]

    body = soup.find("body")
    if body:
        return _clean_text(body.get_text("\n"))[:8000]
    return _clean_text(soup.get_text("\n"))[:8000]


def _extract_requirements(soup: BeautifulSoup, description: str) -> str:
    requirement_keywords = re.compile(
        r"(requirements?|qualifications?|skills?|experience|responsibilities?)",
        re.IGNORECASE,
    )
    sections: list[str] = []
    for heading in soup.find_all(["h2", "h3", "h4", "strong", "b"]):
        label = heading.get_text(strip=True)
        if requirement_keywords.search(label):
            sibling_text: list[str] = []
            for sibling in heading.find_next_siblings():
                if sibling.name in {"h1", "h2", "h3"}:
                    break
                text = sibling.get_text("\n", strip=True)
                if text:
                    sibling_text.append(text)
            if sibling_text:
                sections.append(f"{label}\n" + "\n".join(sibling_text))

    if sections:
        return "\n\n".join(sections)[:4000]

    match = re.search(
        r"(requirements?|qualifications?).{0,30}\n([\s\S]{100,3000})",
        description,
        re.IGNORECASE,
    )
    if match:
        return match.group(0)[:4000]
    return ""


def _clean_text(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()
