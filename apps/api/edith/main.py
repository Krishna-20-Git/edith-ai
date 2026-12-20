"""Local vertical slice. Production startup is deliberately blocked."""
from __future__ import annotations
import os, sqlite3, hashlib, secrets, hmac, time
from uuid import uuid4
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Header, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict

def utc(): return datetime.now(timezone.utc).isoformat()
def uid(): return str(uuid4())
def digest(token): return hashlib.sha256(token.encode()).hexdigest()

class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=128)

class ProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120)
    idea: str = Field(min_length=1, max_length=8000)
    segment: str = Field(default="", max_length=300)
    geography: str = Field(default="", max_length=150)

class HypothesisInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    statement: str = Field(min_length=1, max_length=1000)
    metric: str = Field(min_length=1, max_length=250)
    threshold: str = Field(min_length=1, max_length=250)

class EvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1,max_length=150)
    url: str = Field(default="", max_length=1500, pattern=r"^(https?://[^\s]+)?$")
    excerpt: str = Field(min_length=1,max_length=4000)

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,salt TEXT NOT NULL,password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,title TEXT NOT NULL,idea TEXT NOT NULL,segment TEXT NOT NULL,geography TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS projects_owner ON projects(owner_id,updated_at);
CREATE TABLE IF NOT EXISTS hypotheses(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,logical_key TEXT NOT NULL,version INTEGER NOT NULL,statement TEXT NOT NULL,metric TEXT NOT NULL,threshold TEXT NOT NULL,created_at TEXT NOT NULL, supersedes_id TEXT REFERENCES hypotheses(id),UNIQUE(project_id,logical_key,version));
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,title TEXT NOT NULL,url TEXT NOT NULL,excerpt TEXT NOT NULL,content_hash TEXT NOT NULL,retrieved_at TEXT NOT NULL);
"""
def hash_password(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

def create_app(db_path: str|None=None):
    if os.getenv("APP_ENV","development") not in ("development","test"):
        raise RuntimeError("Local auth/storage only. Production disabled until Supabase auth and RLS are implemented.")
    if os.getenv("LIVE_ENABLED","false").lower() not in ("false","0","no"):
        raise RuntimeError("Live providers are not implemented; LIVE_ENABLED must remain false.")
    path = Path(db_path or os.getenv("EDITH_DB_PATH","data/edith.db")).resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    @contextmanager
    def db():
        conn=sqlite3.connect(path,timeout=5)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn: yield conn
        finally: conn.close()
    with db() as conn: conn.executescript(SCHEMA)
    app=FastAPI(title="EDITH Development API",version="0.1.0",description="Local-only development checkpoint. No cloud AI or payments.")
    app.add_middleware(CORSMiddleware,allow_origins=[os.getenv("APP_ORIGIN","http://localhost:3000")],allow_credentials=False,allow_methods=["GET","POST","PATCH","DELETE"],allow_headers=["Authorization","Content-Type"])
    prefix="/api/v1"
    def account(authorization:str|None=Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"Sign in first")
        token=authorization[7:]
        if len(token)>128: raise HTTPException(401,"Invalid session")
        with db() as conn:
            row=conn.execute("SELECT u.id,u.email FROM sessions s JOIN users u ON s.user_id=u.id WHERE s.token_hash=? AND s.expires_at>?",(digest(token),int(time.time()))).fetchone()
        if not row: raise HTTPException(401,"Session expired or invalid")
        return dict(row)
    def session(conn, user):
        token=secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions VALUES(?,?,?)",(digest(token),user["id"],int(time.time())+3600*8))
        return {"access_token":token,"token_type":"bearer","user":{"id":user["id"],"email":user["email"]}}
    def require_project(conn,p,who):
        row=conn.execute("SELECT * FROM projects WHERE id=? AND owner_id=?",(p,who["id"])).fetchone()
        if not row: raise HTTPException(404,"Project not found")
        return dict(row)
    @app.get(prefix+"/health/live")
    def health(): return {"status":"ok","version":"0.1.0","mode":"local-development","live_enabled":False}
    @app.get(prefix+"/health/ready")
    def ready():
        with db() as con: con.execute("SELECT 1").fetchone()
        return {"status":"ready","database":"sqlite-local"}
    @app.post(prefix+"/auth/register",status_code=201)
    def register(body:Credentials):
        email=body.email.casefold()
        salt=secrets.token_hex(16); user={"id":uid(),"email":email}
        with db() as con:
            try: con.execute("INSERT INTO users VALUES(?,?,?,?)",(user["id"],email,salt,hash_password(body.password,salt)))
            except sqlite3.IntegrityError: raise HTTPException(409,"Account already exists")
            return session(con,user)
    @app.post(prefix+"/auth/login")
    def login(body:Credentials):
        with db() as con:
            row=con.execute("SELECT * FROM users WHERE email=?",(body.email.casefold(),)).fetchone()
            computed=hash_password(body.password,row["salt"] if row else "00"*16)
            if not row or not hmac.compare_digest(computed,row["password_hash"]): raise HTTPException(401,"Invalid credentials")
            return session(con,row)
    @app.post(prefix+"/auth/logout",status_code=204)
    def logout(authorization:str=Header(...),who=Depends(account)):
        with db() as con: con.execute("DELETE FROM sessions WHERE token_hash=?",(digest(authorization[7:]),))
        return Response(status_code=204)
    @app.get(prefix+"/me")
    def me(who=Depends(account)): return who
    @app.get(prefix+"/projects")
    def projects(who=Depends(account)):
        with db() as con: return {"items":[dict(r) for r in con.execute("SELECT * FROM projects WHERE owner_id=? ORDER BY updated_at DESC LIMIT 50",(who["id"],))]}
    @app.post(prefix+"/projects",status_code=201)
    def add(body:ProjectInput,who=Depends(account)):
        p=uid()
        with db() as con:
            con.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?)",(p,who["id"],body.title,body.idea,body.segment,body.geography,utc()))
            return require_project(con,p,who)
    @app.get(prefix+"/projects/{p}")
    def get(p:str,who=Depends(account)):
        with db() as con: return require_project(con,p,who)
    @app.patch(prefix+"/projects/{p}")
    def update(p:str,body:ProjectInput,who=Depends(account)):
        with db() as con:
            require_project(con,p,who)
            con.execute("UPDATE projects SET title=?,idea=?,segment=?,geography=?,updated_at=? WHERE id=? AND owner_id=?",(body.title,body.idea,body.segment,body.geography,utc(),p,who["id"]))
            return require_project(con,p,who)
    @app.delete(prefix+"/projects/{p}",status_code=204)
    def delete(p:str,who=Depends(account)):
        with db() as con:
            require_project(con,p,who)
            con.execute("DELETE FROM projects WHERE id=? AND owner_id=?",(p,who["id"]))
        return Response(status_code=204)
    @app.get(prefix+"/projects/{p}/hypotheses")
    def hypotheses(p:str,who=Depends(account)):
        with db() as con:
            require_project(con,p,who)
            return {"items":[dict(r) for r in con.execute("SELECT * FROM hypotheses WHERE project_id=? ORDER BY created_at DESC LIMIT 100",(p,))]}
    @app.post(prefix+"/projects/{p}/hypotheses",status_code=201)
    def new_hypothesis(p:str,body:HypothesisInput,who=Depends(account)):
        h=uid()
        with db() as con:
            require_project(con,p,who)
            con.execute("INSERT INTO hypotheses VALUES(?,?,?,?,?,?,?,?,?)",(h,p,h,1,body.statement,body.metric,body.threshold,utc(),None))
            return dict(con.execute("SELECT * FROM hypotheses WHERE id=?",(h,)).fetchone())
    @app.patch(prefix+"/hypotheses/{h}",status_code=201)
    def revision(h:str,body:HypothesisInput,who=Depends(account)):
        new=uid()
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            row=con.execute("SELECT h.* FROM hypotheses h JOIN projects p ON h.project_id=p.id WHERE h.id=? AND p.owner_id=?",(h,who["id"])).fetchone()
            if not row: raise HTTPException(404,"Hypothesis not found")
            latest=con.execute("SELECT MAX(version) FROM hypotheses WHERE project_id=? AND logical_key=?",(row["project_id"],row["logical_key"])).fetchone()[0]
            if row["version"]!=latest: raise HTTPException(409,"Revise the latest version")
            con.execute("INSERT INTO hypotheses VALUES(?,?,?,?,?,?,?,?,?)",(new,row["project_id"],row["logical_key"],latest+1,body.statement,body.metric,body.threshold,utc(),h))
            return dict(con.execute("SELECT * FROM hypotheses WHERE id=?",(new,)).fetchone())
    @app.get(prefix+"/projects/{p}/sources")
    def sources(p:str,who=Depends(account)):
        with db() as con:
            require_project(con,p,who)
            return {"items":[dict(r) for r in con.execute("SELECT * FROM evidence WHERE project_id=? ORDER BY retrieved_at DESC LIMIT 100",(p,))]}
    @app.post(prefix+"/projects/{p}/sources",status_code=201)
    def source(p:str,body:EvidenceInput,who=Depends(account)):
        s=uid()
        with db() as con:
            require_project(con,p,who)
            con.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?)",(s,p,body.title,body.url,body.excerpt,digest(body.excerpt),utc()))
            return dict(con.execute("SELECT * FROM evidence WHERE id=?",(s,)).fetchone())
    @app.get(prefix+"/quota")
    def quota(who=Depends(account)): return {"live_enabled":False,"provider_calls":0,"reason":"Phase 1: no providers configured"}
    return app

app=create_app()
