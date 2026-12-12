import os
import unittest
from starlette.testclient import TestClient

os.environ.setdefault("OPEN_INTELLIGENCE_API_TOKEN", "test-token-" + "x" * 48)
from api_server import app


class ApiServerTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer " + os.environ["OPEN_INTELLIGENCE_API_TOKEN"]}

    def test_health_is_public(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_api_requires_bearer_auth(self):
        self.assertEqual(self.client.get("/v1/connectors").status_code, 401)
        self.assertEqual(self.client.get("/v1/connectors", headers={"Authorization": "Bearer wrong-token"}).status_code, 401)

    def test_connector_registry_is_exposed(self):
        response = self.client.get("/v1/connectors", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        ids = {item["id"] for item in response.json()["connectors"]}
        self.assertEqual(ids, {"xiaohongshu", "zhihu", "reddit"})

    def test_search_requires_query(self):
        response = self.client.post("/v1/search", headers=self.headers, json={"source": "xiaohongshu"})
        self.assertEqual(response.status_code, 400)

    def test_job_requires_query(self):
        response = self.client.post("/v1/jobs/search", headers=self.headers, json={})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
