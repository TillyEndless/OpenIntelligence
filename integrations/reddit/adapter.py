"""Read-only Reddit connector using the official OAuth Data API via Async PRAW."""
from __future__ import annotations
import os, re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

PLATFORM = "reddit"
ALLOWED_HOSTS = {"reddit.com", "www.reddit.com", "old.reddit.com", "redd.it"}
POST_RE = re.compile(r"/(?:r/[^/]+/comments|comments)/([a-z0-9]+)(?:/|$)", re.I)

def _valid_post_url(url: str) -> bool:
    p = urlparse(url)
    if p.scheme != "https" or p.hostname not in ALLOWED_HOSTS or p.username or p.password:
        return False
    if p.hostname == "redd.it":
        return bool(re.fullmatch(r"/[a-z0-9]+/?", p.path, re.I))
    return bool(POST_RE.search(p.path))

def _created(value: Any) -> str | None:
    try: return datetime.fromtimestamp(float(value), timezone.utc).isoformat()
    except (TypeError, ValueError, OSError): return None

def _submission_item(post: Any, query: str = "") -> dict[str, Any]:
    return {
        "source_id": f"reddit:submission:{post.id}", "platform": PLATFORM, "query_id": query,
        "url": f"https://www.reddit.com{post.permalink}", "title": post.title,
        "author": str(post.author) if post.author else None, "published_at": _created(post.created_utc),
        "snippet": (post.selftext or "")[:500], "access_status": "metadata_only",
        "independence_group": f"reddit:submission:{post.id}",
        "engagement": {"score": post.score, "upvote_ratio": post.upvote_ratio, "comment_count": post.num_comments},
        "metadata": {"kind": "submission", "subreddit": str(post.subreddit),
            "subreddit_subscribers": getattr(post.subreddit, "subscribers", None),
            "is_self": post.is_self, "link_flair_text": post.link_flair_text, "over_18": post.over_18,
            "spoiler": post.spoiler, "locked": post.locked, "stickied": post.stickied,
            "permalink": post.permalink, "domain": post.domain,
            "url_overridden_by_dest": getattr(post, "url_overridden_by_dest", None)}}

class RedditAdapter:
    def __init__(self):
        self.client_id = os.getenv("REDDIT_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("REDDIT_CLIENT_SECRET", "").strip()
        self.user_agent = os.getenv("REDDIT_USER_AGENT", "").strip()
        self._reddit = None

    def _credentials_ready(self):
        return bool(self.client_id and self.client_secret and self.user_agent)

    async def _client(self):
        if not self._credentials_ready():
            raise RuntimeError("Reddit OAuth credentials missing. Configure REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, and REDDIT_USER_AGENT in .env.")
        if self._reddit is None:
            import asyncpraw
            self._reddit = asyncpraw.Reddit(client_id=self.client_id, client_secret=self.client_secret,
                user_agent=self.user_agent, ratelimit_seconds=5, timeout=30)
            self._reddit.read_only = True
        return self._reddit

    async def search(self, query: str, limit: int = 20, subreddit: str = "all",
                     sort: str = "relevance", time_filter: str = "all") -> dict[str, Any]:
        if not query.strip(): raise ValueError("query is required")
        if not 1 <= int(limit) <= 50: raise ValueError("limit must be between 1 and 50")
        if sort not in {"relevance", "hot", "top", "new", "comments"}: raise ValueError("unsupported sort")
        if time_filter not in {"all", "hour", "day", "week", "month", "year"}: raise ValueError("unsupported time_filter")
        if not re.fullmatch(r"[A-Za-z0-9_+.-]{1,50}", subreddit): raise ValueError("invalid subreddit")
        try:
            reddit = await self._client()
            community = await reddit.subreddit(subreddit)
            results = []
            async for post in community.search(query.strip(), sort=sort, time_filter=time_filter, limit=limit):
                results.append(_submission_item(post, query.strip()))
            return {"platform": PLATFORM, "query": query, "status": "success" if results else "empty",
                    "results": results, "next_cursor": None,
                    "pagination_note": "V1 uses bounded Reddit search results; resumable pagination is not exposed."}
        except Exception as exc:
            return {"platform": PLATFORM, "query": query, "status": self._status(exc),
                    "results": [], "next_cursor": None, "error": self._safe_error(exc)}

    async def fetch_post(self, url: str, max_comments: int = 100) -> dict[str, Any]:
        if not _valid_post_url(url): raise ValueError("Expected a Reddit post URL")
        if not 0 <= int(max_comments) <= 200: raise ValueError("max_comments must be between 0 and 200")
        try:
            reddit = await self._client()
            match = POST_RE.search(urlparse(url).path)
            post = await reddit.submission(id=match.group(1))
            await post.load()
            item = _submission_item(post)
            comments = []
            if max_comments:
                await post.comments.replace_more(limit=0)
                for comment in post.comments.list()[:max_comments]:
                    comments.append({"id": comment.id, "author": str(comment.author) if comment.author else None,
                        "content": comment.body, "score": comment.score, "published_at": _created(comment.created_utc),
                        "parent_id": comment.parent_id, "depth": comment.depth})
            item.update({"content": post.selftext or "", "access_status": "full_text_read", "comments": comments,
                "metadata": {**item["metadata"], "selftext_html_available": bool(post.selftext_html),
                    "is_deleted": bool(post.selftext == "[deleted]"), "is_removed": bool(post.selftext == "[removed]")}})
            return item
        except Exception as exc:
            return {"platform": PLATFORM, "url": url, "access_status": self._status(exc), "error": self._safe_error(exc)}

    async def search_users(self, query: str, limit: int = 10) -> dict[str, Any]:
        return {"platform": PLATFORM, "query": query, "status": "unsupported", "results": [],
                "note": "Global Reddit user search is not exposed by the supported Data API connector."}

    async def fetch_user_profile(self, username: str) -> dict[str, Any]:
        if not re.fullmatch(r"[A-Za-z0-9_-]{3,20}", username): raise ValueError("invalid Reddit username")
        try:
            reddit = await self._client()
            user = await reddit.redditor(username)
            await user.load()
            return {"platform": PLATFORM, "status": "success", "profile": {
                "username": user.name, "url": f"https://www.reddit.com/user/{user.name}/",
                "created_at": _created(user.created_utc), "comment_karma": user.comment_karma,
                "link_karma": user.link_karma, "is_gold": user.is_gold, "is_mod": user.is_mod,
                "has_verified_email": getattr(user, "has_verified_email", None)}}
        except Exception as exc:
            return {"platform": PLATFORM, "username": username, "status": self._status(exc), "error": self._safe_error(exc)}

    @staticmethod
    def _status(exc: Exception) -> str:
        name, message = type(exc).__name__.lower(), str(exc).lower()
        if "invalid_grant" in message or "invalid client" in message or "unauthorized" in message: return "auth_error"
        if "forbidden" in name or "403" in message: return "forbidden"
        if "notfound" in name or "404" in message: return "not_found"
        if "ratelimit" in name or "429" in message: return "rate_limited"
        return "error"

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        message = re.sub(r"https?://[^\s<>\"]+", lambda m: m.group(0).split("?", 1)[0], str(exc))
        for secret in (os.getenv("REDDIT_CLIENT_SECRET", ""), os.getenv("REDDIT_CLIENT_ID", "")):
            if secret: message = message.replace(secret, "[REDACTED]")
        return f"{type(exc).__name__}: {message[:220]}"

    async def aclose(self):
        if self._reddit is not None:
            await self._reddit.close()
            self._reddit = None
