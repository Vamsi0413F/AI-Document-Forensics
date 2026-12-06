import unittest
from fastapi.testclient import TestClient

from server import app


class TestVeridocWebAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_homepage_and_health(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("VERIDOC", home.text)

        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

    def test_demo_analysis_page_render_and_exports(self):
        res = self.client.post("/api/demo/certificate_2026")
        self.assertEqual(res.status_code, 200)
        case = res.json()
        self.assertEqual(case["summary"]["severity"], "HIGH")
        case_id = case["id"]

        page_res = self.client.get(f"/api/cases/{case_id}/page/1")
        self.assertEqual(page_res.status_code, 200)
        self.assertEqual(page_res.headers["content-type"], "image/png")

        pdf_res = self.client.get(f"/api/cases/{case_id}/export/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertIn("application/pdf", pdf_res.headers["content-type"])

        md_res = self.client.get(f"/api/cases/{case_id}/export/markdown")
        self.assertEqual(md_res.status_code, 200)
        self.assertIn("VERIDOC", md_res.text)

        json_res = self.client.get(f"/api/cases/{case_id}/export/json")
        self.assertEqual(json_res.status_code, 200)


if __name__ == "__main__":
    unittest.main()
