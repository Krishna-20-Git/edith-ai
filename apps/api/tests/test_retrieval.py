import tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from edith.main import create_app
from edith.retrieval import retrieve,chunks_for_source,hash_text,normalize_url,normalize_excerpt,feature_vector

class RetrievalTests(unittest.TestCase):
    def test_quotes_offsets_stable_and_hash(self):
        notes=[{"id":"s","title":"Source","excerpt":"First line with relevant terms.\n"+" ".join(["customer"]*240)}]
        chunks=chunks_for_source(notes[0])
        self.assertGreater(len(chunks),2)
        for c in chunks:
            self.assertEqual(c.quote,notes[0]["excerpt"][c.start:c.end])
            self.assertEqual(c.source_hash,hash_text(notes[0]["excerpt"]))
        a=retrieve(notes,"customer",5); b=retrieve(notes,"customer",5)
        self.assertEqual(a,b)
        self.assertLessEqual(len(a["results"]),2)
        self.assertNotEqual(chunks[0].id,chunks_for_source({**notes[0],"excerpt":notes[0]["excerpt"]+" changed"})[0].id)

    def test_methods_and_no_candidate(self):
        notes=[{"id":"s1","title":"A","excerpt":"solar roof energy installation"},{"id":"s2","title":"B","excerpt":"student interview practice placement"}]
        for method in ("lexical","hash","hybrid"):
            r=retrieve(notes,"solar roof",5,method)
            self.assertEqual(r["results"][0]["source_id"],"s1")
            self.assertEqual(r["results"][0]["verification"],"user_provided_unverified")
            self.assertEqual(retrieve(notes,"volcanic sediment",5,method)["status"],"no_candidate")
        self.assertEqual(retrieve([],"solar roof")["results"],[])
        self.assertEqual(feature_vector(["student"]),feature_vector(["student"]))
    def test_normalize_without_fetch(self):
        self.assertEqual(normalize_excerpt("  one\r\ntwo  "),"one\ntwo")
        self.assertEqual(normalize_url("https://EXAMPLE.org/a?ref=abc#section"),"https://example.org/a?ref=abc#section")
        with self.assertRaises(ValueError):normalize_url("https://user:password@example.org")
        with self.assertRaises(ValueError):normalize_url("javascript:alert(1)")
    def test_api_isolation_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with TestClient(create_app(str(Path(tmp)/"test.db"))) as c:
                def auth(email):
                    r=c.post("/api/v1/auth/register",json={"email":email,"password":"test-password-123"})
                    return {"Authorization":"Bearer "+r.json()["access_token"]}
                a=auth("a@example.test");b=auth("b@example.test")
                p=c.post("/api/v1/projects",headers=a,json={"title":"A","idea":"Test"}).json()["id"]
                c.post(f"/api/v1/projects/{p}/sources",headers=a,json={"title":"Note","excerpt":"Students want company-specific practice."})
                path=f"/api/v1/projects/{p}/retrieve"
                r=c.post(path,headers=a,json={"query":"company practice"})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json()["results"][0]["quote"],"Students want company-specific practice.")
                self.assertEqual(c.post(path,headers=b,json={"query":"company practice"}).status_code,404)
                self.assertEqual(c.post(path,json={"query":"company practice"}).status_code,401)
                self.assertEqual(c.post(path,headers=a,json={"query":"x","k":11}).status_code,422)
                self.assertEqual(c.post(path,headers=a,json={"query":"x","workspace_id":"other"}).status_code,422)
