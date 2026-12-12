"""Unified connector registry used by the API and research workflow."""
from __future__ import annotations

from integrations.xiaohongshu.adapter import XiaohongshuAdapter
from integrations.xiaohongshu.pipeline import XiaohongshuPipeline
from integrations.zhihu.adapter import ZhihuAdapter
from integrations.zhihu.pipeline import ZhihuPipeline
from integrations.reddit.adapter import RedditAdapter
from integrations.reddit.pipeline import RedditPipeline


class ConnectorRegistry:
    def names(self) -> list[dict]:
        return [
            {"id": "xiaohongshu", "name": "Xiaohongshu", "status": "registered",
             "capabilities": ["search", "fetch_note", "search_users", "fetch_user_profile",
                              "fetch_user_notes", "fetch_comments", "collect"]},
            {"id": "zhihu", "name": "Zhihu", "status": "registered",
             "capabilities": ["search_questions", "search_articles", "search_users",
                              "fetch_answer", "fetch_question", "fetch_article", "fetch_user_profile", "collect"]},
            {"id": "reddit", "name": "Reddit", "status": "registered",
             "capabilities": ["search_posts", "fetch_post", "fetch_comments", "fetch_user_profile", "collect"],
             "auth": "OAuth read-only; requires per-user Reddit app credentials"},
        ]

    def create(self, source: str):
        if source == "xiaohongshu":
            return XiaohongshuAdapter()
        if source == "zhihu":
            return ZhihuAdapter()
        if source == "reddit":
            return RedditAdapter()
        raise ValueError(f"Connector '{source}' is not registered or enabled.")

    async def search(self, source: str, query: str, limit: int = 20):
        adapter = self.create(source)
        try:
            return await adapter.search(query, limit=limit)
        finally:
            await adapter.aclose()

    async def collect(self, source: str, query: str, limit: int = 20,
                      include_comments: bool = False):
        adapter = self.create(source)
        from integrations.xiaohongshu.storage import SourceLedger
        ledger = SourceLedger()
        try:
            if source == "xiaohongshu":
                return await XiaohongshuPipeline(adapter, ledger).collect_search(
                    query, limit=limit, include_comments=include_comments)
            if source == "zhihu":
                if include_comments:
                    raise ValueError("Zhihu comment collection is not enabled in this release.")
                return await ZhihuPipeline(adapter, ledger).collect_search(query, limit=limit)
            if source == "reddit":
                return await RedditPipeline(adapter, ledger).collect_search(
                    query, limit=limit, fetch_details=True, max_comments=0)
            raise ValueError(f"Connector '{source}' is not registered or enabled.")
        finally:
            ledger.close()
            await adapter.aclose()


registry = ConnectorRegistry()
