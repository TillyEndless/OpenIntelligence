import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from integrations.zhihu.pipeline import ZhihuPipeline
from integrations.xiaohongshu.storage import SourceLedger


class ZhihuPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_results_persist_to_shared_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = SourceLedger(Path(tmp) / "zhihu.sqlite3")
            adapter = AsyncMock()
            adapter.search.return_value = {"status": "success", "results": [{
                "source_id": "zhihu:article:1", "platform": "zhihu", "url": "https://zhuanlan.zhihu.com/p/1",
                "title": "Test", "access_status": "metadata_only", "engagement": {}, "metadata": {}
            }]}
            result = await ZhihuPipeline(adapter, ledger, request_delay=0).collect_search("test", fetch_details=False)
            self.assertEqual(result["status"], "success")
            self.assertEqual(ledger.counts()["documents"], 1)
            ledger.close()


if __name__ == "__main__":
    unittest.main()
