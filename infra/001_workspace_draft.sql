-- DRAFT for Supabase. Not applied/tested in v0.1. Verify RLS with actual JWTs.
begin;
create table public.workspaces (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 name text not null check(length(name) between 1 and 100)
);
create table public.projects (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null references public.workspaces(id) on delete cascade,
 title text not null check (length(title) between 1 and 120),
 idea text not null check (length(idea) between 1 and 8000),
 segment text not null default '',
 geography text not null default '',
 updated_at timestamptz not null default now(),
 unique(workspace_id,id)
);
create index projects_workspace_updated on public.projects(workspace_id,updated_at desc);
alter table public.workspaces enable row level security;
alter table public.projects enable row level security;
create policy workspace_owner on public.workspaces for all to authenticated
 using(owner_id=auth.uid()) with check(owner_id=auth.uid());
create policy project_owner on public.projects for all to authenticated
 using(exists(select 1 from public.workspaces w where w.id=projects.workspace_id and w.owner_id=auth.uid()))
 with check(exists(select 1 from public.workspaces w where w.id=projects.workspace_id and w.owner_id=auth.uid()));
commit;
