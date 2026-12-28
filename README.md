# AI Job Search Agent

A browser-based CV and job-matching prototype that collects public job listings and ranks them against text extracted from a candidate's CV.

> **Project status:** Stabilization and production modernization in progress. This is not yet a multi-user production service. Match scores are heuristic indicators, not hiring or interview probabilities.

## Current capabilities
- Upload a text-based PDF or TXT CV. CV text is processed in the browser.
- Extract recurring terms and phrases from the CV.
- Compare CV terms with job titles and descriptions using transparent, conservative synonym groups for common equivalent skill wording.
- Explain matched terms and potential gaps; scores remain heuristic text-match estimates, not AI hiring predictions.
- Estimate experience from CV text and allow manual correction.
- Filter listings by keyword, location, source, posting age and minimum match.
- Analyze a pasted job description.
- Collect public listings from Remotive, Remote OK, Arbeitnow and Jobicy into `jobs.json` (provider coverage and geographic eligibility vary).
- Refresh the job feed through GitHub Actions.
- When the feed has no matching listing, provide broader searches on LinkedIn, Indeed, Google Jobs and Glassdoor instead of implying no suitable jobs exist.

## Current architecture
```text
Browser: index.html, app.js, matcher.js
Job ingestion: fetch_jobs.py -> jobs.json
Automation: .github/workflows/daily-jobs.yml
```

The current frontend is still a shared static portal: CVs are processed locally in each visitor's browser, and no candidate CV is uploaded to the server. The job feed is a limited aggregation of public provider APIs, not a complete index of all vacancies. Match scores use keyword extraction plus a small, documented synonym map; this improves wording tolerance but is not embedding-based semantic AI. True semantic ranking or third-party LLM analysis requires a separately reviewed provider, server-side secrets, privacy disclosures and candidate consent.

## Run locally
Serve the repository root with Python:
```bash
python -m http.server 8000
```
Open http://localhost:8000. PDF support loads PDF.js from a CDN; TXT upload does not require that library.

## Refresh the job feed
Python 3.10+ is recommended. The collector uses the Python standard library.
```bash
python fetch_jobs.py
```
The collector uses timeouts and retries, isolates source failures, validates HTTP(S) application URLs, deduplicates URLs, writes atomically, and preserves the previous feed if all providers fail. Follow each provider's terms and rate limits. Provider APIs can change or impose geographic restrictions; external job-board links are shown as a fallback.

## Tests
```bash
python -m unittest discover -s tests -v
node tests/matcher.test.js
```
Node.js 18+ is required for the matcher test.

## Data and privacy
- CV extraction and matching currently run in the user's browser.
- Do not commit CVs, personal data, credentials, API keys or local environment files.
- `jobs.json` contains public job listing data, not candidate profiles.
- Scanned PDFs without a text layer are not supported yet.
- Disclose external AI processing and obtain appropriate consent before sending CV data to third-party AI services.

## Production roadmap
1. Stabilize the existing frontend, matcher and job collector.
2. Add a FastAPI backend and automated API tests.
3. Introduce PostgreSQL and user-scoped data access.
4. Expand synonym-aware matching, then add consent-based embedding/LLM semantic ranking with evaluation and privacy controls.
5. Add saved jobs, application tracking and notifications.
6. Add security, monitoring, backups and deployment automation.

See `docs/phase-1-stabilization.md` for the stabilization scope.

## License
No license is currently declared. Add an explicit license before accepting external contributions or distributing the project.
