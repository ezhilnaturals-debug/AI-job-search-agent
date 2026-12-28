"""Collect public job listings safely into jobs.json."""
import html
import json
import logging
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

MAX_DESCRIPTION = 4000
REQUEST_TIMEOUT = 20
RETRIES = 3
OUTPUT_PATH = Path(__file__).with_name("jobs.json")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("job_collector")


def fetch(url, timeout=REQUEST_TIMEOUT, retries=RETRIES):
    """Fetch JSON with a timeout and bounded exponential-backoff retries."""
    request = urllib.request.Request(url, headers={"User-Agent": "AIJobFinder/1.0"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == retries - 1:
                raise
            delay = 2 ** attempt
            logger.warning("Request failed; retrying in %s seconds", delay)
            time.sleep(delay)


def clean_text(value):
    """Convert HTML to plain text and repair common mis-decoded characters."""
    text = str(value or "")
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    if "\u00c3" in text or "\u00e2\u0080" in text:
        try:
            text = text.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def normalize(job, source):
    """Normalize one provider record; reject missing titles and unsafe URLs."""
    if not isinstance(job, dict):
        return None
    title = clean_text(job.get("title") or job.get("position"))
    url = str(job.get("url") or job.get("apply_url") or "").strip()
    parsed = urlsplit(url)
    if not title or parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    if parsed.username or parsed.password:
        return None
    tags = job.get("tags") or []
    if not isinstance(tags, list):
        tags = []
    return {
        "title": title,
        "company": clean_text(job.get("company_name") or job.get("company")),
        "location": clean_text(job.get("candidate_required_location") or job.get("location")),
        "salary": str(job.get("salary") or job.get("salary_range") or job.get("annualSalary") or ""),
        "employment_type": clean_text(job.get("employment_type") or job.get("job_type") or ""),
        "seniority": clean_text(job.get("seniority") or job.get("job_level") or ""),
        "work_mode": clean_text(job.get("work_mode") or ("Remote" if job.get("remote") is True else "")),
        "job_id": str(job.get("job_id") or job.get("id") or ""),
        "date": str(job.get("publication_date") or job.get("pubDate") or job.get("created_at") or job.get("date") or ""),
        "description": clean_text(job.get("description") or job.get("jobDescription") or job.get("jobExcerpt"))[:MAX_DESCRIPTION],
        "url": url,
        "source": source,
        "tags": [clean_text(tag) for tag in tags if tag is not None],
    }


def collect(fetcher=fetch):
    """Collect from each source independently; fail only if all sources fail."""
    jobs, seen, successful_sources = [], set(), 0

    def add_all(items, source):
        for item in items:
            job = normalize(item, source)
            if job and job["url"] not in seen:
                seen.add(job["url"])
                jobs.append(job)

    try:
        data = fetcher("https://remotive.com/api/remote-jobs")
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise ValueError("Unexpected Remotive response schema")
        successful_sources += 1
        add_all(data["jobs"], "Remotive")
        logger.info("Remotive returned %s records", len(data["jobs"]))
    except Exception:
        logger.exception("Remotive collection failed")

    try:
        data = fetcher("https://remoteok.com/api")
        if not isinstance(data, list):
            raise ValueError("Unexpected Remote OK response schema")
        successful_sources += 1
        records = [item for item in data if isinstance(item, dict) and item.get("position")]
        add_all(records, "Remote OK")
        logger.info("Remote OK returned %s job records", len(records))
    except Exception:
        logger.exception("Remote OK collection failed")

    # Arbeitnow: public job API with international listings.
    try:
        data = fetcher("https://www.arbeitnow.com/api/job-board-api")
        records = data.get("data") if isinstance(data, dict) else None
        if not isinstance(records, list):
            raise ValueError("Unexpected Arbeitnow response schema")
        successful_sources += 1
        add_all(records, "Arbeitnow")
        logger.info("Arbeitnow returned %s records", len(records))
    except Exception:
        logger.exception("Arbeitnow collection failed")

    # Jobicy: public remote-job API. Results are remote-focused and may have
    # country/region restrictions in their location fields.
    try:
        data = fetcher("https://jobicy.com/api/v2/remote-jobs?count=50")
        records = data.get("jobs") if isinstance(data, dict) else None
        if not isinstance(records, list):
            raise ValueError("Unexpected Jobicy response schema")
        successful_sources += 1
        normalized = []
        for item in records:
            if not isinstance(item, dict):
                continue
            normalized.append({
                "title": item.get("jobTitle"),
                "company": item.get("companyName"),
                "location": item.get("jobGeo") or item.get("jobLevel"),
                "salary": item.get("annualSalary") or item.get("salary"),
                "employment_type": item.get("jobType"),
                "seniority": item.get("jobLevel"),
                "work_mode": "Remote",
                "job_id": item.get("id"),
                "date": item.get("pubDate"),
                "description": item.get("jobDescription") or item.get("jobExcerpt"),
                "url": item.get("url"),
                "tags": item.get("jobIndustry") or item.get("jobType") or [],
            })
        add_all(normalized, "Jobicy")
        logger.info("Jobicy returned %s records", len(records))
    except Exception:
        logger.exception("Jobicy collection failed")

    if successful_sources == 0:
        raise RuntimeError("All job sources failed; existing jobs.json was not changed")
    jobs.sort(key=lambda job: job["date"], reverse=True)
    return jobs


def write_feed(jobs, output_path=OUTPUT_PATH):
    """Write atomically so an interrupted run cannot corrupt the existing feed."""
    output_path = Path(output_path)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_jobs": len(jobs),
        "jobs": jobs,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=str(output_path.parent),
            prefix=output_path.name + ".", suffix=".tmp", delete=False,
        ) as file:
            temp_name = file.name
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp_name, output_path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


if __name__ == "__main__":
    try:
        collected_jobs = collect()
        write_feed(collected_jobs)
        logger.info("Saved %s jobs to %s", len(collected_jobs), OUTPUT_PATH)
    except Exception:
        logger.exception("Collection failed; previous feed was preserved")
        raise
