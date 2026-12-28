"""Persistence helpers for importing public job listings."""
import json
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app.models import JobListing

def upsert_jobs(session: Session, records: list[dict]) -> tuple[int, int]:
    """Insert or update jobs by application URL; return (inserted, updated)."""
    inserted = updated = 0
    for record in records:
        url, title = record.get("url"), record.get("title")
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            continue
        if not isinstance(title, str) or not title.strip():
            continue
        job = session.scalar(select(JobListing).where(JobListing.url == url))
        if job is None:
            job = JobListing(url=url, title=title.strip())
            session.add(job)
            inserted += 1
        else:
            updated += 1
        job.title = title.strip()
        job.company = str(record.get("company") or "")[:300]
        job.location = str(record.get("location") or "")[:300]
        job.salary = str(record.get("salary") or "")[:200]
        job.posted_at = str(record.get("date") or "")[:64]
        job.description = str(record.get("description") or "")
        job.source = str(record.get("source") or "")[:100]
        tags = record.get("tags") if isinstance(record.get("tags"), list) else []
        job.tags = json.dumps([str(tag)[:100] for tag in tags])
    session.commit()
    return inserted, updated

def job_to_dict(job: JobListing) -> dict:
    try:
        tags = json.loads(job.tags or "[]")
    except (TypeError, json.JSONDecodeError):
        tags = []
    return {
        "title": job.title, "company": job.company, "location": job.location,
        "salary": job.salary, "date": job.posted_at, "description": job.description,
        "url": job.url, "source": job.source, "tags": tags if isinstance(tags, list) else [],
    }
