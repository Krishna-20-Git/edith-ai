# EDITH — Evidence-Driven Intelligence for Testing Hypotheses

Original startup validation platform. **v0.3.0 evidence-retrieval checkpoint.**

Validate ideas. Challenge assumptions. Build with confidence.

## Status
- Next.js, React, TypeScript responsive workspace and offline fictional demo.
- FastAPI local-only API, SQLite development persistence, hashed test passwords and revocable sessions.
- Project CRUD with owner checks, immutable hypothesis revisions, manual evidence notes with content hashes and hybrid candidate retrieval with exact source citations.
- Read [retrieval design and evaluation](docs/retrieval.md). No semantic model or external search yet.
- Interactive simple monthly revenue versus fixed-cost calculator (NOT Monte Carlo).
- No AI calls, web scraping, public deployment or paid resources. Local-mode production startup intentionally fails: local auth is not a production auth system. No private or genuine passwords/data should be entered in this checkpoint.
- Supabase adapter and fresh-project RLS migration implemented; hosted project setup and actual two-user smoke pending. See docs/supabase-setup.md.
- Planned: GitHub OAuth, real research/RAG, agent orchestration, Monte Carlo, experiments, deployment. See docs/status.md.

## Run locally

Requires Node.js 22+ and Python 3.12. Windows PowerShell or VS Code terminals:
1. In terminal 1: `cd apps/api`; `python -m venv .venv`; activate with `.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on Linux/macOS. Run `python -m pip install -r requirements.txt`, then `python -m uvicorn edith.main:app --host 127.0.0.1 --port 8000`.
2. In terminal 2: `cd apps/web`; `npm ci`; `npm run dev`.
3. Open http://localhost:3000. The static demo works even without API. To test persistence, click **New project**, create a local test account (example: student@example.test, test-password-123), and create a project, hypotheses and evidence notes.
4. API docs: http://127.0.0.1:8000/docs. Browser frontend defaults to http://localhost:8000/api/v1. If using a different origin update APP_ORIGIN and NEXT_PUBLIC_API_BASE_URL.

Environment: copy values from .env.example into your shell as needed (not automatically loaded by FastAPI). Defaults are development/local/no AI. Local DB data/edith.db relative to API working directory. Do not expose the API publicly, configure real secrets, or set LIVE_ENABLED=true. Local session token stored in sessionStorage and expires after eight hours.

## Test
```
cd apps/api
python -m unittest discover -s tests -v
cd ../web
npm ci
npm run typecheck
npm run build
```
Static build output is apps/web/out. Serve offline via `python -m http.server 3000 --directory apps/web/out` from repo root; the demo does not need the backend.

## Architecture
Browser Next.js static export -> FastAPI via local CORS -> SQLite dev adapter.
Target hosted architecture: Next.js (Vercel Hobby) -> FastAPI (Render Free) -> Supabase Postgres/Auth; free-only approved providers later. SQLite is only an interim development implementation. Apply only infra/002_supabase_checkpoint.sql to a new Supabase project. The cloud adapter tests use mocks; validate hosted RLS before public launch.

## Git
Local repository initialized. No GitHub remote yet. After creating an empty repository in your GitHub account and checking README, use `git remote add origin <your-repository-url>`, `git push -u origin main`. Never commit DB, .env, tokens or real customer data. No remote service is required for local development.

## Budget policy
No card, billing-enabled APIs or automatic upgrades. Live AI is disabled in configuration and blocked on startup. This version consumes zero provider calls.

## Browser smoke test (pending local execution)
Install Python playwright (`python -m pip install playwright`) and its Chromium browser (`python -m playwright install chromium`), start both local servers, then run `python apps/web/tests/smoke.py` from the repo root. It checks demo, finance, registration, project, revision, evidence, deletion, logout and mobile width. Browser launch was blocked in the development executor, so this is a prepared test, not a reported pass.

If extracting a source ZIP rather than cloning, run `git init -b main`, `git add .` and `git commit -m "feat: initialize EDITH local development checkpoint"` before adding a remote. The archive contains the code only (no test database, installed packages or API keys).

## Cloud mode (v0.2)
See [Supabase setup](docs/supabase-setup.md). Local mode remains the default; no paid service or cloud account is required to explore the demo.
