"""FastAPI application for the AI Job Search Agent.

This first API slice deliberately serves the existing generated job feed. It
does not accept CV uploads or persist candidate data.
"""
import json
import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

PROJECT_ROOT = Path(__file__).resolve().parents[2]
JOBS_FILE = Path(os.getenv("JOBS_FILE", str(PROJECT_ROOT / "jobs.json")))

app = FastAPI(
    title="AI Job Search Agent API",
    description="Read-only API for public job listings. CV matching remains in the browser for now.",
    version="0.1.0",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


class Job(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str
    company: str = ""
    location: str = ""
    salary: str = ""
    date: str = ""
    description: str = ""
    url: str
    source: str = ""
    tags: list[str] = Field(default_factory=list)


class JobPage(BaseModel):
    total: int
    page: int
    page_size: int
    updated_at: Optional[str] = None
    jobs: list[Job]


def read_database() -> tuple[list[Job], Optional[str]]:
    """Read persisted jobs when DATABASE_URL is configured."""
    from sqlalchemy import select
    from backend.app.db import get_session_factory
    from backend.app.models import JobListing
    from backend.app.repository import job_to_dict

    factory = get_session_factory()
    if factory is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        with factory() as session:
            records = session.scalars(select(JobListing)).all()
            return [Job.model_validate(job_to_dict(record)) for record in records], None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Job database is unavailable") from exc


def read_feed() -> tuple[list[Job], Optional[str]]:
    """Load and validate the generated feed; report service errors clearly."""
    try:
        payload = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Job feed is not available yet") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Job feed could not be read") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise HTTPException(status_code=503, detail="Job feed has an invalid format")

    jobs = []
    for item in payload["jobs"]:
        if not isinstance(item, dict):
            continue
        try:
            jobs.append(Job.model_validate(item))
        except Exception:
            continue
    updated_at = payload.get("updated_at")
    return jobs, updated_at if isinstance(updated_at, str) else None


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "ai-job-search-agent-api"}


@app.get("/api/v1/jobs", response_model=JobPage)
def list_jobs(
    q: Optional[str] = Query(default=None, max_length=120),
    location: Optional[str] = Query(default=None, max_length=120),
    source: Optional[str] = Query(default=None, max_length=80),
    sort: str = Query(default="newest", pattern="^(newest|title)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    jobs, updated_at = read_database() if os.getenv("DATABASE_URL") else read_feed()
    if q:
        needle = q.casefold()
        jobs = [
            job for job in jobs
            if needle in " ".join((job.title, job.company, job.description, " ".join(job.tags))).casefold()
        ]
    if location:
        needle = location.casefold()
        jobs = [job for job in jobs if needle in job.location.casefold()]
    if source:
        needle = source.casefold()
        jobs = [job for job in jobs if needle == job.source.casefold()]

    if sort == "title":
        jobs.sort(key=lambda job: job.title.casefold())
    else:
        jobs.sort(key=lambda job: job.date or "", reverse=True)

    total = len(jobs)
    start = (page - 1) * page_size
    return JobPage(
        total=total,
        page=page,
        page_size=page_size,
        updated_at=updated_at,
        jobs=jobs[start:start + page_size],
    )
