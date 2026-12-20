# Implementation ledger — 20 Dec 2026
Goal beta: 5 Jan 2027; final target: 15 Jan 2027.

| Requirement | Status |
|---|---|
| F01 project CRUD/owner isolation | Local implemented; hosted Auth/RLS pending |
| F02 hypothesis revisions | Local implemented |
| F03 evidence capture | Manual local notes; live search and full provenance pending |
| F04–F09 ingestion/retrieval/agents/reports/personas/competitors | Pending |
| F10 finance | Simple deterministic UI preview only; seeded Monte Carlo pending |
| F11–F14 experiments/exports/job controls | Pending; live disabled hard guard |
| F15 demo | Offline fictional sample workspace implemented; full workflow pending |
| F16 data controls | Project cascade deletion implemented; export/retention/account deletion pending |

## Local verification
Six backend unittest cases: health, auth, CRUD/owner checks, hypotheses/evidence isolation, persistence, and production guard. Run instructions in README.

## Next tickets
1. Add provider-neutral repository interfaces / Supabase Postgres migration with RLS and OAuth; test two users on actual Postgres.
2. Evidence source normalization, chunk creation, lexical retrieval, hash vector and evaluation fixtures.
3. Durable run/step schema, quota reservation and fake provider graph.
4. Real free provider account setup only after owner confirms quotas and no payment method.
5. Monte Carlo with seeds and browser results, real validation, full demo, deployment.

## Decisions
ADR-001: keep initial desktop/local vertical slice unblocked without cloud credentials. SQLite and password auth are explicitly temporary; local-only startup guard prevents accidental public API deployment. Static Next export gives recruiter sample independence of backend later. No paid resources or production claims.

- Frontend TypeScript check and Next.js static production build: passed on 20 Dec 2026.
- Browser smoke script created. Execution blocked because system Chromium binary was absent and browser download returned 403. Not marked passed.
- No GitHub remote authenticated; a local repo only. No hosted service provisioned.

## v0.2 cloud integration — 20 Dec 2026
- Implemented separate Supabase Auth and RLS-scoped PostgREST adapter; refuses secret keys and AI enablement.
- Fresh-project migration includes owner policies for workspaces, projects, evidence and immutable hypothesis revisions with a locked, ownership-checking RPC.
- 11 backend unit/HTTP-contract tests passed (6 local + 5 cloud-mock). Hosted two-user RLS verification is pending; the owner must create the Free project and run the migration.
- Email/password + confirmation for initial smoke; GitHub OAuth and refresh pending.
- Embedded PostgreSQL (PGlite) migration and RLS regression: passed using simulated Auth roles/identity, including cross-tenant denial and cascade deletion. Hosted Auth/PostgREST smoke still pending.
- Frontend typecheck and static build passed after cloud-mode UI changes; browser test pending.
