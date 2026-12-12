import tempfile
import unittest
from pathlib import Path

from integrations.xiaohongshu.storage import SourceLedger


def item(source_id="xhs_test"):
    return {
        "source_id": source_id, "platform": "xiaohongshu", "query_id": "q1",
        "url": "https://www.xiaohongshu.com/explore/65abcdef1234567890abcdef?xsec_token=t",
        "title": "A note", "author": "author", "published_at": None,
        "snippet": "short", "access_status": "snippet_only",
        "independence_group": "note-1", "engagement": {"likes": 3},
        "metadata": {"media_assets": [{"media_type": "image", "url": "https://example.com/a.jpg"}]},
    }


class SourceLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = SourceLedger(Path(self.tmp.name) / "ledger.sqlite3")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_run_query_document_and_media_persist(self):
        run_id = self.db.start_run("keyword_search", "AI Infra")
        self.db.record_query(run_id, "q1", "AI Infra", 1, "success", 1)
        self.assertTrue(self.db.upsert_document(item(), "full note body"))
        self.assertFalse(self.db.upsert_document(item(), "updated body"))
        self.db.save_media("xhs_test", item()["metadata"]["media_assets"])
        self.db.finish_run(run_id, "success", 1, 1)
        self.assertEqual(self.db.counts()["documents"], 1)
        self.assertEqual(self.db.counts()["media_assets"], 1)
        exported = list(self.db.export_documents())
        self.assertEqual(exported[0]["content"], "updated body")
        self.assertEqual(self.db.list_runs()[0]["status"], "success")

    def test_comments_and_nested_replies_persist(self):
        self.db.upsert_document(item())
        count = self.db.save_comments("xhs_test", [
            {"id": "root-1", "content": "root text", "user_info": {"nickname": "A"},
             "sub_comments": [{"id": "reply-1", "content": "reply text"}]}
        ])
        self.assertEqual(count, 2)
        self.assertEqual(self.db.counts()["comments"], 2)


if __name__ == "__main__":
    unittest.main()
