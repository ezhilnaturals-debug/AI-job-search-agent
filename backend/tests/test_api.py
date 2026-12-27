import json

from fastapi.testclient import TestClient

from backend.app import main


client = TestClient(main.app)


def test_health_endpoint():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_jobs_filters_and_paginates(tmp_path, monkeypatch):
    feed = {
        "updated_at": "2026-12-27T00:00:00Z",
        "jobs": [
            {
                "title": "Python Engineer", "company": "Acme", "location": "Chennai",
                "url": "https://example.com/1", "source": "Remotive",
                "description": "Build APIs", "tags": ["Python"], "date": "2026-12-26"
            },
            {
                "title": "Product Designer", "company": "Beta", "location": "Remote",
                "url": "https://example.com/2", "source": "Remote OK",
                "description": "Design products", "tags": ["Figma"], "date": "2026-12-25"
            },
        ],
    }
    feed_path = tmp_path / "jobs.json"
    feed_path.write_text(json.dumps(feed), encoding="utf-8")
    monkeypatch.setattr(main, "JOBS_FILE", feed_path)

    response = client.get("/api/v1/jobs", params={"location": "chennai", "page_size": 1})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["jobs"][0]["title"] == "Python Engineer"


def test_invalid_feed_returns_service_unavailable(tmp_path, monkeypatch):
    feed_path = tmp_path / "jobs.json"
    feed_path.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(main, "JOBS_FILE", feed_path)

    response = client.get("/api/v1/jobs")
    assert response.status_code == 503
