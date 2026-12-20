# EDITH v0.2 — hosted persistence setup

## Prerequisites (owner action only)
1. Open https://supabase.com/dashboard/new and create a project on the Free plan. Name: edith-ai. Choose a nearby available region; choose and save the database password privately. No card, paid compute or paid add-ons.
2. In SQL Editor, run the complete contents of `infra/002_supabase_checkpoint.sql` against a **fresh** project. Do not also run 001_workspace_draft.sql. If the project has existing EDITH tables, stop and inspect before applying anything. The migration is atomic rather than silently destructive.
3. Auth > URL Configuration: set Site URL to http://localhost:3000 for this first local smoke test, and add http://localhost:3000 to Redirect URLs. Later set exact deployed HTTPS origin and leave only desired redirects.
4. Enable Email/password authentication and keep email confirmation enabled. Supabase built-in email delivery may be limited to eligible recipients and strict rate limits on Free projects. For first smoke use an eligible account; configure GitHub OAuth before wider beta (requires a GitHub OAuth app and callback URL). Do not disable confirmation to bypass delivery.
5. Obtain the Project URL (https://<project-ref>.supabase.co) and **publishable** key (sb_publishable_...). Legacy anon JWT also supported. Both are public client credentials, but don't share the database password, secret/service-role key, OAuth client secret, or personal tokens. Our API refuses a service-role key.

## Local integration test

API terminal (PowerShell, after installing requirements):
```powershell
$env:EDITH_STORAGE = "supabase"
$env:SUPABASE_URL = "https://YOUR_PROJECT_REF.supabase.co"
$env:SUPABASE_PUBLISHABLE_KEY = "YOUR_PUBLIC_PUBLISHABLE_KEY"
$env:APP_ORIGIN = "http://localhost:3000"
$env:LIVE_ENABLED = "false"
python -m uvicorn edith.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal:
```powershell
$env:NEXT_PUBLIC_EDITH_STORAGE = "supabase"
npm run dev
```

The API stores no cloud password and never sends the secret/service-role key to PostgREST. Every tenant request uses the signed-in user's JWT plus the project's publishable key. Auth user lookup verifies identity and email confirmation. Cloud session currently uses an access token only (re-login on expiry), with sessionStorage. Automatic refresh, PKCE GitHub OAuth and public hosting are future tickets. Local credentials remain test-only and do not migrate.

## Smoke checklist before hosting
- Check /api/v1/health/live returns mode supabase, live_enabled false.
- Register eligible test account A, confirm email, sign in; create project with hypothesis and note. Revise hypothesis. Delete later.
- Use account B; list projects must not include A; accessing A's UUID must give 404; attempt child access, revision and deletion must fail; try direct PostgREST with B's JWT too.
- Verify anonymous access fails, direct hypothesis update/insert denied, immutable previous versions retained.
- Confirm project deletion cascades; browser shows proper expiry/logout and offline fixture still works.
- Verify free plan and project usage; no provider billing enabled.

## Deployment safety
API requires EDITH_STORAGE=supabase and APP_ENV=production (HTTPS APP_ORIGIN) for a hosted test. All live AI calls remain blocked. Set NEXT_PUBLIC_EDITH_STORAGE=supabase for the UI. Do not deploy publicly until two-user hosted smoke passes. Supabase OAuth and token refresh remain pending. Test account names, emails and credentials must never enter GitHub or logs.

Migration has not been executed against the owner's hosted project; HTTP adapter tests use mock responses. Run the hosted smoke checklist before making any security or deployment claims.

## Embedded PostgreSQL security regression
Run `cd infra/tests`, `npm ci`, `node test_rls.mjs`. PGlite runs the actual migration using simulated Supabase auth roles and user identity. The test passed for two-user isolation, anonymous denial, denied direct hypothesis writes, stale revision rejection and cascade deletion. It does NOT verify actual Supabase hosted JWT or Auth configuration. Reference: https://supabase.com/docs/guides/database/postgres/row-level-security and https://supabase.com/docs/guides/auth/auth-smtp.
