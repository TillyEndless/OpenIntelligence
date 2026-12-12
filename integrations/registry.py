"""Unified connector registry used by the API and research workflow."""
from __future__ import annotations

from integrations.xiaohongshu.adapter import XiaohongshuAdapter
from integrations.xiaohongshu.pipeline import XiaohongshuPipeline


class ConnectorRegistry:
    def names(self) -> list[dict]:
        return [
            {"id": "xiaohongshu", "name": "Xiaohongshu", "status": "registered",
             "capabilities": ["search", "fetch_note", "search_users", "fetch_user_profile",
                              "fetch_user_notes", "fetch_comments", "collect"]},
        ]

    def create(self, source: str):
        if source == "xiaohongshu":
            return XiaohongshuAdapter()
        raise ValueError(f"Connector '{source}' is not registered or enabled.")

    async def search(self, source: str, query: str, limit: int = 20):
        adapter = self.create(source)
        try:
            return await adapter.search(query, limit=limit)
        finally:
            await adapter.aclose()

    async def collect(self, source: str, query: str, limit: int = 20,
                      include_comments: bool = False):
        if source != "xiaohongshu":
            raise ValueError(f"Collection workflow is not registered for '{source}'.")
        adapter = self.create(source)
        from integrations.xiaohongshu.storage import SourceLedger
        ledger = SourceLedger()
        try:
            return await XiaohongshuPipeline(adapter, ledger).collect_search(
                query, limit=limit, include_comments=include_comments)
        finally:
            ledger.close()
            await adapter.aclose()


registry = ConnectorRegistry()
