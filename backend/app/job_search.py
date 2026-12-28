"""Live job-provider search adapters.

Only public provider data is requested. Candidate CV text is never accepted here;
the browser sends a short search query and optional location/work-mode filters.
"""
import json
import os
import urllib.parse
import urllib.request

TIMEOUT = 12
MAX_RESULTS = 50


def _request(url, method="GET", payload=None, headers=None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url, data=body, method=method,
        headers={"User-Agent": "AIJobFinder/1.0", "Accept": "application/json",
                 **({"Content-Type": "application/json"} if body else {}),
                 **(headers or {})},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _job(title, company, location, description, url, source, salary="", date="", work_mode="", tags=None, job_type=""):
    if not title or not url or not str(url).startswith(("https://", "http://")):
        return None
    return {
        "title": str(title), "company": str(company or ""), "location": str(location or ""),
        "description": str(description or "")[:4000], "url": str(url), "source": source,
        "salary": str(salary or ""), "date": str(date or ""), "work_mode": str(work_mode or ""),
        "tags": tags if isinstance(tags, list) else [], "employment_type": str(job_type or ""),
    }


def search_jobicy(query, location, fetcher=_request):
    params = {"count": 100}
    if query:
        params["tag"] = query[:140]
    if location:
        # Jobicy accepts geo slugs, not arbitrary city names. Avoid guessing slugs.
        pass
    data = fetcher("https://jobicy.com/api/jobs?" + urllib.parse.urlencode(params))
    rows = data.get("jobs", []) if isinstance(data, dict) else []
    result = []
    for x in rows:
        item = _job(x.get("jobTitle"), x.get("companyName"), x.get("jobGeo"),
                    x.get("jobDescription") or x.get("jobExcerpt"), x.get("url"), "Jobicy",
                    x.get("annualSalary") or x.get("salary"), x.get("pubDate"), "Remote",
                    x.get("jobIndustry") if isinstance(x.get("jobIndustry"), list) else [],
                    x.get("jobType"))
        if item:
            result.append(item)
    return result


def search_remotive(query, location, fetcher=_request):
    params = {"limit": 50}
    if query:
        params["search"] = query[:120]
    data = fetcher("https://remotive.com/api/remote-jobs?" + urllib.parse.urlencode(params))
    rows = data.get("jobs", []) if isinstance(data, dict) else []
    result = []
    for x in rows:
        item = _job(x.get("title"), x.get("company_name"), x.get("candidate_required_location"),
                    x.get("description"), x.get("url"), "Remotive", x.get("salary"),
                    x.get("publication_date"), "Remote", x.get("tags"), x.get("job_type"))
        if item:
            result.append(item)
    return result


def search_jooble(query, location, fetcher=_request):
    key = os.getenv("JOOBLE_API_KEY", "").strip()
    if not key or not (query or location):
        return []
    payload = {"keywords": query or location, "location": location or "Worldwide",
               "page": "1", "ResultOnPage": "50", "companysearch": "false"}
    data = fetcher("https://in.jooble.org/api/" + urllib.parse.quote(key), "POST", payload)
    rows = data.get("jobs", []) if isinstance(data, dict) else []
    result = []
    for x in rows:
        item = _job(x.get("title"), x.get("company"), x.get("location"), x.get("snippet"),
                    x.get("link"), "Jooble", x.get("salary"), x.get("updated"), "",
                    [], x.get("type"))
        if item:
            result.append(item)
    return result


def search_adzuna(query, location, fetcher=_request):
    app_id, app_key = os.getenv("ADZUNA_APP_ID", "").strip(), os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key or not (query or location):
        return []
    params = {"app_id": app_id, "app_key": app_key, "results_per_page": 50,
              "content-type": "application/json"}
    if query:
        params["what"] = query[:120]
    if location:
        params["where"] = location[:120]
    url = "https://api.adzuna.com/v1/api/jobs/in/search/1?" + urllib.parse.urlencode(params)
    data = fetcher(url)
    rows = data.get("results", []) if isinstance(data, dict) else []
    result = []
    for x in rows:
        loc = x.get("location") or {}
        item = _job(x.get("title"), (x.get("company") or {}).get("display_name"),
                    ", ".join(loc.get("area", [])) if isinstance(loc, dict) else "",
                    x.get("description"), x.get("redirect_url"), "Adzuna",
                    " - ".join(str(x.get(k)) for k in ("salary_min", "salary_max") if x.get(k)),
                    x.get("created"), "", [], x.get("contract_type"))
        if item:
            result.append(item)
    return result


def search_jobs(query="", location="", work_mode="", fetcher=_request):
    """Query live providers independently; return partial results if one fails."""
    providers = [
        ("Jobicy", lambda: search_jobicy(query, location, fetcher)),
        ("Remotive", lambda: search_remotive(query, location, fetcher)),
        ("Jooble", lambda: search_jooble(query, location, fetcher)),
        ("Adzuna", lambda: search_adzuna(query, location, fetcher)),
    ]
    jobs, errors, seen = [], [], set()
    for name, call in providers:
        try:
            rows = call()
            for item in rows:
                key = item["url"].split("?")[0].rstrip("/")
                if key not in seen:
                    seen.add(key)
                    jobs.append(item)
        except Exception as exc:
            errors.append({"provider": name, "message": type(exc).__name__})
    if work_mode:
        needle = work_mode.casefold()
        jobs = [j for j in jobs if needle in (j["work_mode"] + " " + j["description"] + " " + j["location"]).casefold()]
    return {"total": len(jobs), "jobs": jobs[:100], "provider_errors": errors,
            "providers_configured": ["Jobicy", "Remotive"] +
                (["Jooble"] if os.getenv("JOOBLE_API_KEY") else []) +
                (["Adzuna"] if os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY") else [])}
