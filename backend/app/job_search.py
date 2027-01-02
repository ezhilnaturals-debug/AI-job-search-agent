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




def search_jsearch(query, location, fetcher=_request):
    """Search the JSearch Google-for-Jobs aggregator (includes third-party publishers)."""
    key = os.getenv("JSEARCH_API_KEY", "").strip()
    if not key or not (query or location):
        return []
    search_query = " ".join(part for part in (query, location) if part).strip()
    params = {"query": search_query, "page": "1", "num_pages": "1"}
    url = "https://jsearch.p.rapidapi.com/search-v2?" + urllib.parse.urlencode(params)
    data = fetcher(url, headers={
        "X-RapidAPI-Key": key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    })
    if not isinstance(data, dict) or data.get("status") != "OK":
        raise ValueError("JSearch returned an unsuccessful response")
    payload = data.get("data") or {}
    rows = payload.get("jobs", []) if isinstance(payload, dict) else payload
    result = []
    for x in (rows if isinstance(rows, list) else []):
        publisher = str(x.get("job_publisher") or "JSearch")
        apply_url = x.get("job_apply_link") or ""
        portal_url = ""
        options = x.get("apply_options") or []
        if isinstance(options, list):
            match = next((o for o in options if isinstance(o, dict) and
                          str(o.get("publisher", "")).casefold() == publisher.casefold() and
                          str(o.get("apply_link", "")).startswith(("https://", "http://"))), None)
            if match:
                portal_url = match.get("apply_link", "")
        if not portal_url:
            portal_url = x.get("job_google_link") or apply_url
        city_parts = [x.get("job_city"), x.get("job_state"), x.get("job_country")]
        location_text = ", ".join(str(part) for part in city_parts if part) or ("Remote" if x.get("job_is_remote") else "")
        salary = x.get("job_salary") or ""
        if not salary and (x.get("job_min_salary") or x.get("job_max_salary")):
            salary = " - ".join(str(x.get(k)) for k in ("job_min_salary", "job_max_salary") if x.get(k))
            if x.get("job_salary_period"):
                salary += " / " + str(x.get("job_salary_period"))
        item = _job(x.get("job_title"), x.get("employer_name"), location_text,
                    x.get("job_description"), apply_url or portal_url, publisher,
                    salary, x.get("job_posted_at_datetime_utc") or x.get("job_posted_at"),
                    "Remote" if x.get("job_is_remote") else "",
                    [], x.get("job_employment_type"))
        if item:
            item["portal_url"] = portal_url
            result.append(item)
    return result

def _configured_names(env_name):
    """Read comma-separated, operator-authorized ATS board/site identifiers."""
    return [value.strip() for value in os.getenv(env_name, "").split(",")
            if value.strip() and len(value.strip()) <= 120]


def search_greenhouse(query, location, fetcher=_request):
    """Search public jobs from explicitly configured Greenhouse job boards."""
    result = []
    for board in _configured_names("GREENHOUSE_BOARD_TOKENS")[:20]:
        url = "https://boards-api.greenhouse.io/v1/boards/" + urllib.parse.quote(board, safe="") + "/jobs?content=true"
        data = fetcher(url)
        rows = data.get("jobs", []) if isinstance(data, dict) else []
        for x in rows:
            loc = x.get("location") or {}
            location_text = loc.get("name", "") if isinstance(loc, dict) else str(loc)
            employment = x.get("employment_type") or {}
            item = _job(x.get("title"), board, location_text, x.get("content") or "",
                        x.get("absolute_url"), "Greenhouse", "", x.get("updated_at") or x.get("first_published"),
                        "", [], employment.get("name", "") if isinstance(employment, dict) else "")
            if item:
                result.append(item)
    return result


def search_lever(query, location, fetcher=_request):
    """Search public jobs from explicitly configured Lever posting sites."""
    result = []
    for site in _configured_names("LEVER_SITE_NAMES")[:20]:
        url = "https://api.lever.co/v0/postings/" + urllib.parse.quote(site, safe="") + "?mode=json"
        rows = fetcher(url)
        if not isinstance(rows, list):
            continue
        for x in rows:
            categories = x.get("categories") or {}
            loc = categories.get("location", "") if isinstance(categories, dict) else ""
            description = x.get("descriptionPlain") or x.get("description") or ""
            created = x.get("createdAt")
            if isinstance(created, (int, float)):
                from datetime import datetime, timezone
                created = datetime.fromtimestamp(created / 1000, tz=timezone.utc).isoformat()
            item = _job(x.get("text"), site, loc, description,
                        x.get("hostedUrl") or x.get("applyUrl"), "Lever", "", created, "",
                        [], categories.get("commitment", "") if isinstance(categories, dict) else "")
            if item:
                result.append(item)
    return result


def _matches_query(item, query, location):
    haystack = " ".join((item.get("title", ""), item.get("company", ""),
                         item.get("description", ""), item.get("location", ""),
                         " ".join(item.get("tags", [])))).casefold()
    terms = [term.casefold() for term in (query, location) if term]
    return all(term in haystack for term in terms)


def search_jobs(query="", location="", work_mode="", fetcher=_request):
    """Query live providers independently; return partial results if one fails."""
    providers = [
        ("Jobicy", lambda: search_jobicy(query, location, fetcher)),
        ("Remotive", lambda: search_remotive(query, location, fetcher)),
        ("JSearch", lambda: search_jsearch(query, location, fetcher)),
        ("Jooble", lambda: search_jooble(query, location, fetcher)),
        ("Adzuna", lambda: search_adzuna(query, location, fetcher)),
        ("Greenhouse", lambda: search_greenhouse(query, location, fetcher)),
        ("Lever", lambda: search_lever(query, location, fetcher)),
    ]
    jobs, errors, seen = [], [], set()
    for name, call in providers:
        try:
            rows = call()
            if name in ("Greenhouse", "Lever"):
                rows = [item for item in rows if _matches_query(item, query, location)]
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
                (["JSearch"] if os.getenv("JSEARCH_API_KEY") else []) +
                (["Jooble"] if os.getenv("JOOBLE_API_KEY") else []) +
                (["Adzuna"] if os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY") else []) +
                (["Greenhouse"] if _configured_names("GREENHOUSE_BOARD_TOKENS") else []) +
                (["Lever"] if _configured_names("LEVER_SITE_NAMES") else [])}
