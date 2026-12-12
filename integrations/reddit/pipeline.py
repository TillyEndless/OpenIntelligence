"""Bounded Reddit search-to-ledger workflow."""
from __future__ import annotations
import asyncio

class RedditPipeline:
    def __init__(self, adapter, ledger, request_delay: float = 0.2):
        self.adapter, self.ledger = adapter, ledger
        self.request_delay = max(0.2, float(request_delay))

    async def collect_search(self, query: str, limit: int = 20, subreddit: str = "all",
            sort: str = "relevance", time_filter: str = "all", fetch_details: bool = True,
            max_comments: int = 0) -> dict:
        if not 1 <= int(limit) <= 50: raise ValueError("limit must be between 1 and 50")
        run_id = self.ledger.start_run("reddit_search", query, {"limit": limit, "subreddit": subreddit,
            "sort": sort, "time_filter": time_filter, "fetch_details": fetch_details, "max_comments": max_comments})
        found = saved = 0
        errors = []
        try:
            response = await self.adapter.search(query, limit=limit, subreddit=subreddit, sort=sort, time_filter=time_filter)
            if response.get("status") not in {"success", "empty"}:
                errors.append(response.get("error") or response.get("status"))
            for item in response.get("results", []):
                found += 1
                saved += int(self.ledger.upsert_document(item))
                if fetch_details:
                    await asyncio.sleep(self.request_delay)
                    doc = await self.adapter.fetch_post(item["url"], max_comments=max_comments)
                    if doc.get("access_status") == "full_text_read":
                        self.ledger.upsert_document(doc, doc.get("content"))
                        if doc.get("comments"): self.ledger.save_comments(doc["source_id"], doc["comments"])
                    else: errors.append(f"{item['url']}: {doc.get('access_status', 'fetch_failed')}")
            status = "success" if found and not errors else "partial" if found else response.get("status", "empty")
            self.ledger.finish_run(run_id, status, found, saved, "; ".join(errors)[:500] or None)
            return {"run_id": run_id, "status": status, "items_found": found,
                    "new_documents": saved, "errors": errors, "database": str(self.ledger.path)}
        except Exception as exc:
            self.ledger.finish_run(run_id, "failed", found, saved, str(exc))
            raise
