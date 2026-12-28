# Phase 1 — Stabilization

## Scope
Stabilize the current static application and collector before introducing a backend or changing the matching model.

## Existing files
| File | Action | Reason |
|---|---|---|
| `index.html` | Remove disconnected preset controls and duplicate ID | Avoid misleading, nonfunctional controls |
| `app.js` | Bound CV processing and validate feed schema/records | Handle malformed and oversized input safely |
| `matcher.js` | Preserve as baseline | Retain a benchmark for later matching improvements |
| `fetch_jobs.py` | Add retries, URL validation, isolated source failures and atomic writes | Avoid corrupting the feed |
| `jobs.json` | Keep as generated feed | No database migration has happened yet |
| `README.md` | Document real behavior and setup | Reproducible development |

## New files
- `tests/test_fetch_jobs.py`: collector and normalization regression tests.
- `tests/matcher.test.js`: deterministic matcher regression tests.
- `.github/workflows/ci.yml`: tests on pushes and pull requests.
- `.gitignore`: excludes local environments, caches and secrets.

## Not in this phase
No backend, database, LLM, embeddings or deletion of the existing job feed. The matching formula remains unchanged.

## Acceptance criteria
1. Invalid and oversized CV uploads fail with a readable message.
2. Job feed and listing fields are validated before rendering.
3. One unavailable source does not block the other.
4. Total source failure leaves the prior feed untouched.
5. Feed writes are atomic.
6. Python and JavaScript tests pass in CI.
7. The static application remains usable.
