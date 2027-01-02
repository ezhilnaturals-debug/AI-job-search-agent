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
- Search live provider APIs using CV-derived terms and user-entered role, keyword and location filters through the FastAPI service.
- Query Jobicy and Remotive public remote-job APIs; optionally query India Jooble and Adzuna when the operator configures their API credentials. Add public Greenhouse and Lever postings from employer ATS boards explicitly configured by the operator.
- Include all available sources by default, with optional source filters; live provider coverage depends on each provider, its geography and its API limits.
- Show a consistent **Apply Now** action on collected job cards. For current external-provider listings, it opens the original employer/job-provider application page; genuine in-portal submission is reserved for future authorized employer/ATS integrations.

## Current architecture
```text
Browser: index.html, app.js, matcher.js
Job ingestion: fetch_jobs.py -> jobs.json
Live search: FastAPI /api/v1/search -> Jobicy, Remotive, Jooble/Adzuna (optional), configured Greenhouse/Lever boards (optional)
Automation: .github/workflows/daily-jobs.yml
```

The current frontend is still a shared static portal: CVs are processed locally in each visitor's browser, and no candidate CV is uploaded to the server. The live search endpoint receives only the short search query, location and optional work-mode filter—not the CV text. The job feed and live provider responses are not a complete index of all vacancies. The GitHub Pages frontend requires a separately deployed FastAPI service; set window.JOB_SEARCH_API_BASE in config.js to that service URL. Until configured, the UI can only use the scheduled static feed and external job-board links. Match scores use keyword extraction plus a small, documented synonym map; this improves wording tolerance but is not embedding-based semantic AI. True semantic ranking or third-party LLM analysis requires a separately reviewed provider, server-side secrets, privacy disclosures and candidate consent.

## Live search API deployment

The FastAPI service exposes GET /api/v1/search?q=...&location=...&work_mode=.... Jobicy and Remotive are queried without credentials and are remote-focused. For broader India/local listings, configure provider credentials on the API host:

- JOOBLE_API_KEY: obtain an India-specific key from https://in.jooble.org/api/about.
- ADZUNA_APP_ID and ADZUNA_APP_KEY: obtain credentials from https://developer.adzuna.com/.\n- GREENHOUSE_BOARD_TOKENS: comma-separated public Greenhouse board tokens for employers whose public boards you are authorized to index.\n- LEVER_SITE_NAMES: comma-separated public Lever site names for employers whose public postings you are authorized to index.
- CORS_ORIGINS: comma-separated allowed frontend origins, including the GitHub Pages site.

A Render Blueprint is provided in render.yaml. After deploying the API, set window.JOB_SEARCH_API_BASE in config.js to its HTTPS base URL and redeploy the static site. Do not put provider secrets in browser JavaScript or commit them to Git. Provider adapters fail independently, and partial results are returned when one provider is unavailable. Greenhouse and Lever sources are read-only public posting feeds scoped to explicitly configured employer board/site identifiers; they do not provide global discovery of every employer using those ATS platforms. Keep application-submission credentials separate and server-side. Greenhouse application submission requires an employer-issued Job Board API key and a server-side proxy; Lever's programmatic apply endpoint requires the employer's Postings API key and must handle rate limits. Do not enable candidate submission until the employer has authorized this portal, the required fields/questions are modeled per job, candidate consent is captured, and abuse controls are in place. Until then, Apply Now opens the employer's hosted application page.

## Additional job-board aggregation (JSearch)
The live search API supports an optional JSearch integration through RapidAPI. JSearch aggregates publicly discoverable postings from Google for Jobs and may return publishers such as LinkedIn, Indeed and Glassdoor. This is a third-party aggregation service, not a direct LinkedIn, Indeed, Naukri or Glassdoor API; coverage depends on the aggregator and what is indexed. Naukri and other individual boards are not guaranteed to appear.

To enable it, subscribe to the JSearch API on [RapidAPI](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch), copy the RapidAPI application key, and add it to the Render service as `JSEARCH_API_KEY`. Keep the key server-side; never put it in `config.js` or browser code. JSearch has usage quotas and may have paid tiers, so check its current plan and monitor usage before enabling it for public traffic. The API returns publisher-specific application options where available; the portal displays a separate publisher link when supplied and retains Apply Now as the application destination.

Direct public job search APIs are not generally available for LinkedIn, Naukri, Indeed or Glassdoor. Their presence through an aggregator is conditional and does not mean those boards have authorized a direct integration. Do not scrape authenticated pages or bypass access controls. Greenhouse and Lever remain limited to explicitly configured employer board/site identifiers.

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
