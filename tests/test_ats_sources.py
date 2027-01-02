import os
import unittest
from unittest.mock import patch

from backend.app.job_search import search_greenhouse, search_jsearch, search_lever, search_jobs


class AtsSourceTests(unittest.TestCase):
    def test_jsearch_maps_publisher_and_portal_apply_links(self):
        payload = {"status": "OK", "data": {"jobs": [{
            "job_title": "Software Engineer", "employer_name": "Example Ltd",
            "job_city": "Chennai", "job_state": "Tamil Nadu", "job_country": "India",
            "job_description": "Python backend role", "job_apply_link": "https://company.example/apply/1",
            "job_google_link": "https://www.google.com/search?q=example+job",
            "job_publisher": "LinkedIn",
            "apply_options": [{"publisher": "LinkedIn", "apply_link": "https://www.linkedin.com/jobs/view/123"}],
            "job_posted_at_datetime_utc": "2027-01-01T10:00:00Z", "job_is_remote": False
        }]}}
        def fetcher(url, headers=None):
            self.assertIn("/search-v2?", url)
            self.assertEqual(headers["X-RapidAPI-Host"], "jsearch.p.rapidapi.com")
            return payload
        with patch.dict(os.environ, {"JSEARCH_API_KEY": "test-key"}):
            jobs = search_jsearch("Software Engineer", "Chennai, India", fetcher)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["source"], "LinkedIn")
        self.assertEqual(jobs[0]["portal_url"], "https://www.linkedin.com/jobs/view/123")
        self.assertEqual(jobs[0]["url"], "https://company.example/apply/1")

    def test_jsearch_is_disabled_without_api_key(self):
        with patch.dict(os.environ, {"JSEARCH_API_KEY": ""}):
            self.assertEqual(search_jsearch("engineer", "India", lambda *a, **k: self.fail()), [])

    def test_greenhouse_maps_configured_public_board_jobs(self):
        payload = {"jobs": [{
            "id": 42, "title": "Python Engineer", "absolute_url": "https://boards.greenhouse.io/acme/jobs/42",
            "location": {"name": "Chennai, India"}, "content": "Build Python services",
            "updated_at": "2026-12-28T10:00:00Z"
        }]}
        def fetcher(url):
            self.assertIn("/boards/acme/jobs?content=true", url)
            return payload
        with patch.dict(os.environ, {"GREENHOUSE_BOARD_TOKENS": "acme"}):
            jobs = search_greenhouse("Python", "Chennai", fetcher)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["source"], "Greenhouse")
        self.assertEqual(jobs[0]["location"], "Chennai, India")
        self.assertEqual(jobs[0]["url"], "https://boards.greenhouse.io/acme/jobs/42")

    def test_lever_maps_public_postings(self):
        payload = [{
            "text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/acme/abc",
            "descriptionPlain": "SQL and Python", "createdAt": 1798452000000,
            "categories": {"location": "India", "commitment": "Full-time"}
        }]
        def fetcher(url):
            self.assertIn("/postings/acme?mode=json", url)
            return payload
        with patch.dict(os.environ, {"LEVER_SITE_NAMES": "acme"}):
            jobs = search_lever("Data Analyst", "India", fetcher)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["source"], "Lever")
        self.assertEqual(jobs[0]["employment_type"], "Full-time")
        self.assertTrue(jobs[0]["date"])

    def test_unconfigured_ats_sources_make_no_requests(self):
        with patch.dict(os.environ, {"GREENHOUSE_BOARD_TOKENS": "", "LEVER_SITE_NAMES": ""}):
            self.assertEqual(search_greenhouse("", "", lambda url: self.fail(url)), [])
            self.assertEqual(search_lever("", "", lambda url: self.fail(url)), [])

    def test_ats_sources_are_reported_as_configured(self):
        def fetcher(url):
            if "greenhouse" in url:
                return {"jobs": []}
            if "lever" in url:
                return []
            raise AssertionError(url)
        with patch.dict(os.environ, {
            "GREENHOUSE_BOARD_TOKENS": "acme",
            "LEVER_SITE_NAMES": "acme",
            "JOOBLE_API_KEY": "",
            "ADZUNA_APP_ID": "",
            "ADZUNA_APP_KEY": ""
        }):
            result = search_jobs("engineer", "India", fetcher=fetcher)
        self.assertIn("Greenhouse", result["providers_configured"])
        self.assertIn("Lever", result["providers_configured"])


if __name__ == "__main__":
    unittest.main()
