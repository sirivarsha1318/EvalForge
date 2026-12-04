import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from executor import solve,ExpressionError
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env=patch.dict(os.environ,{"EVALFORGE_DB":self.temp.name+"/test.db"},clear=True)
        self.env.start();self.addCleanup(self.env.stop)
        self.client=TestClient(app);self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
        self.id=self.client.post("/api/benchmarks",json={"title":"square","cases":[{"key":"a","expected":16,"inputs":{"x":4},"weight":2},{"key":"b","expected":9,"inputs":{"x":-3}}]}).json()["id"]
    def job(self,**kwargs):
        r=self.client.post("/api/jobs",json={"name":"test","benchmark_id":self.id,**kwargs})
        self.assertEqual(r.status_code,202)
        return self.client.get("/api/jobs/"+str(r.json()["id"])).json()
    def test_expression(self):
        j=self.job(kind="expression",source="x*x");self.assertEqual(j["score"],100);self.assertEqual(j["status"],"completed")
    def test_partial(self): self.assertEqual(self.job(answers={"a":16})["score"],66.67)
    def test_wrong(self): self.assertEqual(self.job(answers={"a":0,"b":0})["score"],0)
    def test_missing(self): self.assertEqual(self.client.get("/api/jobs/999").status_code,404)
    def test_private(self): self.assertNotIn("cases",self.client.get("/api/benchmarks").json()[0])
    def test_duplicate(self): self.assertEqual(self.client.post("/api/benchmarks",json={"title":"x","cases":[{"key":"a","expected":1},{"key":"a","expected":2}]}).status_code,422)
    def test_history(self):
        self.job(answers={"a":16});self.assertEqual(len(self.client.get("/api/jobs").json()),1)
    def test_blocked(self):
        for expr in ["__import__('os')","x.__class__","[x for x in [1]]","2**999999","'x'*10000000","open('x')"]:
            with self.subTest(expr=expr),self.assertRaises(ExpressionError): solve(expr,{"x":2})
    def test_math(self): self.assertEqual(solve("x*2 if x>0 else -x",{"x":-3}),3)
    def test_invalid_expression(self): self.assertEqual(self.job(kind="expression",source="open('x')")["score"],0)
    def test_numeric(self):
        b=self.client.post("/api/benchmarks",json={"title":"n","cases":[{"key":"n","expected":10,"mode":"numeric","tolerance":1}]}).json()["id"]
        i=self.client.post("/api/jobs",json={"name":"n","benchmark_id":b,"answers":{"n":11}}).json()["id"]
        self.assertEqual(self.client.get(f"/api/jobs/{i}").json()["score"],100)
