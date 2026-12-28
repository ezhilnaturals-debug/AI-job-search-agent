import json
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from backend.app.models import Base, JobListing
from backend.app.repository import job_to_dict, upsert_jobs

def test_upsert_jobs_inserts_then_updates_by_url():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        inserted, updated = upsert_jobs(session, [
            {"title": "Python Engineer", "url": "https://example.com/job/1", "company": "Acme", "tags": ["Python"]},
            {"title": "Bad URL", "url": "javascript:alert(1)"},
        ])
        assert (inserted, updated) == (1, 0)
        inserted, updated = upsert_jobs(session, [
            {"title": "Senior Python Engineer", "url": "https://example.com/job/1", "company": "Acme Labs", "tags": ["Python", "FastAPI"]},
        ])
        assert (inserted, updated) == (0, 1)
        jobs = session.scalars(select(JobListing)).all()
        assert len(jobs) == 1
        data = job_to_dict(jobs[0])
        assert data["title"] == "Senior Python Engineer"
        assert data["company"] == "Acme Labs"
        assert data["tags"] == ["Python", "FastAPI"]
