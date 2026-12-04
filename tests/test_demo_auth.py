import base64,os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
class AuthTests(unittest.TestCase):
    def test_protected(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"EVALFORGE_DB":tmp+"/test.db","EVALFORGE_REQUIRE_AUTH":"1","EVALFORGE_DEMO_USER":"reviewer","EVALFORGE_DEMO_PASSWORD":"test-password-long-enough"},clear=True):
            with TestClient(app) as c:
                self.assertEqual(c.get("/api/health").status_code,401)
                self.assertEqual(c.get("/api/health",auth=("reviewer","wrong")).status_code,401)
                self.assertEqual(c.get("/api/health",auth=("reviewer","test-password-long-enough")).status_code,200)
    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"EVALFORGE_DB":tmp+"/test.db","EVALFORGE_REQUIRE_AUTH":"1"},clear=True):
            with TestClient(app) as c: self.assertEqual(c.get("/api/health").status_code,503)
