"""Local stdio MCP server exposing Open Intelligence social connectors."""
from __future__ import annotations
from typing import Any
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel
from .adapter import XiaohongshuAdapter
from .pipeline import XiaohongshuPipeline
from .storage import SourceLedger

class XHSNoteDocument(BaseModel):
    platform: str
    url: str
    title: str | None = None
    author: str | None = None
    published_at: str | None = None
    content: str | None = None
    access_status: str
    comments: list[dict[str, Any]] = []
    metadata: dict[str, Any] = {}

mcp = FastMCP("OpenIntelligence-Research", host="0.0.0.0", streamable_http_path="/", stateless_http=True, json_response=True)

@mcp.tool()
async def xhs_search_notes(query: str, limit: int = 20, cursor: str = "") -> dict:
    """Search public Xiaohongshu notes by keyword."""
    adapter = XiaohongshuAdapter()
    try: return await adapter.search(query, limit=limit, cursor=cursor or None)
    finally: await adapter.aclose()

@mcp.tool()
async def xhs_search_users(query: str, limit: int = 10, page: int = 1) -> dict:
    """Search public Xiaohongshu creator profiles."""
    adapter = XiaohongshuAdapter()
    try: return await adapter.search_users(query, limit=limit, page=page)
    finally: await adapter.aclose()

@mcp.tool()
async def xhs_fetch_note(url: str, include_comments: bool = False) -> XHSNoteDocument:
    """Fetch a Xiaohongshu note detail by its original URL."""
    adapter = XiaohongshuAdapter()
    try: return XHSNoteDocument.model_validate(await adapter.fetch_document(url, include_comments=include_comments))
    finally: await adapter.aclose()

@mcp.tool()
async def xhs_fetch_comments(url: str, max_top_level: int = 50, max_replies_per_comment: int = 10, max_top_pages: int = 3) -> dict:
    """Fetch bounded top-level comments and nested replies for a note URL."""
    adapter = XiaohongshuAdapter()
    try: return await adapter.fetch_comments(url, max_top_level=max_top_level, max_replies_per_comment=max_replies_per_comment, max_top_pages=max_top_pages)
    finally: await adapter.aclose()

@mcp.tool()
async def xhs_fetch_user_profile(url: str) -> dict:
    """Fetch a public Xiaohongshu creator profile."""
    adapter = XiaohongshuAdapter()
    try: return await adapter.fetch_user_profile(url)
    finally: await adapter.aclose()

@mcp.tool()
async def xhs_fetch_user_notes(url: str, max_notes: int = 60) -> dict:
    """Fetch a bounded number of public notes from a creator profile URL."""
    adapter = XiaohongshuAdapter()
    try: return await adapter.fetch_user_notes(url, max_notes=max_notes)
    finally: await adapter.aclose()

@mcp.tool()
async def xhs_collect_search(query: str, limit: int = 20, fetch_details: bool = True, include_comments: bool = False, max_comment_pages: int = 2) -> dict:
    """Collect a bounded Xiaohongshu search into the local SQLite ledger."""
    adapter, ledger = XiaohongshuAdapter(), SourceLedger()
    try: return await XiaohongshuPipeline(adapter, ledger).collect_search(query, limit=limit, fetch_details=fetch_details, include_comments=include_comments, max_comment_pages=max_comment_pages)
    finally:
        ledger.close(); await adapter.aclose()

@mcp.tool()
async def xhs_collect_user(url: str, max_notes: int = 60, fetch_details: bool = True, include_comments: bool = False) -> dict:
    """Collect a public Xiaohongshu creator and recent notes."""
    adapter, ledger = XiaohongshuAdapter(), SourceLedger()
    try: return await XiaohongshuPipeline(adapter, ledger).collect_user(url, max_notes=max_notes, fetch_details=fetch_details, include_comments=include_comments)
    finally:
        ledger.close(); await adapter.aclose()

@mcp.tool()
async def zhihu_search(query: str, limit: int = 20, kinds: list[str] | None = None) -> dict:
    """Search Zhihu questions and column articles. Read-only; uses the local Zhihu login profile."""
    from integrations.zhihu.adapter import ZhihuAdapter
    adapter = ZhihuAdapter()
    try:
        selected = tuple(kinds or ["question", "article"])
        if not set(selected).issubset({"question", "article"}): raise ValueError("kinds may contain only question and article")
        return await adapter.search(query, limit=limit, kinds=selected)
    finally: await adapter.aclose()

