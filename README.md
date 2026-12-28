# AI Job Search Agent

A browser-based CV and job-matching prototype that collects public job listings and ranks them against text extracted from a candidate's CV.

> **Project status:** Stabilization and production modernization in progress. This is not yet a multi-user production service. Match scores are heuristic indicators, not hiring or interview probabilities.

## Current capabilities
- Upload a text-based PDF or TXT CV. CV text is processed in the browser.
- Extract recurring terms and phrases from the CV.
- Compare CV terms with job titles and descriptions.
- Estimate experience from CV text and allow manual correction.
- Filter listings by keyword, location, source, posting age and minimum match.
- Analyze a pasted job description.
- Collect public listings from Remotive and Remote OK into `jobs.json`.
- Refresh the job feed through GitHub Actions.

## Current architecture
```text
Browser: index.html, app.js, matcher.js
Job ingestion: fetch_jobs.py -> jobs.json
Automation: .github/workflows/daily-jobs.yml
```

The current version does not yet include a FastAPI backend, user accounts, PostgreSQL, vector search or an LLM-based matching service.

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
The collector uses timeouts and retries, isolates source failures, validates HTTP(S) application URLs, deduplicates URLs, writes atomically, and preserves the previous feed if all providers fail. Follow each provider's terms and rate limits.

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
4. Add structured CV/job extraction and semantic matching.
5. Add saved jobs, application tracking and notifications.
6. Add security, monitoring, backups and deployment automation.

See `docs/phase-1-stabilization.md` for the stabilization scope.

## License
No license is currently declared. Add an explicit license before accepting external contributions or distributing the project.

## Backend API and PostgreSQL (Phase 2–3)

Install the backend dependencies:
```bash
python -m pip install -r requirements.txt
```

Run the read-only API with the existing JSON feed:
```bash
uvicorn backend.app.main:app --reload
```
Open http://127.0.0.1:8000/docs. Without `DATABASE_URL`, the API continues to read `jobs.json`.

### Configure PostgreSQL

Set `DATABASE_URL` to a PostgreSQL connection string, for example:
```text
postgresql+psycopg://app_user:replace-this-password@localhost:5432/ai_job_search_agent
```
Do not commit real credentials. Create the database and role using your PostgreSQL administrator, then run:
```bash
alembic upgrade head
python -m backend.scripts.import_jobs
uvicorn backend.app.main:app --reload
```

The importer is safe to rerun: it upserts records by their application URL. With `DATABASE_URL` set, `GET /api/v1/jobs` reads from PostgreSQL; without it, the API falls back to `jobs.json`. This keeps local development and the current frontend workflow usable while the database is introduced. Back up the database before applying migrations in a production environment.
