import tempfile
import unittest
from pathlib import Path

from integrations.xiaohongshu.pipeline import XiaohongshuPipeline
from integrations.xiaohongshu.storage import SourceLedger


class FakeAdapter:
    async def search(self, query, limit=20, cursor=None):
        return {"status": "success", "results": [{
            "source_id": "xhs_pipeline", "platform": "xiaohongshu", "query_id": "q",
            "url": "https://www.xiaohongshu.com/explore/65abcdef1234567890abcdef?xsec_token=t",
            "title": "Pipeline note", "author": "author", "published_at": None,
            "snippet": "preview", "access_status": "snippet_only",
            "independence_group": "note", "engagement": {},
            "metadata": {"media_assets": [{"media_type": "image", "url": "https://example.com/img.jpg"}]},
        }], "next_cursor": None}

    async def fetch_document(self, url, include_comments=False):
        return {"title": "Pipeline note", "author": "author", "published_at": None,
                "content": "Full body", "access_status": "full_text_read",
                "metadata": {"retrieved_at": "2026-01-01T00:00:00+00:00"}}

    async def fetch_comments(self, url, **kwargs):
        return {"status": "success", "comments": [
            {"id": "root", "content": "hello", "sub_comments": [{"id": "reply", "content": "world"}]}
        ]}


class PipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_keyword_pipeline_persists_document_media_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = SourceLedger(Path(tmp) / "pipeline.sqlite3")
            try:
                result = await XiaohongshuPipeline(FakeAdapter(), ledger, request_delay=0.5).collect_search(
                    "AI Infra", limit=1, fetch_details=True, include_comments=True)
                counts = ledger.counts()
                self.assertEqual(result["status"], "success")
                self.assertEqual(counts["documents"], 1)
                self.assertEqual(counts["media_assets"], 1)
                self.assertEqual(counts["comments"], 2)
                self.assertEqual(list(ledger.export_documents())[0]["content"], "Full body")
            finally:
                ledger.close()


if __name__ == "__main__":
    unittest.main()
