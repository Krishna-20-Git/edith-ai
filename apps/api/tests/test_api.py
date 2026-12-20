import os, tempfile, unittest
from pathlib import Path
os.environ["APP_ENV"]="test"
from fastapi.testclient import TestClient
from edith.main import create_app

class APITest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=str(Path(self.tmp.name)/"test.db")
        self.client=TestClient(create_app(self.path))
        self.a=self.register("a@example.test")
        self.b=self.register("b@example.test")
    def tearDown(self):
        self.client.close();self.tmp.cleanup()
    def register(self,email):
        r=self.client.post("/api/v1/auth/register",json={"email":email,"password":"long-password-test"})
        self.assertEqual(r.status_code,201,r.text)
        return {"Authorization":"Bearer "+r.json()["access_token"]}
    def new(self):
        r=self.client.post("/api/v1/projects",headers=self.a,json={"title":"Idea","idea":"Test demand"})
        self.assertEqual(r.status_code,201)
        return r.json()["id"]
    def test_health_and_live_disabled(self):
        self.assertFalse(self.client.get("/api/v1/health/live").json()["live_enabled"])
        self.assertEqual(self.client.get("/api/v1/health/ready").status_code,200)
        self.assertEqual(self.client.get("/api/v1/quota",headers=self.a).json()["provider_calls"],0)
    def test_project_crud_and_tenant_isolation(self):
        p=self.new()
        self.assertEqual(self.client.get("/api/v1/projects/"+p,headers=self.b).status_code,404)
        self.assertEqual(self.client.patch("/api/v1/projects/"+p,headers=self.b,json={"title":"x","idea":"x"}).status_code,404)
        self.assertEqual(self.client.delete("/api/v1/projects/"+p,headers=self.b).status_code,404)
        self.assertEqual(self.client.get("/api/v1/projects",headers=self.b).json()["items"],[])
        self.assertEqual(self.client.patch("/api/v1/projects/"+p,headers=self.a,json={"title":"Updated","idea":"test"}).json()["title"],"Updated")
        self.assertEqual(self.client.delete("/api/v1/projects/"+p,headers=self.a).status_code,204)
        self.assertEqual(self.client.get("/api/v1/projects/"+p,headers=self.a).status_code,404)
    def test_hypotheses_revision_and_source_scope(self):
        p=self.new(); body={"statement":"Students pay","metric":"Interviews","threshold":"5 of 10"}
        h=self.client.post(f"/api/v1/projects/{p}/hypotheses",headers=self.a,json=body).json()
        self.assertEqual(h["version"],1)
        self.assertEqual(self.client.patch("/api/v1/hypotheses/"+h["id"],headers=self.b,json=body).status_code,404)
        r=self.client.patch("/api/v1/hypotheses/"+h["id"],headers=self.a,json={**body,"threshold":"7 of 10"})
        self.assertEqual(r.json()["version"],2)
        self.assertEqual(self.client.patch("/api/v1/hypotheses/"+h["id"],headers=self.a,json=body).status_code,409)
        self.assertEqual(len(self.client.get(f"/api/v1/projects/{p}/hypotheses",headers=self.a).json()["items"]),2)
        s={"title":"Manual note","url":"https://example.org","excerpt":"Test"}
        self.assertEqual(self.client.post(f"/api/v1/projects/{p}/sources",headers=self.b,json=s).status_code,404)
        r=self.client.post(f"/api/v1/projects/{p}/sources",headers=self.a,json=s)
        self.assertEqual(r.status_code,201);self.assertEqual(len(r.json()["content_hash"]),64)
        self.assertEqual(self.client.get(f"/api/v1/projects/{p}/sources",headers=self.b).status_code,404)
    def test_auth_logout_and_invalid_input(self):
        self.assertEqual(self.client.get("/api/v1/projects").status_code,401)
        self.assertEqual(self.client.post("/api/v1/projects",headers=self.a,json={"title":" ","idea":" "}).status_code,422)
        self.assertEqual(self.client.post("/api/v1/auth/login",json={"email":"a@example.test","password":"wrong-password"}).status_code,401)
        self.assertEqual(self.client.post("/api/v1/auth/logout",headers=self.a).status_code,204)
        self.assertEqual(self.client.get("/api/v1/me",headers=self.a).status_code,401)
    def test_restart_persistence(self):
        p=self.new()
        with TestClient(create_app(self.path)) as new:
            self.assertEqual(new.get("/api/v1/projects/"+p,headers=self.a).status_code,200)
    def test_production_guard(self):
        from unittest.mock import patch
        with patch.dict(os.environ,{"APP_ENV":"production"}):
            with self.assertRaises(RuntimeError):create_app(self.path)
        with patch.dict(os.environ,{"LIVE_ENABLED":"true"}):
            with self.assertRaises(RuntimeError):create_app(self.path)
if __name__=="__main__": unittest.main()
