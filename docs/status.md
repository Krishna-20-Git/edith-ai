# Implementation ledger — 20 Dec 2026
Goal beta: 5 Jan 2027; final target: 15 Jan 2027.

| Requirement | Status |
|---|---|
| F01 project CRUD/owner isolation | Local implemented; hosted RLS verified with rolled-back identities; actual sign-in pending |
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
1. Finish hosted Auth signup/sign-in and GitHub OAuth; configure token refresh. Supabase RLS is verified using rolled-back database identities.
2. Evidence source normalization, chunk creation, lexical retrieval, hash vector and evaluation fixtures.
3. Durable run/step schema, quota reservation and fake provider graph.
4. Real free provider account setup only after owner confirms quotas and no payment method.
5. Monte Carlo with seeds and browser results, real validation, full demo, deployment.

## Decisions
ADR-001: keep initial desktop/local vertical slice unblocked without cloud credentials. SQLite and password auth are explicitly temporary; local-only startup guard prevents accidental public API deployment. Static Next export gives recruiter sample independence of backend later. No paid resources or production claims.

- Frontend TypeScript check and Next.js static production build: passed on 20 Dec 2026.
- Browser smoke script created. Execution blocked because system Chromium binary was absent and browser download returned 403. Not marked passed.
- GitHub remote published; Supabase project provisioned. Public web/backend hosting pending.

## v0.2 cloud integration — 20 Dec 2026
- Implemented separate Supabase Auth and RLS-scoped PostgREST adapter; refuses secret keys and AI enablement.
- Fresh-project migration includes owner policies for workspaces, projects, evidence and immutable hypothesis revisions with a locked, ownership-checking RPC.
- 11 backend unit/HTTP-contract tests passed (6 local + 5 cloud-mock). The owner created the project and applied the migration; see hosted database verification below.
- Email/password + confirmation for initial smoke; GitHub OAuth and refresh pending.
- Embedded PostgreSQL (PGlite) migration and RLS regression: passed using simulated Auth roles/identity, including cross-tenant denial and cascade deletion. Actual hosted user sign-in and token lifecycle smoke still pending.
- Frontend typecheck and static build passed after cloud-mode UI changes; browser test pending.

## Hosted database verification — 20 Dec 2026
- Project reported ACTIVE_HEALTHY; PostgreSQL 17; four EDITH tables present with RLS enabled.
- Real hosted PostgreSQL rollback-only regression passed: owner create/read/delete, cross-owner reads and writes denied, immutable hypothesis versions, stale revision rejection, cascade deletion. No users or rows persisted. JWT identity claims simulated at database level, not a live sign-in test.
- Anonymous Data API checks denied access to all four tables; backend Auth health passed.
- Supabase security advisor: one warning for the authenticated-callable SECURITY DEFINER hypothesis RPC. Intentional constrained write boundary; anonymous EXECUTE revoked, empty search_path, explicit owner check and lock validated. Review narrowing privileged code before public beta. No claim of a full security audit.
- Next: evidence normalization/retrieval and competitor intelligence; real Auth session and OAuth smoke remain release gates.

## v0.3 evidence retrieval — 20 Dec 2026
- Owner-scoped manual note search implemented in local and Supabase adapters. Exact quote offsets, source hashes, deterministic citation IDs; BM25 + signed hash vectors + RRF. No network fetching or AI calls. No DB changes required.
- 16 backend tests passed (including cross-owner retrieval and cloud transport mock). 30-question synthetic evaluation: 12 sources, 12 chunks; Recall@5 and MRR@10 = 1.0 on 20 answerable questions for all three ranking modes. Only 7/10 unanswerables abstained; candidates on other 3 not factual answers. Tiny labeled smoke corpus, not a real-world performance claim.
- Evidence UI search and precomputed offline demo examples implemented; frontend build/typecheck verified; browser smoke still pending.
- Scope revision in docs/adr-002-beta-scope.md. Next: seeded Monte Carlo; live web search only after free-tier quota/account gate and explicit public/redacted confirmation.
