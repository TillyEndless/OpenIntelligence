"""stdio MCP server exposing the Open Intelligence Xiaohongshu connector."""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel
from typing import Any

from .adapter import XiaohongshuAdapter
from .pipeline import XiaohongshuPipeline
from .storage import SourceLedger

class XHSNoteDocument(BaseModel):
    """Stable structured output schema for xhs_fetch_note."""
    platform: str
    url: str
    title: str | None = None
    author: str | None = None
    published_at: str | None = None
    content: str | None = None
    access_status: str
    comments: list[dict[str, Any]] = []
    metadata: dict[str, Any] = {}


mcp = FastMCP("OpenIntelligence-Research", host="0.0.0.0", streamable_http_path="/",
              stateless_http=True, json_response=True)


@mcp.tool()
async def xhs_search_notes(query: str, limit: int = 20, cursor: str = "") -> dict:
    """Search public Xiaohongshu notes by keyword. Returns normalized note metadata and pagination cursor."""
    adapter = XiaohongshuAdapter()
    try:
        return await adapter.search(query, limit=limit, cursor=cursor or None)
    finally:
        await adapter.aclose()


@mcp.tool()
async def xhs_search_users(query: str, limit: int = 10, page: int = 1) -> dict:
    """Search public Xiaohongshu creator profiles. Returns profile URLs and public counters."""
    adapter = XiaohongshuAdapter()
    try:
        return await adapter.search_users(query, limit=limit, page=page)
    finally:
        await adapter.aclose()


@mcp.tool()
async def xhs_fetch_note(url: str, include_comments: bool = False) -> XHSNoteDocument:
    """Fetch a Xiaohongshu note detail by its original URL; returns a structured document record."""
    adapter = XiaohongshuAdapter()
    try:
        result = await adapter.fetch_document(url, include_comments=include_comments)
        return XHSNoteDocument.model_validate(result)
    finally:
        await adapter.aclose()


@mcp.tool()
async def xhs_fetch_comments(url: str, max_top_level: int = 50,
                             max_replies_per_comment: int = 10,
                             max_top_pages: int = 3) -> dict:
    """Fetch bounded top-level comments and nested replies for a note URL."""
    adapter = XiaohongshuAdapter()
    try:
        return await adapter.fetch_comments(url, max_top_level=max_top_level,
                                             max_replies_per_comment=max_replies_per_comment,
                                             max_top_pages=max_top_pages)
    finally:
        await adapter.aclose()


@mcp.tool()
async def xhs_fetch_user_profile(url: str) -> dict:
    """Fetch a public Xiaohongshu creator profile."""
    adapter = XiaohongshuAdapter()
    try:
        return await adapter.fetch_user_profile(url)
    finally:
        await adapter.aclose()


@mcp.tool()
async def xhs_fetch_user_notes(url: str, max_notes: int = 60) -> dict:
    """Fetch a bounded number of public notes from a creator profile URL."""
    adapter = XiaohongshuAdapter()
    try:
        return await adapter.fetch_user_notes(url, max_notes=max_notes)
    finally:
        await adapter.aclose()


@mcp.tool()
async def xhs_collect_search(query: str, limit: int = 20,
                             fetch_details: bool = True,
                             include_comments: bool = False,
                             max_comment_pages: int = 2) -> dict:
    """Run a sequential keyword collection workflow and persist records to the local SQLite Source Ledger."""
    adapter, ledger = XiaohongshuAdapter(), SourceLedger()
    try:
        return await XiaohongshuPipeline(adapter, ledger).collect_search(
            query, limit=limit, fetch_details=fetch_details,
            include_comments=include_comments, max_comment_pages=max_comment_pages)
    finally:
        ledger.close()
        await adapter.aclose()


@mcp.tool()
async def xhs_collect_user(url: str, max_notes: int = 60,
                           fetch_details: bool = True,
                           include_comments: bool = False) -> dict:
    """Collect a public creator profile and recent notes into the local SQLite Source Ledger."""
    adapter, ledger = XiaohongshuAdapter(), SourceLedger()
    try:
        return await XiaohongshuPipeline(adapter, ledger).collect_user(
            url, max_notes=max_notes, fetch_details=fetch_details,
            include_comments=include_comments)
    finally:
        ledger.close()
        await adapter.aclose()


@mcp.tool()
async def research_search(source: str, query: str, limit: int = 20) -> dict:
    """Search a registered Open Intelligence source using the unified connector interface."""
    from integrations.registry import registry
    return await registry.search(source, query, limit=limit)


@mcp.tool()
async def research_collect(source: str, query: str, limit: int = 20,
                           include_comments: bool = False) -> dict:
    """Collect a query from a registered source and persist it to the research ledger."""
    from integrations.registry import registry
    return await registry.collect(source, query, limit=limit, include_comments=include_comments)


@mcp.tool()
def xhs_ledger_stats() -> dict:
    """Return local Source Ledger counts without exposing credentials."""
    ledger = SourceLedger()
    try:
        return {"database": str(ledger.path), "counts": ledger.counts(),
                "recent_runs": ledger.list_runs(10)}
    finally:
        ledger.close()


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