@mcp.tool()
async def zhihu_fetch_document(url: str) -> dict:
    """Read a Zhihu answer, question, or column article as Markdown."""
    from integrations.zhihu.adapter import ZhihuAdapter
    adapter = ZhihuAdapter()
    try: return await adapter.fetch_document(url)
    finally: await adapter.aclose()

@mcp.tool()
async def zhihu_search_users(query: str, limit: int = 10) -> dict:
    """Search Zhihu users by name or keyword."""
    from integrations.zhihu.adapter import ZhihuAdapter
    adapter = ZhihuAdapter()
    try: return await adapter.search_users(query, limit=limit)
    finally: await adapter.aclose()

@mcp.tool()
async def zhihu_fetch_user_profile(url: str) -> dict:
    """Fetch a public Zhihu user profile."""
    from integrations.zhihu.adapter import ZhihuAdapter
    adapter = ZhihuAdapter()
    try: return await adapter.fetch_user_profile(url)
    finally: await adapter.aclose()

@mcp.tool()
async def zhihu_collect_search(query: str, limit: int = 20, fetch_details: bool = True) -> dict:
    """Collect Zhihu search results and optionally full text into the shared SQLite ledger."""
    from integrations.zhihu.adapter import ZhihuAdapter
    from integrations.zhihu.pipeline import ZhihuPipeline
    adapter, ledger = ZhihuAdapter(), SourceLedger()
    try: return await ZhihuPipeline(adapter, ledger).collect_search(query, limit=limit, fetch_details=fetch_details)
    finally:
        ledger.close(); await adapter.aclose()

@mcp.tool()
async def reddit_search_posts(query: str, limit: int = 20, subreddit: str = "all",
                              sort: str = "relevance", time_filter: str = "all") -> dict:
    """Search public Reddit posts through the official OAuth Data API (read-only)."""
    from integrations.reddit.adapter import RedditAdapter
    adapter = RedditAdapter()
    try: return await adapter.search(query, limit=limit, subreddit=subreddit, sort=sort, time_filter=time_filter)
    finally: await adapter.aclose()

@mcp.tool()
async def reddit_fetch_post(url: str, max_comments: int = 100) -> dict:
    """Fetch a Reddit post and a bounded set of comments by permalink."""
    from integrations.reddit.adapter import RedditAdapter
    adapter = RedditAdapter()
    try: return await adapter.fetch_post(url, max_comments=max_comments)
    finally: await adapter.aclose()

@mcp.tool()
async def reddit_fetch_user_profile(username: str) -> dict:
    """Fetch a public Reddit user profile by username."""
    from integrations.reddit.adapter import RedditAdapter
    adapter = RedditAdapter()
    try: return await adapter.fetch_user_profile(username)
    finally: await adapter.aclose()

@mcp.tool()
async def reddit_collect_search(query: str, limit: int = 20, subreddit: str = "all",
                               sort: str = "relevance", time_filter: str = "all",
                               fetch_details: bool = True, max_comments: int = 0) -> dict:
    """Collect bounded Reddit posts, optional text and comments into the shared SQLite ledger."""
    from integrations.reddit.adapter import RedditAdapter
    from integrations.reddit.pipeline import RedditPipeline
    adapter, ledger = RedditAdapter(), SourceLedger()
    try: return await RedditPipeline(adapter, ledger).collect_search(query, limit=limit,
        subreddit=subreddit, sort=sort, time_filter=time_filter,
        fetch_details=fetch_details, max_comments=max_comments)
    finally:
        ledger.close(); await adapter.aclose()

@mcp.tool()
async def research_search(source: str, query: str, limit: int = 20) -> dict:
    """Search a registered Open Intelligence source using the unified connector interface."""
    from integrations.registry import registry
    return await registry.search(source, query, limit=limit)

@mcp.tool()
async def research_collect(source: str, query: str, limit: int = 20, include_comments: bool = False) -> dict:
    """Collect a query from a registered source into the shared research ledger."""
    from integrations.registry import registry
    return await registry.collect(source, query, limit=limit, include_comments=include_comments)

@mcp.tool()
def xhs_ledger_stats() -> dict:
    """Return local Source Ledger counts without exposing credentials."""
    ledger = SourceLedger()
    try: return {"database": str(ledger.path), "counts": ledger.counts(), "recent_runs": ledger.list_runs(10)}
    finally: ledger.close()

def main():
    import os
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    os.environ.setdefault("ZHIHU_CLI_HOME", str(root / "data" / "zhihu-cli"))
    from dotenv import load_dotenv
    load_dotenv(root / ".env", override=False)
    mcp.run(transport="stdio")

if __name__ == "__main__": main()
