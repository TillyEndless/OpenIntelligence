"""Read-only Zhihu connector backed by the MIT-licensed zhihu-toolkit library.

All network work is executed in worker threads because the upstream public API
is synchronous. CAPTCHA and anti-bot challenge handling is explicitly disabled.
"""
from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import urlparse

PLATFORM = "zhihu"
ALLOWED_HOSTS = {"www.zhihu.com", "zhuanlan.zhihu.com"}
ANSWER_RE = re.compile(r"/answer/(\d+)(?:/|$)")
QUESTION_RE = re.compile(r"/question/(\d+)(?:/answer/(\d+))?(?:/|$)")
ARTICLE_RE = re.compile(r"/(?:p|articles)/(\d+)(?:/|$)")
PROFILE_RE = re.compile(r"/people/([A-Za-z0-9_-]+)(?:/|$)")


def _valid_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS and not parsed.username and not parsed.password


def _timestamp(value: Any) -> str | None:
    if value in (None, "", 0):
        return None
    return str(value)


def _safe_error(exc: Exception) -> str:
    message = str(exc)
    message = re.sub(r"https?://[^\s<>\"]+", lambda match: match.group(0).split("?", 1)[0], message)
    return f"{type(exc).__name__}: {message[:220]}"


def _error_status(exc: Exception) -> str:
    message = str(exc).lower()
    if "need_login" in message or "signin" in message or "account verification" in message:
        return "auth_required"
    if "risk control" in message or "captcha" in message or "403" in message:
        return "blocked"
    return "error"


def _disable_automatic_challenges(session: Any) -> None:
    """Fail closed: do not solve CAPTCHA or EO_Bot challenges automatically."""
    session.disabled_challenges = {"captcha", "eo_bot"}


def _normalise_result(item: dict[str, Any], query: str) -> dict[str, Any]:
    kind = str(item.get("type") or "unknown")
    item_id = str(item.get("id") or "")
    stats = item.get("stats") if isinstance(item.get("stats"), dict) else {}
    vote_count = item.get("voteup_count", stats.get("voteup_count", item.get("vote", 0)))
    comment_count = item.get("comment_count", stats.get("comment_count", item.get("comment", 0)))
    return {
        "source_id": f"zhihu:{kind}:{item_id or item.get('url', '')}",
        "platform": PLATFORM,
        "query_id": query,
        "url": item.get("url", ""),
        "title": item.get("title") or item.get("name") or "",
        "author": (item.get("author") or {}).get("name") if isinstance(item.get("author"), dict) else item.get("author"),
        "published_at": _timestamp(item.get("created_time") or item.get("created")),
        "snippet": item.get("excerpt") or item.get("description") or "",
        "access_status": "metadata_only",
        "independence_group": f"zhihu:{kind}:{item_id}" if item_id else None,
        "engagement": {"voteup_count": vote_count, "comment_count": comment_count,
                       "answer_count": item.get("answer_count"), "follower_count": item.get("follower_count")},
        "metadata": {"kind": kind, "updated_at": _timestamp(item.get("updated_time")),
                     "raw_fields": {k: v for k, v in item.items() if k not in {"content", "raw"}}},
    }


def _search_sync(query: str, limit: int, kinds: tuple[str, ...]) -> dict[str, Any]:
    from zhihu_cli.api import direct_sessions, rate_limit
    from zhihu_cli.content.handlers import search as search_handlers
    from zhihu_cli.output import set_json_mode

    set_json_mode(True)
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    with direct_sessions(captcha_handler="ignore", configure=(_disable_automatic_challenges,)), rate_limit(1.0):
        for kind in kinds:
            try:
                if kind == "question":
                    items = search_handlers.search_questions(query, limit=min(20, limit), max_items=limit)
                elif kind == "article":
                    items = search_handlers.search_articles(query, limit=min(20, limit), max_items=limit)
                else:
                    continue
                results.extend(_normalise_result(item, query) for item in items if item.get("url"))
            except Exception as exc:
                errors.append(f"{kind}: {_safe_error(exc)}")
    unique: dict[str, dict[str, Any]] = {}
    for item in results:
        unique.setdefault(item["source_id"], item)
    items = list(unique.values())[:limit]
    status = "success" if items and not errors else "partial" if items else "empty"
    if not items and errors:
        joined = " ".join(errors).lower()
        status = "auth_required" if "account verification" in joined or "signin" in joined else "blocked" if "risk control" in joined or "captcha" in joined else "error"
    return {"platform": PLATFORM, "query": query, "status": status, "results": items,
            "next_cursor": None, "errors": errors,
            "pagination_note": "The upstream search API is bounded by max_items; offset cursors are not exposed by its public wrapper."}


