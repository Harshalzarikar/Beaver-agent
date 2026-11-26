# Beaver Agent (sales-agent) — Path to 100% Complete

> Status: P0–P2 code and docs are in place. `pytest`, flake8, black, mypy, and
> the frontend lint/build pass locally. A recorded demo and a live `docker compose up`
> on a machine with model API keys are still open.

## Definition of Done (100%)

- [x] P0 and P1 tasks are all checked.
- [x] `pytest` is green locally (46 passed). Re-run on a clean clone after `pip install -r requirements.txt`.
- [x] Auth claims match the code: API key (`X-API-Key`), no signup/JWT.
- [x] README claims that were not implemented (Supabase, Stripe, Gmail, Llama 3) are removed.
- [ ] `docker compose up --build` — compose file validates; a full image build was not run here.
- [x] CI runs lint, tests, pip-audit, frontend build, and Docker build. The echo deploy job is gone.
- [ ] A 2-minute demo is recorded: email in → classify → research → draft → verify.

## Current snapshot

| Area | State |
|---|---|
| LangGraph pipeline (5 nodes) | Real |
| Writer↔Verifier reflection loop + guards | Real |
| Structured router, Tavily research | Real |
| SQLite persistence, SSE API, rate limit | Real |
| Frontend ↔ backend wiring | Real for process/history |
| Frontend auth | API key stored in this browser |
| Supabase / Stripe / Gmail | Removed from code and docs |
| Tests | Green locally (46 passed) |
| CI/CD | Lint, tests, pip-audit, frontend build, Docker build |
| Models | Gemini primary, Groq fallback |

---

## P0 — Make it green and honest (do first)

- [x] **Fix `tests/test_db.py`.** It calls `db._connect()` / `_use_uri`; the class only
  has `_connect_sqlite()` / `_connect_pg()`. Files: `tests/test_db.py:29-48`,
  `src/utils/db.py:26`. Acceptance: all DB tests pass.

- [x] **Fix API tests (401).** `verify_saas_auth` raises when `api_key` is unset and
  `debug=False`. Patch `settings.debug`/`settings.api_key` in fixtures, or set a test
  `.env`. Files: `tests/conftest.py:8`, `main.py:71`. Acceptance: `pytest` green.

- [x] **Decide on authentication and be consistent.** Option B.
  - Option A (recommended for interview): replace the mock with real
    `@supabase/supabase-js` in `frontend/src/contexts/AuthContext.jsx:3`; read
    Supabase config through Pydantic `settings`, not `os.getenv`
    (`src/middleware/auth.py:16`); support the JWT algorithm/JWKS Supabase actually uses.
  - Option B: delete Supabase/Stripe/OAuth claims from README + landing/pricing UI and
    present the project honestly as "API-key protected backend".
  Acceptance: no `demo-token` path remains, or claims are gone.

- [x] **Remove or implement unimplemented claims.** Deleted.
  - Stripe: env vars + README only, zero code → implement checkout/webhook or delete.
  - Gmail polling: `src/utils/poller.py:47` is never started, no OAuth `/callback`
    route → wire it or delete.
  - Supabase-as-DB: `src/utils/db.py` only supports SQLite/Postgres → delete claim.
  - `/process` response: README shows JSON but endpoint is SSE (`main.py:219`) → fix docs.

- [x] **Fix resume↔code mismatches** Docs now say Gemini / Groq. A personal resume file is not in this repo. (highest interview risk):
  - "Llama 3" → code is Gemini primary / Groq fallback.
  - "Map-Reduce summarization for 50+ page PDFs" → feature does not exist.
  - "AWS EC2 deploy" → repo uses Render; CI deploy is an `echo` no-op.
  Update resume OR implement, before sending applications.

## P1 — Data correctness & robustness

- [x] **Persist `time_ms`.** It is never passed to `db.save_record`
  (`main.py:200`), so latency is always 0. Expose it in `HistoryRecord`
  (`main.py:112`). Acceptance: dashboard shows real latency.

- [x] **Build the trace cumulatively.** `final_state.update(state_update)` overwrites
  `messages` per node, so the SSE trace only has the last step. Files: `main.py:184`.

- [x] **Apply PII redaction to every LLM call.** Only the router redacts today.
  Wrap `initial_email` in Writer/Researcher/Support. Files: `src/agents/router.py:30`,
  `src/agents/writer.py:45`, `src/agents/researcher.py:33`, `src/agents/support.py:29`.

- [x] **Fix model fallback order.** `get_llm` builds Gemini before Groq, so a missing
  Google key fails before fallback. Files: `src/core/factory.py:34`. Acceptance:
  Groq-only config runs.

- [x] **Add try/except around LLM calls** in researcher/writer/verifier/support so a
  provider error returns a clean SSE error, not a stack crash.
  Files: `src/agents/*.py`.

- [x] **Close SQLite connections.** DB calls from the API run in a worker thread. `with self._connect_sqlite()` commits but never
  closes; also blocks the event loop. Files: `src/utils/db.py:29`.

- [x] **Fix Docker/layout issues:**
  - Add `.dockerignore` (currently `.git`, `node_modules`, `.env` get copied).
  - Seed `beaver.db`/`token.json` before compose or fix bind mounts
    (`docker-compose.yml:18`).
  - Healthcheck port must follow `${PORT}` (`Dockerfile:50`).
  - Frontend must reach backend: set `VITE_API_URL` at build time or call `/api`
    (`frontend/src/services/api.js:5`, `frontend/nginx.conf:20`).

- [x] **Add a LangGraph checkpointer** Not added. `thread_id` is documented as a correlation id, not memory. if `thread_id` multi-turn memory is claimed
  (`src/core/graph.py:100`). Otherwise remove "multi-turn tracking" from docs.

- [x] **Pin dependencies.** Pinned to the versions this suite ran against. `requirements.txt` is range-pinned but README says pinned;
  `langchain_tavily` import is version-sensitive (`src/core/factory.py:8`).

## P2 — Product polish, tests, CI

- [x] Replace mock dashboard data (`Math.random()` at
  `frontend/src/pages/DashboardPage.jsx:21`) with `/usage`.
- [x] Make Settings save real (currently an 800ms timeout + fake AES-256 claim,
  `frontend/src/pages/SettingsPage.jsx:51`).
- [x] Fix `app.py` legacy client to send auth (or remove it) `app.py:55`.
- [x] Fix `.devcontainer/devcontainer.json` (references missing `src/simple_ui.py`).
- [x] Add `LICENSE` (README links it; file missing).
- [x] Expand CI: add frontend job, `pip-audit`, real deploy or remove deploy stage
  (`.github/workflows/ci.yml`).
- [x] Add tests for redactor, factory/fallback, API-key auth, rate limiting, `/usage`.
- [x] Add an integration test that runs the compiled graph with stubbed LLM calls.
- [x] Remove stray Redis service from CI (app doesn't use Redis).

---

## How to verify

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -q                      # must be 100% green
uvicorn main:app --port 8000   # or: python main.py
# frontend
cd frontend && yarn install && yarn dev
```

## Effort estimate

| Block | Estimate |
|---|---|
| P0 green tests + honest auth | 1.5–2 days |
| P1 data/robustness/docker | 1.5–2 days |
| P2 polish/CI/tests | 1–1.5 days |
| **Total** | **~4–5.5 days** |
