"""Bounded Zhihu search-to-ledger collection pipeline."""
from __future__ import annotations

import asyncio
from integrations.zhihu.adapter import ZhihuAdapter
from integrations.xiaohongshu.storage import SourceLedger


class ZhihuPipeline:
    def __init__(self, adapter: ZhihuAdapter, ledger: SourceLedger, request_delay: float = 1.0):
        self.adapter = adapter
        self.ledger = ledger
        self.request_delay = max(1.0, float(request_delay))

    async def collect_search(self, query: str, limit: int = 20, fetch_details: bool = True) -> dict:
        if not 1 <= int(limit) <= 50:
            raise ValueError("limit must be between 1 and 50")
        run_id = self.ledger.start_run("zhihu_search", query, {"limit": limit, "fetch_details": fetch_details})
        found = saved = 0
        errors: list[str] = []
        try:
            result = await self.adapter.search(query, limit=limit)
            for item in result.get("results", []):
                found += 1
                saved += int(self.ledger.upsert_document(item))
                if fetch_details:
                    await asyncio.sleep(self.request_delay)
                    try:
                        doc = await self.adapter.fetch_document(item["url"])
                        if doc.get("access_status") == "full_text_read":
                            normalized = dict(item)
                            normalized.update({k: doc.get(k) for k in ("title", "author", "published_at", "access_status", "metadata", "engagement")})
                            self.ledger.upsert_document(normalized, doc.get("content"))
                        else:
                            errors.append(f"{item.get('url')}: {doc.get('access_status', 'fetch_failed')}")
                    except Exception as exc:
                        errors.append(f"{item.get('url')}: {type(exc).__name__}: {str(exc)[:180]}")
            status = "success" if found and not errors else "partial" if found else result.get("status", "empty")
            self.ledger.finish_run(run_id, status, found, saved, "; ".join(errors)[:500] or None)
            return {"run_id": run_id, "status": status, "items_found": found,
                    "new_documents": saved, "errors": errors, "database": str(self.ledger.path)}
        except Exception as exc:
            self.ledger.finish_run(run_id, "failed", found, saved, str(exc))
            raise
