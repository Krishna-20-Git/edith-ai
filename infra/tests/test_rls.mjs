// Executes the actual migration using embedded PostgreSQL (PGlite).
// The auth schema/JWT identity are simulated; hosted sign-in remains separate.
import { PGlite } from "@electric-sql/pglite";
import fs from "node:fs/promises";
import assert from "node:assert/strict";
const db = new PGlite();
const A="11111111-1111-4111-8111-111111111111";
const B="22222222-2222-4222-8222-222222222222";
async function sql(s, params=[]){ return (await db.query(s,params)).rows; }
async function as(role, user=""){
 await db.exec("reset role; set role "+role);
 await sql("select set_config('request.jwt.claim.sub',$1,false)",[user]);
}
async function rejects(s,params=[]){await assert.rejects(()=>sql(s,params));}
await db.exec(`
create role anon;
create role authenticated;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as
 $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
grant usage on schema auth to authenticated,anon;
grant execute on function auth.uid() to authenticated,anon;
insert into auth.users values ('${A}'),('${B}');
`);
await db.exec(await fs.readFile(new URL("../002_supabase_checkpoint.sql",import.meta.url),"utf8"));
await as("authenticated",A);
const a=(await sql("insert into workspaces(owner_id,name) values ($1,'A') returning id",[A]))[0].id;
const p=(await sql("insert into projects(workspace_id,title,idea) values ($1,'Test','Idea') returning id",[a]))[0].id;
const h=(await sql("select * from edith_save_hypothesis($1,null,'Claim','Metric','Threshold')",[p]))[0];
assert.equal(h.version,1);
const h2=(await sql("select * from edith_save_hypothesis(null,$1,'Revised','Metric','New')",[h.id]))[0];
assert.equal(h2.version,2);
await rejects("select edith_save_hypothesis(null,$1,'Stale','Metric','New')",[h.id]);
await rejects("update hypotheses set statement='tamper' where id=$1",[h.id]);
await rejects("insert into hypotheses(project_id,logical_key,version,statement,metric,threshold) values ($1,gen_random_uuid(),1,'x','y','z')",[p]);
await sql("insert into evidence(project_id,title,excerpt,content_hash) values ($1,'Source','Excerpt',repeat('a',64))",[p]);
await as("authenticated",B);
assert.equal((await sql("select * from workspaces")).length,0);
assert.equal((await sql("select * from projects")).length,0);
assert.equal((await sql("select * from hypotheses")).length,0);
assert.equal((await sql("select * from evidence")).length,0);
await rejects("insert into projects(workspace_id,title,idea) values ($1,'Intrusion','Idea')",[a]);
await rejects("insert into evidence(project_id,title,excerpt,content_hash) values ($1,'Intrusion','Excerpt',repeat('a',64))",[p]);
await rejects("select edith_save_hypothesis(null,$1,'Intrusion','Metric','Threshold')",[h2.id]);
await rejects("select edith_save_hypothesis($1,null,'Intrusion','Metric','Threshold')",[p]);
assert.equal((await sql("delete from projects where id=$1 returning id",[p])).length,0);
await as("anon");
await rejects("select * from projects");
await rejects("select edith_save_hypothesis($1,null,'Claim','Metric','Threshold')",[p]);
await as("authenticated",A);
assert.equal((await sql("select * from projects")).length,1);
assert.equal((await sql("select * from hypotheses")).length,2);
await sql("delete from projects where id=$1",[p]);
assert.equal((await sql("select * from hypotheses")).length,0);
assert.equal((await sql("select * from evidence")).length,0);
await db.close();
console.log("PASS: migration, two-user isolation, anonymous denial, direct-write denial, versioning, stale revision, and cascade deletion");
