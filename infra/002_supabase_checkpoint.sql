-- Fresh Supabase project only. Do NOT run alongside 001_workspace_draft.sql.
-- Execute once as the project owner in the SQL editor. Entire migration atomic.
begin;
create table public.workspaces (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null unique references auth.users(id) on delete cascade,
 name text not null check (char_length(name) between 1 and 100),
 created_at timestamptz not null default now()
);
create table public.projects (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null references public.workspaces(id) on delete cascade,
 title text not null check (char_length(btrim(title)) between 1 and 120),
 idea text not null check (char_length(btrim(idea)) between 1 and 8000),
 segment text not null default '' check(char_length(segment)<=300),
 geography text not null default '' check(char_length(geography)<=150),
 updated_at timestamptz not null default now()
);
create index projects_workspace_updated on public.projects(workspace_id,updated_at desc);
create table public.hypotheses (
 id uuid primary key default gen_random_uuid(),
 project_id uuid not null references public.projects(id) on delete cascade,
 logical_key uuid not null,
 version int not null check(version>0),
 statement text not null check(char_length(btrim(statement)) between 1 and 1000),
 metric text not null check(char_length(btrim(metric)) between 1 and 250),
 threshold text not null check(char_length(btrim(threshold)) between 1 and 250),
 created_at timestamptz not null default now(),
 supersedes_id uuid,
 unique(project_id,logical_key,version),
 unique(project_id,id),
 foreign key(project_id,supersedes_id) references public.hypotheses(project_id,id) on delete cascade
);
create table public.evidence (
 id uuid primary key default gen_random_uuid(),
 project_id uuid not null references public.projects(id) on delete cascade,
 title text not null check(char_length(btrim(title)) between 1 and 150),
 url text not null default '' check(char_length(url)<=1500 and (url='' or url ~ '^https?://[^[:space:]]+$')),
 excerpt text not null check(char_length(btrim(excerpt)) between 1 and 4000),
 content_hash text not null check(content_hash ~ '^[0-9a-f]{64}$'),
 retrieved_at timestamptz not null default now()
);
create index evidence_project_time on public.evidence(project_id,retrieved_at desc);
create index hypotheses_project_time on public.hypotheses(project_id,created_at desc);
alter table public.workspaces enable row level security;
alter table public.projects enable row level security;
alter table public.hypotheses enable row level security;
alter table public.evidence enable row level security;

-- Restrict default Supabase schema grants. No anonymous data access.
revoke all on public.workspaces,public.projects,public.hypotheses,public.evidence from public,anon,authenticated;
grant select,insert on public.workspaces to authenticated;
grant select,insert,delete on public.projects to authenticated;
grant update(title,idea,segment,geography,updated_at) on public.projects to authenticated;
grant select on public.hypotheses to authenticated;
grant select,insert on public.evidence to authenticated;
create policy workspace_owner_read on public.workspaces for select to authenticated using(owner_id=(select auth.uid()));
create policy workspace_owner_insert on public.workspaces for insert to authenticated with check(owner_id=(select auth.uid()));
create policy project_owner on public.projects for all to authenticated
 using(exists(select 1 from public.workspaces w where w.id=projects.workspace_id and w.owner_id=(select auth.uid())))
 with check(exists(select 1 from public.workspaces w where w.id=projects.workspace_id and w.owner_id=(select auth.uid())));
create policy hypothesis_owner_read on public.hypotheses for select to authenticated
 using(exists(select 1 from public.projects p join public.workspaces w on w.id=p.workspace_id where p.id=hypotheses.project_id and w.owner_id=(select auth.uid())));
create policy evidence_owner on public.evidence for all to authenticated
 using(exists(select 1 from public.projects p join public.workspaces w on w.id=p.workspace_id where p.id=evidence.project_id and w.owner_id=(select auth.uid())))
 with check(exists(select 1 from public.projects p join public.workspaces w on w.id=p.workspace_id where p.id=evidence.project_id and w.owner_id=(select auth.uid())));

-- Only RPC may write hypotheses. No direct update/delete permissions.
-- Lock owning project to serialize creation/revisions; ownership checked explicitly.
create function public.edith_save_hypothesis(p_project uuid, p_previous uuid, p_statement text, p_metric text, p_threshold text)
returns public.hypotheses
language plpgsql security definer set search_path = ''
as $$
declare
  project_uuid uuid; old_row public.hypotheses; result public.hypotheses;
  next_id uuid := gen_random_uuid();
begin
  if auth.uid() is null then raise sqlstate 'PT401' using message='Authentication required'; end if;
  if p_previous is not null then
    select h.* into old_row from public.hypotheses h
      join public.projects p on p.id=h.project_id join public.workspaces w on w.id=p.workspace_id
      where h.id=p_previous and w.owner_id=auth.uid();
    if not found then raise sqlstate 'PT404' using message='Hypothesis not found'; end if;
    project_uuid := old_row.project_id;
  else project_uuid := p_project; end if;
  perform p.id from public.projects p join public.workspaces w on w.id=p.workspace_id
     where p.id=project_uuid and w.owner_id=auth.uid() for update of p;
  if not found then raise sqlstate 'PT404' using message='Project not found'; end if;
  if p_previous is not null then
    if exists(select 1 from public.hypotheses h where h.project_id=project_uuid and h.logical_key=old_row.logical_key and h.version>old_row.version)
      then raise sqlstate 'PT409' using message='Revise the latest version'; end if;
    insert into public.hypotheses(id,project_id,logical_key,version,statement,metric,threshold,supersedes_id)
      values(next_id,project_uuid,old_row.logical_key,old_row.version+1,p_statement,p_metric,p_threshold,old_row.id)
      returning * into result;
  else
    insert into public.hypotheses(id,project_id,logical_key,version,statement,metric,threshold)
      values(next_id,project_uuid,next_id,1,p_statement,p_metric,p_threshold)
      returning * into result;
  end if;
  return result;
end $$;
revoke all on function public.edith_save_hypothesis(uuid,uuid,text,text,text) from public,anon,authenticated;
grant execute on function public.edith_save_hypothesis(uuid,uuid,text,text,text) to authenticated;
commit;
