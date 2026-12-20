"""HTTP-contract tests: simulated Supabase responses, not hosted RLS proof."""
import json, unittest, os
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from edith.cloud import create_cloud_app,validate_settings

UID="11111111-1111-4111-8111-111111111111"
WID="22222222-2222-4222-8222-222222222222"
PID="33333333-3333-4333-8333-333333333333"
OTHER="44444444-4444-4444-8444-444444444444"
TOKEN="test-user-token-01234567890"
HEAD={"Authorization":"Bearer "+TOKEN}
KEY="sb_publishable_mock"
class CloudTests(unittest.TestCase):
    def setUp(self):
        self.requests=[]
        def respond(r):
            self.requests.append(r)
            assert r.headers["apikey"]==KEY
            p=r.url.path
            if p=="/auth/v1/signup": return httpx.Response(200,json={"id":UID,"email":"test@example.test"})
            if p=="/auth/v1/token": return httpx.Response(200,json={"access_token":TOKEN,"refresh_token":"not-returned","user":{"id":UID,"email":"test@example.test"}})
            if p=="/auth/v1/user":
                if r.headers.get("authorization")!=HEAD["Authorization"]: return httpx.Response(401,json={"error":"no"})
                return httpx.Response(200,json={"id":UID,"email":"test@example.test","email_confirmed_at":"2026-12-20"})
            if p=="/auth/v1/health":return httpx.Response(200,json={"status":"ok"})
            if p.startswith("/rest/v1/"):
                assert r.headers["authorization"]==HEAD["Authorization"]
            if p=="/rest/v1/workspaces":return httpx.Response(200,json=[{"id":WID}])
            if p=="/rest/v1/projects":
                if r.url.params.get("id")=="eq."+OTHER:return httpx.Response(200,json=[])
                if r.method=="POST":return httpx.Response(201,json=[{"id":PID,**json.loads(r.content)}])
                if r.method=="DELETE":return httpx.Response(204)
                return httpx.Response(200,json=[{"id":PID,"workspace_id":WID,"title":"Example"}])
            if p=="/rest/v1/rpc/edith_save_hypothesis":return httpx.Response(200,json={"id":OTHER,"version":1})
            if p=="/rest/v1/evidence":
                if r.method=="GET":
                    assert r.url.params.get("project_id")=="eq."+PID
                    return httpx.Response(200,json=[{"id":OTHER,"title":"Mock source","excerpt":"Company interview practice","url":""}])
                return httpx.Response(201,json=[{"id":OTHER,**json.loads(r.content)}])
            if p=="/auth/v1/logout":return httpx.Response(204)
            raise AssertionError(f"unexpected {p}")
        self.client=TestClient(create_cloud_app("https://example.supabase.co",KEY,httpx.MockTransport(respond)))
    def tearDown(self):self.client.close()
    def test_signup_confirmation_and_login_no_refresh_secret(self):
        creds={"email":"test@example.test","password":"long-password-123"}
        r=self.client.post("/api/v1/auth/register",json=creds)
        self.assertEqual(r.status_code,201)
        self.assertEqual(r.json(),{"confirmation_required":True})
        r=self.client.post("/api/v1/auth/login",json=creds)
        self.assertEqual(r.json()["access_token"],TOKEN)
        self.assertNotIn("refresh_token",r.json())
    def test_token_verification_and_no_unauthorized_rest(self):
        self.assertEqual(self.client.get("/api/v1/me").status_code,401)
        self.assertEqual(self.client.get("/api/v1/projects",headers={"Authorization":"Bearer invalid-token-000000000"}).status_code,401)
        self.assertFalse(any("/rest/" in r.url.path for r in self.requests))
        self.assertEqual(self.client.get("/api/v1/me",headers=HEAD).json(),{"id":UID,"email":"test@example.test"})
    def test_project_create_ignores_client_tenant_and_filters_queries(self):
        body={"title":"Example","idea":"Check demand"}
        self.assertEqual(self.client.post("/api/v1/projects",headers=HEAD,json={**body,"workspace_id":OTHER}).status_code,422)
        r=self.client.post("/api/v1/projects",headers=HEAD,json=body)
        self.assertEqual(r.status_code,201)
        self.assertEqual(r.json()["workspace_id"],WID)
        self.assertEqual(self.client.get("/api/v1/projects/"+OTHER,headers=HEAD).status_code,404)
        self.assertEqual(self.client.get("/api/v1/projects/not-a-uuid",headers=HEAD).status_code,404)
        q=[r for r in self.requests if r.url.path=="/rest/v1/projects" and r.method=="GET"]
        self.assertTrue(all(r.url.params.get("workspace_id")=="eq."+WID for r in q))
    def test_child_writes_and_rpc(self):
        h={"statement":"Hypothesis","metric":"interviews","threshold":"5 of 10"}
        r=self.client.post(f"/api/v1/projects/{PID}/hypotheses",headers=HEAD,json=h)
        self.assertEqual(r.status_code,201)
        self.assertEqual(json.loads(self.requests[-1].content)["p_previous"],None)
        self.assertEqual(self.client.patch(f"/api/v1/hypotheses/{OTHER}",headers=HEAD,json=h).status_code,201)
        self.assertEqual(json.loads(self.requests[-1].content)["p_previous"],OTHER)
        r=self.client.post(f"/api/v1/projects/{PID}/sources",headers=HEAD,json={"title":"Manual source","excerpt":"Sample"})
        self.assertEqual(r.status_code,201)
        self.assertEqual(len(r.json()["content_hash"]),64)
    def test_retrieval_scoped_before_evidence_fetch(self):
        r=self.client.post(f"/api/v1/projects/{PID}/retrieve",headers=HEAD,json={"query":"company practice"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["results"][0]["source_id"],OTHER)
        before=len([x for x in self.requests if x.url.path=="/rest/v1/evidence"])
        self.assertEqual(self.client.post(f"/api/v1/projects/{OTHER}/retrieve",headers=HEAD,json={"query":"company practice"}).status_code,404)
        self.assertEqual(len([x for x in self.requests if x.url.path=="/rest/v1/evidence"]),before)
    def test_guard_and_logout(self):
        self.assertEqual(self.client.post("/api/v1/auth/logout",headers=HEAD).status_code,204)
        for key in ["sb_secret_sensitive","garbage"]:
            with self.assertRaises(RuntimeError):validate_settings("https://example.supabase.co",key)
        with self.assertRaises(RuntimeError):validate_settings("https://malicious.example",KEY)
        with patch.dict(os.environ,{"LIVE_ENABLED":"true"}):
            with self.assertRaises(RuntimeError):create_cloud_app("https://example.supabase.co",KEY)
if __name__=="__main__":unittest.main()
