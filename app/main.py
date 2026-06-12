"""Cover Letter AI — compare resumes to job listings and generate tailored cover letters."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routes.api import router as api_router
from app.routes.email_webhook import router as email_router
from app.routes.sms_webhook import router as sms_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    yield


app = FastAPI(
    title="Cover Letter AI",
    description="AI agent that compares your resume to a job listing and generates a tailored cover letter as Word and PDF.",
    version="1.0.0",
    lifespan=lifespan,
)

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")

app.include_router(api_router)
app.include_router(email_router)
app.include_router(sms_router)


@app.get("/", response_class=HTMLResponse)
async def home():
    index = static_dir / "index.html"
    return HTMLResponse(index.read_text(encoding="utf-8"))
