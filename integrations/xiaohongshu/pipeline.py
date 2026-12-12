"""Sequential, bounded Xiaohongshu collection workflows."""
from __future__ import annotations
import asyncio, uuid
from datetime import datetime, timezone
from typing import Any
from .storage import SourceLedger

class XiaohongshuPipeline:
    def __init__(self, adapter, ledger: SourceLedger | None = None, request_delay: float = 1.0):
        self.adapter = adapter
        self.ledger = ledger or SourceLedger()
        self.request_delay = max(0.5, min(float(request_delay), 5.0))

    async def collect_search(self, query: str, limit: int = 20, fetch_details: bool = True,
                             include_comments: bool = False, max_comment_pages: int = 2):
        limit = max(1, min(int(limit), 100))
        run_id = self.ledger.start_run("keyword_search", query, {
            "limit": limit, "fetch_details": fetch_details, "include_comments": include_comments})
        found = saved = 0
        errors = []
        cursor = None
        try:
            while found < limit:
                page_limit = min(20, limit - found)
                response = await self.adapter.search(query, limit=page_limit, cursor=cursor)
                page = int((cursor or "1").split(":")[0])
                query_id = str(uuid.uuid4())
                self.ledger.record_query(run_id, query_id, query, page, response["status"],
                                         len(response.get("results") or []), response.get("error"))
                if response["status"] not in {"success", "empty"}:
                    errors.append(response.get("error") or response["status"])
                    break
                items = response.get("results") or []
                found += len(items)
                for item in items:
                    is_new = self.ledger.upsert_document(item)
                    saved += int(is_new)
                    if fetch_details:
                        await asyncio.sleep(self.request_delay)
                        doc = await self.adapter.fetch_document(item["url"], include_comments=False)
                        if doc.get("access_status") in {"full_text_read","partial_text_read"}:
                            normalized = dict(item)
                            normalized.update({
                                "title": doc.get("title") or item.get("title"),
                                "author": doc.get("author") or item.get("author"),
                                "published_at": doc.get("published_at") or item.get("published_at"),
                                "access_status": doc.get("access_status"),
                                "metadata": {**(item.get("metadata") or {}), **(doc.get("metadata") or {})},
                            })
                            self.ledger.upsert_document(normalized, doc.get("content"))
                            self.ledger.save_media(item["source_id"], (item.get("metadata") or {}).get("media_assets") or [])
                            if include_comments:
                                comments = await self.adapter.fetch_comments(
                                    item["url"], max_top_level=100, max_top_pages=max_comment_pages,
                                    max_replies_per_comment=20, include_replies=True)
                                if comments.get("status") == "success":
                                    self.ledger.save_comments(item["source_id"], comments.get("comments") or [])
                    await asyncio.sleep(self.request_delay)
                cursor = response.get("next_cursor")
                if not cursor or not items:
                    break
            status = "partial" if errors and found else "error" if errors else "success" if found else "empty"
            self.ledger.finish_run(run_id, status, found, saved, "; ".join(errors) if errors else None)
            return {"run_id": run_id, "status": status, "items_found": found,
                    "new_documents": saved, "errors": errors, "database": str(self.ledger.path)}
        except Exception as exc:
            self.ledger.finish_run(run_id, "failed", found, saved, str(exc))
            raise

    async def collect_user(self, user_url: str, max_notes: int = 60,
                           fetch_details: bool = True, include_comments: bool = False):
        run_id = self.ledger.start_run("user_collection", user_url, {
            "max_notes": max_notes, "fetch_details": fetch_details, "include_comments": include_comments})
        try:
            profile = await self.adapter.fetch_user_profile(user_url)
            if profile.get("access_status") not in {"blocked","auth_required"}:
                self.ledger.upsert_profile(profile)
            notes = await self.adapter.fetch_user_notes(user_url, max_notes=max_notes)
            if notes["status"] not in {"success","empty"}:
                self.ledger.finish_run(run_id, notes["status"], 0, 0, notes.get("error"))
                return {"run_id": run_id, "status": notes["status"], "items_found": 0,
                        "new_documents": 0, "error": notes.get("error"), "database": str(self.ledger.path)}
            found = saved = 0
            for item in notes.get("results") or []:
                found += 1
                saved += int(self.ledger.upsert_document(item))
                if fetch_details:
                    await asyncio.sleep(self.request_delay)
                    doc = await self.adapter.fetch_document(item["url"], include_comments=False)
                    if doc.get("access_status") in {"full_text_read","partial_text_read"}:
                        normalized = dict(item)
                        normalized.update({"title": doc.get("title") or item.get("title"),
                                           "author": doc.get("author") or item.get("author"),
                                           "published_at": doc.get("published_at") or item.get("published_at"),
                                           "access_status": doc.get("access_status"),
                                           "metadata": {**item.get("metadata",{}), **doc.get("metadata",{})}})
                        self.ledger.upsert_document(normalized, doc.get("content"))
                        self.ledger.save_media(item["source_id"], (item.get("metadata") or {}).get("media_assets") or [])
                        if include_comments:
                            comments = await self.adapter.fetch_comments(item["url"], include_replies=True)
                            if comments["status"] == "success":
                                self.ledger.save_comments(item["source_id"], comments["comments"])
                    await asyncio.sleep(self.request_delay)
            status = "success" if found else "empty"
            self.ledger.finish_run(run_id, status, found, saved)
            return {"run_id": run_id, "status": status, "items_found": found,
                    "new_documents": saved, "profile_saved": profile.get("access_status") not in {"blocked","auth_required"},
                    "database": str(self.ledger.path)}
        except Exception as exc:
            self.ledger.finish_run(run_id, "failed", 0, 0, str(exc))
            raise