def _fetch_sync(url: str) -> dict[str, Any]:
    from zhihu_cli.api import direct_sessions, rate_limit, scrape_answer_page, scrape_article, scrape_question_data

    path = urlparse(url).path
    answer = ANSWER_RE.search(path)
    question = QUESTION_RE.search(path)
    article = ARTICLE_RE.search(path)
    with direct_sessions(captcha_handler="ignore", configure=(_disable_automatic_challenges,)), rate_limit(1.0):
        if answer:
            metadata, content = scrape_answer_page(url)
            kind, item_id = "answer", answer.group(1)
            title, author = metadata.get("title"), metadata.get("author")
            published = metadata.get("created_time")
            engagement = {"voteup_count": metadata.get("vote"), "comment_count": metadata.get("comment")}
        elif question and not question.group(2):
            metadata, content = scrape_question_data(url)
            kind, item_id = "question", question.group(1)
            title, author = metadata.get("title"), (metadata.get("author") or {}).get("name")
            published = metadata.get("created_time")
            engagement = {"answer_count": metadata.get("answer_count"), "comment_count": metadata.get("comment_count")}
        elif article:
            metadata, content = scrape_article(url)
            kind, item_id = "article", article.group(1)
            title, author = metadata.get("title"), (metadata.get("author") or {}).get("name")
            published = metadata.get("created_time")
            engagement = metadata.get("stats") or {}
        else:
            raise ValueError("Supported URLs: Zhihu answer, question, or column article.")
    return {
        "source_id": f"zhihu:{kind}:{item_id}", "platform": PLATFORM, "url": url,
        "title": title or "", "author": author, "published_at": _timestamp(published),
        "content": content or "", "access_status": "full_text_read" if content and content.strip() else "metadata_only",
        "comments": [], "engagement": engagement,
        "metadata": {"kind": kind, "upstream": metadata, "comment_collection": "not_enabled_in_v1"},
    }


def _search_users_sync(query: str, limit: int) -> dict[str, Any]:
    from zhihu_cli.api import direct_sessions, rate_limit
    from zhihu_cli.content.handlers.search import search_users
    from zhihu_cli.output import set_json_mode
    set_json_mode(True)
    with direct_sessions(captcha_handler="ignore", configure=(_disable_automatic_challenges,)), rate_limit(1.0):
        users = search_users(query, limit=min(20, limit), max_items=limit)
    results = []
    for item in users:
        url = item.get("url", "")
        if not _valid_url(url):
            continue
        results.append({"source_id": f"zhihu:user:{item.get('id') or url}", "platform": PLATFORM,
                        "url": url, "title": item.get("name", ""), "author": item.get("name", ""),
                        "snippet": item.get("headline", ""), "access_status": "metadata_only",
                        "engagement": {"follower_count": item.get("follower_count"),
                                       "answer_count": item.get("answer_count"),
                                       "voteup_count": item.get("voteup_count")},
                        "metadata": {"kind": "user", "url_token": item.get("url_token")}})
    return {"platform": PLATFORM, "query": query, "status": "success" if results else "empty",
            "results": results[:limit], "next_cursor": None}


def _profile_sync(url: str) -> dict[str, Any]:
    from zhihu_cli.api import direct_sessions, fetch_member_profile, rate_limit
    match = PROFILE_RE.search(urlparse(url).path)
    if not _valid_url(url) or not match:
        raise ValueError("Expected a Zhihu profile URL: https://www.zhihu.com/people/<url_token>")
    with direct_sessions(captcha_handler="ignore", configure=(_disable_automatic_challenges,)), rate_limit(1.0):
        profile = fetch_member_profile(match.group(1))
    if not profile:
        return {"platform": PLATFORM, "url": url, "status": "unavailable", "profile": None,
                "error": "Profile unavailable; it may be private, deleted, or blocked by authentication/risk control."}
    return {"platform": PLATFORM, "url": url, "status": "success", "profile": profile}


class ZhihuAdapter:
    """Read-only async adapter around zhihu-toolkit's stable and search APIs."""

    async def search(self, query: str, limit: int = 20, cursor: str | None = None,
                     kinds: tuple[str, ...] = ("question", "article")) -> dict[str, Any]:
        if not query.strip():
            raise ValueError("query is required")
        if not 1 <= int(limit) <= 50:
            raise ValueError("limit must be between 1 and 50")
        if cursor:
            raise ValueError("Zhihu upstream search does not expose resumable offset cursors yet")
        return await asyncio.to_thread(_search_sync, query.strip(), int(limit), tuple(kinds))

    async def search_users(self, query: str, limit: int = 10) -> dict[str, Any]:
        if not query.strip():
            raise ValueError("query is required")
        if not 1 <= int(limit) <= 30:
            raise ValueError("limit must be between 1 and 30")
        try:
            return await asyncio.to_thread(_search_users_sync, query.strip(), int(limit))
        except Exception as exc:
            return {"platform": PLATFORM, "query": query, "status": _error_status(exc),
                    "results": [], "next_cursor": None, "error": _safe_error(exc)}

    async def fetch_document(self, url: str, include_comments: bool = False) -> dict[str, Any]:
        if not _valid_url(url):
            raise ValueError("Only HTTPS Zhihu answer, question, and column article URLs are supported")
        try:
            result = await asyncio.to_thread(_fetch_sync, url)
        except Exception as exc:
            return {"platform": PLATFORM, "url": url, "access_status": _error_status(exc), "error": _safe_error(exc)}
        if include_comments:
            result["metadata"]["comment_collection"] = "not_enabled_in_v1; bounded reply traversal is not available in upstream API"
        return result

    async def fetch_user_profile(self, url: str) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(_profile_sync, url)
        except Exception as exc:
            return {"platform": PLATFORM, "url": url, "status": _error_status(exc), "error": _safe_error(exc)}

    async def aclose(self) -> None:
        return None
