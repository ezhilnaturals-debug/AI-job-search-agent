import tempfile
import unittest
from pathlib import Path

import fetch_jobs


class NormalizeTests(unittest.TestCase):
    def test_html_is_cleaned(self):
        self.assertEqual(fetch_jobs.clean_text("<p>Python &amp; SQL</p><script>x</script>"), "Python & SQL")

    def test_rejects_missing_title_and_unsafe_url(self):
        self.assertIsNone(fetch_jobs.normalize({"url": "https://example.com"}, "test"))
        self.assertIsNone(fetch_jobs.normalize({"title": "Bad", "url": "javascript:alert(1)"}, "test"))

    def test_normalizes_valid_record(self):
        job = fetch_jobs.normalize({
            "title": " Engineer ", "company_name": "Example &amp; Co",
            "url": "https://example.com/job", "tags": ["Python"]
        }, "Test")
        self.assertEqual(job["title"], "Engineer")
        self.assertEqual(job["company"], "Example & Co")
        self.assertEqual(job["tags"], ["Python"])


class CollectionTests(unittest.TestCase):
    def test_deduplicates_urls_across_sources(self):
        def fake_fetch(url):
            if "remotive" in url:
                return {"jobs": [{"title": "Engineer", "url": "https://example.com/1"}]}
            return [{"position": "Engineer", "url": "https://example.com/1"},
                    {"position": "Analyst", "url": "https://example.com/2"}]
        jobs = fetch_jobs.collect(fake_fetch)
        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0]["source"], "Remotive")

    def test_one_source_can_fail(self):
        def fake_fetch(url):
            if "remotive" in url:
                raise OSError("offline")
            return [{"position": "Analyst", "url": "https://example.com/analyst"}]
        self.assertEqual(len(fetch_jobs.collect(fake_fetch)), 1)

    def test_all_sources_failing_raises(self):
        def fake_fetch(_url):
            raise OSError("offline")
        with self.assertRaises(RuntimeError):
            fetch_jobs.collect(fake_fetch)


class AtomicWriteTests(unittest.TestCase):
    def test_writes_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "jobs.json"
            fetch_jobs.write_feed([{"title": "Engineer"}], path)
            self.assertIn('"total_jobs": 1', path.read_text(encoding="utf-8"))
            self.assertEqual(list(Path(directory).glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
