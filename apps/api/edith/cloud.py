"""Supabase adapter; authenticated PostgREST calls always use the caller JWT.
No privileged credential and no direct unscoped SQL connection.
"""
from __future__ import annotations
import os, re, base64, json
from uuid import UUID
import httpx
from fastapi import FastAPI, Depends, HTTPException, Header, Response
from fastapi.middleware.cors import CORSMiddleware
from .contracts import Credentials, ProjectInput, HypothesisInput, EvidenceInput, RetrievalInput, utc, digest

def validate_settings(url,key):
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co",url):
        raise RuntimeError("SUPABASE_URL must be the HTTPS project URL (not dashboard URL)")
    if key.startswith("sb_secret_") or not key: raise RuntimeError("Use a publishable key, never a secret key")
    if key.startswith("sb_publishable_"): return
    try:
        payload=key.split(".")[1]
        claims=json.loads(base64.urlsafe_b64decode(payload+"="*(-len(payload)%4)))
        if claims.get("role")=="anon": return
    except Exception: pass
    raise RuntimeError("Only a Supabase publishable or legacy anon key is allowed")

def create_cloud_app(url=None,key=None,transport=None):
    url=(url or os.environ.get("SUPABASE_URL","")).rstrip("/")
    key=key or os.environ.get("SUPABASE_PUBLISHABLE_KEY","")
    validate_settings(url,key)
    if os.getenv("LIVE_ENABLED","false").lower() not in ("false","0","no"):
        raise RuntimeError("AI providers not enabled. LIVE_ENABLED must remain false.")
    origin=os.getenv("APP_ORIGIN","http://localhost:3000").rstrip("/")
    if os.getenv("APP_ENV")=="production" and not origin.startswith("https://"):
        raise RuntimeError("Production requires an HTTPS APP_ORIGIN")
    app=FastAPI(title="EDITH API",version="0.3.0",description="Supabase-backed workspace; AI disabled.")
    app.add_middleware(CORSMiddleware,allow_origins=[origin],allow_credentials=False,allow_methods=["GET","POST","PATCH","DELETE"],allow_headers=["Authorization","Content-Type"])
    prefix="/api/v1"
    def call(method,path,token=None,params=None,body=None,prefer=None):
        headers={"apikey":key}
        if token: headers["Authorization"]="Bearer "+token
        if prefer: headers["Prefer"]=prefer
        try:
            with httpx.Client(base_url=url,timeout=12,follow_redirects=False,transport=transport) as client:
                response=client.request(method,path,headers=headers,params=params,json=body)
        except httpx.HTTPError: raise HTTPException(503,"Cloud data service unavailable")
        if response.status_code>=400:
            if response.status_code==429: raise HTTPException(429,"Cloud service rate limit. Try again later.")
            if path.startswith("/auth/"):
                if response.status_code in (400,401,403,422): raise HTTPException(401,"Authentication failed. Verify your email and credentials.")
            if response.status_code in (401,403): raise HTTPException(403,"Access denied")
            if response.status_code in (404,409): raise HTTPException(response.status_code,"Resource not found" if response.status_code==404 else "Conflict; reload and retry")
            if response.status_code in (400,422): raise HTTPException(422,"Cloud request rejected")
            raise HTTPException(503,"Cloud data service unavailable")
        if not response.content: return None
        try: return response.json()
        except ValueError: raise HTTPException(503,"Invalid cloud response")
    def account(authorization:str|None=Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"Sign in first")
        token=authorization[7:]
        if not 20<=len(token)<=8192: raise HTTPException(401,"Invalid session")
        user=call("GET","/auth/v1/user",token=token)
        if not isinstance(user,dict) or not user.get("id") or not user.get("email") or not user.get("email_confirmed_at"):
            raise HTTPException(401,"Verified account required")
        return {"id":user["id"],"email":user["email"],"token":token}
    def rest(who,method,resource,**kwargs):
        return call(method,"/rest/v1/"+resource,token=who["token"],**kwargs)
    def workspace(who):
        rows=rest(who,"GET","workspaces",params={"owner_id":"eq."+who["id"],"select":"id","limit":1})
        if not rows:
            rest(who,"POST","workspaces",body={"owner_id":who["id"],"name":"Personal workspace"},params={"on_conflict":"owner_id"},prefer="resolution=ignore-duplicates,return=minimal")
            rows=rest(who,"GET","workspaces",params={"owner_id":"eq."+who["id"],"select":"id","limit":1})
        if not rows: raise HTTPException(503,"Workspace unavailable")
        return rows[0]["id"]
    def valid_id(value):
        try: return str(UUID(value))
        except (ValueError,TypeError): raise HTTPException(404,"Resource not found")
    def project(who,p):
        rows=rest(who,"GET","projects",params={"id":"eq."+valid_id(p),"workspace_id":"eq."+workspace(who),"limit":1})
        if not rows: raise HTTPException(404,"Project not found")
        return rows[0]
    def session(data):
        user=data.get("user") or {}
        if not data.get("access_token"): return {"confirmation_required":True}
        return {"access_token":data["access_token"],"token_type":"bearer","user":{"id":user["id"],"email":user["email"]}}
    @app.get(prefix+"/health/live")
    def health(): return {"status":"ok","version":"0.3.0","mode":"supabase","live_enabled":False}
    @app.get(prefix+"/health/ready")
    def ready():
        # Checks Auth service only; tenant access verified with a signed-in smoke test.
        call("GET","/auth/v1/health")
        return {"status":"ready","database":"supabase-configured","tenant_check":"requires-sign-in"}
    @app.post(prefix+"/auth/register",status_code=201)
    def register(body:Credentials):
        result=call("POST","/auth/v1/signup",body={"email":body.email,"password":body.password},params={"redirect_to":origin})
        return session(result)
    @app.post(prefix+"/auth/login")
    def login(body:Credentials):
        return session(call("POST","/auth/v1/token",params={"grant_type":"password"},body=body.model_dump()))
    @app.post(prefix+"/auth/logout",status_code=204)
    def logout(who=Depends(account)):
        call("POST","/auth/v1/logout",token=who["token"],params={"scope":"local"})
        return Response(status_code=204)
    @app.get(prefix+"/me")
    def me(who=Depends(account)): return {"id":who["id"],"email":who["email"]}
    @app.get(prefix+"/projects")
    def projects(who=Depends(account)):
        return {"items":rest(who,"GET","projects",params={"workspace_id":"eq."+workspace(who),"order":"updated_at.desc","limit":50})}
    @app.post(prefix+"/projects",status_code=201)
    def new(body:ProjectInput,who=Depends(account)):
        return rest(who,"POST","projects",body={**body.model_dump(),"workspace_id":workspace(who)},prefer="return=representation")[0]
    @app.get(prefix+"/projects/{p}")
    def get(p:str,who=Depends(account)): return project(who,p)
    @app.patch(prefix+"/projects/{p}")
    def update(p:str,body:ProjectInput,who=Depends(account)):
        old=project(who,p)
        rows=rest(who,"PATCH","projects",params={"id":"eq."+old["id"],"workspace_id":"eq."+old["workspace_id"]},body={**body.model_dump(),"updated_at":utc()},prefer="return=representation")
        if not rows: raise HTTPException(404,"Project not found")
        return rows[0]
    @app.delete(prefix+"/projects/{p}",status_code=204)
    def delete(p:str,who=Depends(account)):
        old=project(who,p)
        rest(who,"DELETE","projects",params={"id":"eq."+old["id"],"workspace_id":"eq."+old["workspace_id"]})
        return Response(status_code=204)
    @app.get(prefix+"/projects/{p}/hypotheses")
    def hypotheses(p:str,who=Depends(account)):
        p=project(who,p)["id"]
        return {"items":rest(who,"GET","hypotheses",params={"project_id":"eq."+p,"order":"created_at.desc","limit":100})}
    def save_hyp(who,p,previous,body):
        result=rest(who,"POST","rpc/edith_save_hypothesis",body={"p_project":p,"p_previous":previous,"p_statement":body.statement,"p_metric":body.metric,"p_threshold":body.threshold})
        return result[0] if isinstance(result,list) else result
    @app.post(prefix+"/projects/{p}/hypotheses",status_code=201)
    def new_hypothesis(p:str,body:HypothesisInput,who=Depends(account)):
        return save_hyp(who,project(who,p)["id"],None,body)
    @app.patch(prefix+"/hypotheses/{h}",status_code=201)
    def revision(h:str,body:HypothesisInput,who=Depends(account)):
        return save_hyp(who,None,valid_id(h),body)
    @app.get(prefix+"/projects/{p}/sources")
    def sources(p:str,who=Depends(account)):
        p=project(who,p)["id"]
        return {"items":rest(who,"GET","evidence",params={"project_id":"eq."+p,"order":"retrieved_at.desc","limit":100})}
    @app.post(prefix+"/projects/{p}/sources",status_code=201)
    def source(p:str,body:EvidenceInput,who=Depends(account)):
        p=project(who,p)["id"]
        return rest(who,"POST","evidence",body={**body.model_dump(),"project_id":p,"content_hash":digest(body.excerpt)},prefer="return=representation")[0]
    @app.post(prefix+"/projects/{p}/retrieve")
    def retrieve_project(p:str,body:RetrievalInput,who=Depends(account)):
        from .retrieval import retrieve
        p=project(who,p)["id"]
        rows=rest(who,"GET","evidence",params={"project_id":"eq."+p,"order":"retrieved_at.desc,id.asc","limit":100})
        return retrieve(rows,body.query,body.k,body.method)
    @app.get(prefix+"/quota")
    def quota(who=Depends(account)): return {"live_enabled":False,"provider_calls":0,"reason":"Research providers not configured"}
    return app
