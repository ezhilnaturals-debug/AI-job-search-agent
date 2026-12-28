from backend.app import main
from backend.app import job_search


def test_live_search_endpoint_passes_user_filters(monkeypatch):
    captured = {}
    def fake_search(q, location, work_mode):
        captured.update(q=q, location=location, work_mode=work_mode)
        return {"total": 1, "jobs": [{"title": "Analyst"}], "provider_errors": []}
    monkeypatch.setattr(main, "run_live_search", fake_search)
    response = main.app
    from fastapi.testclient import TestClient
    result = TestClient(response).get("/api/v1/search", params={
        "q": "data analyst SQL", "location": "Chennai, India", "work_mode": "remote"
    })
    assert result.status_code == 200
    assert captured == {"q": "data analyst SQL", "location": "Chennai, India", "work_mode": "remote"}


def test_live_search_requires_a_user_query_or_location():
    from fastapi.testclient import TestClient
    result = TestClient(main.app).get("/api/v1/search")
    assert result.status_code == 400


def test_provider_results_are_deduplicated_and_partial_failures_retained(monkeypatch):
    def fake_jobicy(q, loc, fetcher):
        return [{"title": "QA", "url": "https://jobs.example/1", "source": "Jobicy"}]
    def fake_remotive(q, loc, fetcher):
        return [{"title": "QA duplicate", "url": "https://jobs.example/1?ref=x", "source": "Remotive"}]
    def fail(*args, **kwargs):
        raise OSError("provider unavailable")
    monkeypatch.setattr(job_search, "search_jobicy", fake_jobicy)
    monkeypatch.setattr(job_search, "search_remotive", fail)
    monkeypatch.setattr(job_search, "search_jooble", fail)
    monkeypatch.setattr(job_search, "search_adzuna", fail)
    result = job_search.search_jobs("QA", "India")
    assert result["total"] == 1
    assert result["jobs"][0]["source"] == "Jobicy"
    assert {x["provider"] for x in result["provider_errors"]} == {"Remotive", "Jooble", "Adzuna"}
