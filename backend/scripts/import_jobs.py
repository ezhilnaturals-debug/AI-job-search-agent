"""Import jobs.json into the configured database."""
import json
import os
from pathlib import Path
from backend.app.db import get_session_factory
from backend.app.repository import upsert_jobs

PROJECT_ROOT = Path(__file__).resolve().parents[2]

def main() -> None:
    if not os.getenv("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL before importing jobs.")
    feed_path = Path(os.getenv("JOBS_FILE", str(PROJECT_ROOT / "jobs.json")))
    payload = json.loads(feed_path.read_text(encoding="utf-8"))
    records = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(records, list):
        raise SystemExit("Job feed must contain a jobs array.")
    factory = get_session_factory()
    if factory is None:
        raise SystemExit("Could not create a database session.")
    with factory() as session:
        inserted, updated = upsert_jobs(session, records)
    print(f"Job import complete: {inserted} inserted, {updated} updated.")

if __name__ == "__main__":
    main()
