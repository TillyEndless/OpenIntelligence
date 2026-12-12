"""Open Intelligence Xiaohongshu adapter using upstream Spider_XHS PC read APIs.

Requires a user-supplied Cookie from a normally authenticated session.
QR/SMS login and automated security challenges are deliberately disabled.
"""
from __future__ import annotations
import asyncio, hashlib, os, re, sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

UPSTREAM = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "third_party", "Spider_XHS"))
HOSTS = {"www.xiaohongshu.com", "xiaohongshu.com"}
NOTE_ID = re.compile(r"^[A-Za-z0-9_-]{6,80}$")

@dataclass
class SearchResponse:
    platform: str
    query: str
    status: str
    results: list[dict[str, Any]] = field(default_factory=list)
    next_cursor: str | None = None
    error: str | None = None

@dataclass
class Document:
    platform: str
    url: str
    title: str | None
    author: str | None
    published_at: str | None
    content: str | None
    access_status: str
    comments: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

def _dict(x):
    return x if isinstance(x, dict) else {}

def _hash(x):
    return hashlib.sha256(x.encode()).hexdigest()[:24]

def _card(item):
    return _dict(item.get("note_card")) or item

def _url(item):
    card = _card(item)
    nid = str(item.get("id") or card.get("note_id") or card.get("id") or "")
    if not NOTE_ID.fullmatch(nid):
        return None
    token = str(item.get("xsec_token") or card.get("xsec_token") or "")
    params = {"xsec_source": "pc_search"}
    if token:
        params["xsec_token"] = token
    return f"https://www.xiaohongshu.com/explore/{nid}?{urlencode(params)}"

def _time(card):
    raw = card.get("time") or card.get("publish_time") or card.get("last_update_time")
    if raw is None:
        return None
    try:
        stamp = float(raw)
        if stamp > 10**12:
            stamp /= 1000
        return datetime.fromtimestamp(stamp, timezone.utc).isoformat()
    except (ValueError, TypeError, OSError, OverflowError):
        return None

def _normalize(item, query_id):
    card, url = _card(item), _url(item)
    if not url:
        return None
    user, stats = _dict(card.get("user")), _dict(card.get("interact_info"))
    nid = str(item.get("id") or card.get("note_id") or card.get("id"))
    desc = card.get("desc") or card.get("description")
    return {
        "source_id": "xhs_" + _hash(nid), "platform": "xiaohongshu",
        "query_id": query_id, "url": url,
        "title": str(card.get("display_title") or card.get("title") or "") or None,
        "author": str(user.get("nickname") or user.get("nick_name") or "") or None,
        "published_at": _time(card),
        "snippet": str(desc)[:1200] if desc else None,
        "access_status": "snippet_only",
        "independence_group": "xiaohongshu_note_" + nid,
        "engagement": {
            "likes": stats.get("liked_count") or stats.get("likedCount"),
            "comments": stats.get("comment_count") or stats.get("commentCount"),
            "collects": stats.get("collected_count") or stats.get("collectedCount"),
            "shares": stats.get("share_count") or stats.get("shareCount"),
        },
        "metadata": {"note_id": nid, "note_type": card.get("type"),
                     "xsec_source": "pc_search", "source_backend": "cv-cat/Spider_XHS",
                     "media_assets": [
                         {"media_type": "image", "url": image.get("url_default") or image.get("url_pre") or image.get("url"),
                          "width": image.get("width"), "height": image.get("height")}
                         for image in (card.get("image_list") or []) if isinstance(image, dict)
                         and (image.get("url_default") or image.get("url_pre") or image.get("url"))
                     ]},
    }

def _error_status(message, payload=None):
    s = f"{message or ''} {payload or ''}".lower()
    if any(x in s for x in ("461", "471", "验证码", "风控", "captcha", "verify")):
        return "blocked"
    if any(x in s for x in ("401", "403", "登录", "未登录", "cookie", "web_session")):
        return "auth_required"
    return "error"

class XiaohongshuAdapter:
    platform = "xiaohongshu"

    def __init__(self, cookie=None, *, max_comment_pages=3):
        try:
            from dotenv import load_dotenv
            project_env = Path(UPSTREAM).parent.parent / '.env'
            load_dotenv(dotenv_path=project_env, override=False)
        except ImportError:
            pass
        self.cookie = cookie if cookie is not None else os.getenv("XHS_COOKIE", "")
        self.max_comment_pages = max(1, min(int(max_comment_pages), 5))
        self.auth = self.api = None

    def _client(self):
        if self.api is not None:
            return self.api
        if not self.cookie.strip():
            raise PermissionError("XHS_COOKIE is not configured; supply a Cookie from a normally logged-in account.")
        if not os.path.isdir(UPSTREAM):
            raise RuntimeError("Spider_XHS submodule is missing.")
        if UPSTREAM not in sys.path:
            sys.path.insert(0, UPSTREAM)
        from apis.xhs_pc_apis import XHS_Apis
        from xhs_utils.xhs_pc import XHSPcAuth
        self.auth = XHSPcAuth.from_cookie(self.cookie)
        self.api = XHS_Apis(self.auth)
        # Upstream has an automated QR security challenge path; disable it.
        self.api.risk_qr_verify = lambda *args, **kwargs: False
        return self.api

    @staticmethod
    def _safe_error(exc):
        return str(exc).replace("\n", " ").strip()[:300] or type(exc).__name__

    async def search(self, query, platform="xiaohongshu", time_range=None, limit=20, cursor=None):
        if platform != self.platform:
            return asdict(SearchResponse(self.platform, query, "unsupported", error="Platform mismatch."))
        if not query.strip():
            return asdict(SearchResponse(self.platform, query, "error", error="query must not be empty"))
        if time_range:
            return asdict(SearchResponse(self.platform, query, "unsupported",
                                         error="time_range filtering is not implemented by this adapter."))
        limit = max(1, min(int(limit), 20))
        try:
            if cursor:
                parts = cursor.split(":", 1)
                page, offset = max(1, int(parts[0])), max(0, int(parts[1])) if len(parts) > 1 else 0
            else:
                page, offset = 1, 0
        except ValueError:
            return asdict(SearchResponse(self.platform, query, "error", error="cursor must be page or page:offset"))
        try:
            ok, message, payload = await asyncio.to_thread(lambda: self._client().search_note(query, page=page))
            payload = _dict(payload)
            data = _dict(payload.get("data"))
            qid = _hash(f"{query}\\0{page}")
            raw_items = [x for x in (data.get("items") or []) if isinstance(x, dict)]
            selected = raw_items[offset:offset + limit]
            results = [_normalize(x, qid) for x in selected]
            results = [x for x in results if x]
            if not ok:
                return asdict(SearchResponse(self.platform, query, _error_status(message, payload),
                                             results, error=self._safe_error(RuntimeError(str(message)))))
            next_offset = offset + len(selected)
            if next_offset < len(raw_items):
                next_cursor = f"{page}:{next_offset}"
            elif data.get("has_more"):
                next_cursor = f"{page + 1}:0"
            else:
                next_cursor = None
            return asdict(SearchResponse(self.platform, query, "success" if results else "empty", results, next_cursor))
        except PermissionError as exc:
            return asdict(SearchResponse(self.platform, query, "auth_required", error=self._safe_error(exc)))
        except Exception as exc:
            return asdict(SearchResponse(self.platform, query, _error_status(str(exc)), error=self._safe_error(exc)))

    async def fetch_document(self, url, include_comments=True, max_comment_depth=1):
        p = urlparse(url)
        if p.scheme != "https" or p.hostname not in HOSTS:
            return asdict(Document(self.platform, url, None, None, None, None, "blocked",
                                   metadata={"error": "Only HTTPS Xiaohongshu URLs are accepted."}))
        nid = p.path.rstrip("/").split("/")[-1]
        if not NOTE_ID.fullmatch(nid):
            return asdict(Document(self.platform, url, None, None, None, None, "blocked",
                                   metadata={"error": "Invalid note identifier."}))
        q = parse_qs(p.query)
        token, source = (q.get("xsec_token") or [""])[0], (q.get("xsec_source") or ["pc_search"])[0]
        params = {"xsec_source": source}
        if token:
            params["xsec_token"] = token
        canonical = f"https://www.xiaohongshu.com/explore/{nid}?{urlencode(params)}"

        def run():
            api = self._client()
            ok, message, payload = api.get_note_info(canonical)
            payload = _dict(payload)
            if not ok:
                raise RuntimeError(str(message or payload.get("msg") or "Upstream note detail request failed"))
            data = _dict(payload.get("data"))
            items = data.get("items") or []
            card = {}
            if items and isinstance(items[0], dict):
                first = items[0]
                card = _dict(first.get("note_card")) or first
            card = card or _dict(data.get("note_card")) or _dict(data.get("note"))
            upstream_message = str(message or payload.get("msg") or "")
            upstream_code = payload.get("code")
            # Spider_XHS can return success=True while the platform supplies an
            # empty data object (e.g. "当前笔记暂时无法浏览"). Never label this as
            # a successful/partial document read.
            if not card:
                return {}, [], False, upstream_message, upstream_code
            comments, cursor, seen = [], "", set()
            hit_comment_cap = False
            if include_comments and token:
                for page_index in range(self.max_comment_pages):
                    ok, _, cp = api.get_note_out_comment(nid, cursor, token)
                    if not ok:
                        break
                    cd = _dict(_dict(cp).get("data"))
                    batch = cd.get("comments") or []
                    comments.extend(x for x in batch if isinstance(x, dict))
                    nxt = str(cd.get("cursor") or "")
                    has_more = bool(cd.get("has_more"))
                    if not has_more or not nxt or nxt in seen or not batch:
                        break
                    if page_index == self.max_comment_pages - 1:
                        hit_comment_cap = True
                        break
                    seen.add(nxt)
                    cursor = nxt
            return card, comments, hit_comment_cap, upstream_message, upstream_code

        try:
            card, comments, hit_comment_cap, upstream_message, upstream_code = await asyncio.to_thread(run)
            if not card:
                return asdict(Document(
                    self.platform, canonical, None, None, None, None, "unavailable", comments,
                    {"note_id": nid, "source_backend": "cv-cat/Spider_XHS",
                     "upstream_message": upstream_message[:200],
                     "upstream_code": upstream_code,
                     "error": "The platform returned no note detail data. Preserve the search URL/token and retry later."}
                ))
            user = _dict(card.get("user"))
            content = card.get("desc") or card.get("description")
            return asdict(Document(
                self.platform, canonical, card.get("title") or card.get("display_title"),
                user.get("nickname") or user.get("nick_name"), _time(card),
                str(content) if content else None,
                "full_text_read" if content else "partial_text_read", comments,
                {"note_id": nid, "comment_count_fetched": len(comments),
                 "comment_depth": 1 if include_comments else 0,
                 "comment_pages_capped": hit_comment_cap,
                 "source_backend": "cv-cat/Spider_XHS",
                 "upstream_message": upstream_message[:200],
                 "upstream_code": upstream_code,
                 "note_type": card.get("type"),
                 "retrieved_at": datetime.now(timezone.utc).isoformat()},
            ))
        except PermissionError as exc:
            return asdict(Document(self.platform, canonical, None, None, None, None, "auth_required",
                                   metadata={"error": self._safe_error(exc)}))
        except Exception as exc:
            status = _error_status(str(exc))
            access = status if status in {"auth_required", "blocked"} else "error"
            return asdict(Document(self.platform, canonical, None, None, None, None, access,
                                   metadata={"error": self._safe_error(exc)}))


    async def search_users(self, query, limit=15, page=1):
        """Search public creator profiles using the upstream PC user-search API."""
        if not query.strip():
            return {"platform": self.platform, "query": query, "status": "error", "results": [], "error": "query must not be empty"}
        limit = max(1, min(int(limit), 15))
        try:
            ok, message, payload = await asyncio.to_thread(lambda: self._client().search_user(query, page=page))
            payload = _dict(payload)
            data = _dict(payload.get("data"))
            users = data.get("users") or []
            results = []
            for item in users[:limit]:
                item = _dict(item)
                info = _dict(item.get("user_info")) or _dict(item.get("user")) or item
                user_id = str(info.get("user_id") or item.get("user_id") or item.get("id") or info.get("id") or "")
                if not user_id:
                    continue
                token = str(item.get("xsec_token") or info.get("xsec_token") or "")
                params = {"xsec_source": "pc_search"}
                if token:
                    params["xsec_token"] = token
                nickname = info.get("nickname") or info.get("nick_name") or info.get("name")
                results.append({
                    "source_id": "xhs_user_" + _hash(user_id), "platform": self.platform,
                    "query_id": _hash(f"user:{query}:{page}"),
                    "url": f"https://www.xiaohongshu.com/user/profile/{user_id}?{urlencode(params)}",
                    "title": str(nickname or "Xiaohongshu user"), "author": str(nickname or "") or None,
                    "published_at": None, "snippet": str(info.get("desc") or info.get("description") or "")[:1200] or None,
                    "access_status": "metadata_only", "independence_group": "xiaohongshu_user_" + user_id,
                    "engagement": {"followers": info.get("fans"), "note_count": info.get("note_count")},
                    "metadata": {"user_id": user_id, "xsec_token": token, "avatar": info.get("image"),
                    "red_id": info.get("red_id"), "source_backend": "cv-cat/Spider_XHS"},
                })
            if not ok:
                return {"platform": self.platform, "query": query, "status": _error_status(message, payload),
                        "results": results, "error": str(message)[:300]}
            return {"platform": self.platform, "query": query, "status": "success" if results else "empty",
                    "results": results, "next_cursor": str(page + 1) if data.get("has_more") else None}
        except PermissionError as exc:
            return {"platform": self.platform, "query": query, "status": "auth_required", "results": [], "error": self._safe_error(exc)}
        except Exception as exc:
            return {"platform": self.platform, "query": query, "status": _error_status(str(exc)), "results": [], "error": self._safe_error(exc)}

    async def fetch_user_profile(self, user_url):
        p = urlparse(user_url)
        if p.scheme != "https" or p.hostname not in HOSTS or "/user/profile/" not in p.path:
            return {"platform": self.platform, "url": user_url, "access_status": "blocked", "metadata": {"error": "Only HTTPS Xiaohongshu profile URLs are accepted."}}
        user_id = p.path.rstrip("/").split("/")[-1]
        if not NOTE_ID.fullmatch(user_id):
            return {"platform": self.platform, "url": user_url, "access_status": "blocked", "metadata": {"error": "Invalid user identifier."}}
        try:
            ok, message, payload = await asyncio.to_thread(lambda: self._client().get_user_info(user_id))
            payload = _dict(payload)
            if not ok:
                status = _error_status(message, payload)
                return {"platform": self.platform, "url": user_url, "access_status": "auth_required" if status == "auth_required" else "blocked",
                        "metadata": {"error": str(message)[:300], "user_id": user_id}}
            data = _dict(payload.get("data"))
            info = _dict(data.get("basic_info")) or _dict(data.get("user_info")) or data
            stats = _dict(data.get("interactions"))
            return {"platform": self.platform, "url": user_url, "user_id": user_id,
                    "title": str(info.get("nickname") or info.get("nick_name") or "") or None,
                    "author": str(info.get("nickname") or info.get("nick_name") or "") or None,
                    "description": info.get("desc") or info.get("description"),
                    "avatar": info.get("image") or info.get("avatar"), "ip_location": info.get("ip_location"),
                    "engagement": stats, "access_status": "full_text_read",
                    "metadata": {"source_backend": "cv-cat/Spider_XHS", "retrieved_at": datetime.now(timezone.utc).isoformat(),
                                 "raw_response_sha256": _hash(str(payload))}}
        except PermissionError as exc:
            return {"platform": self.platform, "url": user_url, "access_status": "auth_required", "metadata": {"error": self._safe_error(exc)}}
        except Exception as exc:
            return {"platform": self.platform, "url": user_url, "access_status": "blocked", "metadata": {"error": self._safe_error(exc)}}

    async def fetch_user_notes(self, user_url, max_notes=60):
        p = urlparse(user_url)
        if p.scheme != "https" or p.hostname not in HOSTS or "/user/profile/" not in p.path:
            return {"platform": self.platform, "url": user_url, "status": "blocked", "results": [], "error": "Only HTTPS Xiaohongshu profile URLs are accepted."}
        user_id = p.path.rstrip("/").split("/")[-1]
        if not NOTE_ID.fullmatch(user_id):
            return {"platform": self.platform, "url": user_url, "status": "blocked", "results": [], "error": "Invalid user identifier."}
        q = parse_qs(p.query)
        token, source = (q.get("xsec_token") or [""])[0], (q.get("xsec_source") or ["pc_search"])[0]
        max_notes = max(1, min(int(max_notes), 300))
        def run():
            api, cursor, seen, items = self._client(), "", set(), []
            while len(items) < max_notes:
                ok, message, payload = api.get_user_note_info(user_id, cursor, token, source)
                if not ok:
                    return False, message, items
                data = _dict(_dict(payload).get("data"))
                batch = data.get("notes") or []
                if not batch:
                    break
                items.extend(x for x in batch if isinstance(x, dict))
                nxt = str(data.get("cursor") or "")
                if not data.get("has_more") or not nxt or nxt in seen:
                    break
                seen.add(nxt)
                cursor = nxt
            return True, "success", items[:max_notes]
        try:
            ok, message, items = await asyncio.to_thread(run)
            results = [_normalize(x, _hash(f"user:{user_id}")) for x in items]
            results = [x for x in results if x]
            for result in results:
                result["metadata"]["discovered_from_user_id"] = user_id
                result["metadata"]["xsec_source"] = source
                if token:
                    parsed_note = urlparse(result["url"])
                    note_query = parse_qs(parsed_note.query)
                    note_query.setdefault("xsec_token", [token])
                    result["url"] = f"{parsed_note.scheme}://{parsed_note.netloc}{parsed_note.path}?{urlencode({k:v[0] for k,v in note_query.items()})}"
            return {"platform": self.platform, "url": user_url,
                    "status": "success" if ok and results else "empty" if ok else _error_status(message),
                    "results": results, "error": None if ok else str(message)[:300], "count": len(results)}
        except PermissionError as exc:
            return {"platform": self.platform, "url": user_url, "status": "auth_required", "results": [], "error": self._safe_error(exc)}
        except Exception as exc:
            return {"platform": self.platform, "url": user_url, "status": _error_status(str(exc)), "results": [], "error": self._safe_error(exc)}

    async def fetch_comments(self, note_url, max_top_level=100, max_replies_per_comment=10,
                             include_replies=True, max_top_pages=3):
        p = urlparse(note_url)
        if p.scheme != "https" or p.hostname not in HOSTS or "/explore/" not in p.path:
            return {"status": "blocked", "comments": [], "error": "Only HTTPS Xiaohongshu note URLs are accepted."}
        note_id = p.path.rstrip("/").split("/")[-1]
        if not NOTE_ID.fullmatch(note_id):
            return {"status": "blocked", "comments": [], "error": "Invalid note identifier."}
        q = parse_qs(p.query)
        token = (q.get("xsec_token") or [""])[0]
        if not token:
            return {"status": "unsupported", "comments": [], "error": "The note URL has no xsec_token; obtain it from an authorized search/profile result."}
        max_top_level = max(1, min(int(max_top_level), 200))
        max_top_pages = max(1, min(int(max_top_pages), 10))
        max_replies_per_comment = max(0, min(int(max_replies_per_comment), 50))
        def run():
            api, cursor, seen, roots = self._client(), "", set(), []
            for _page in range(max_top_pages):
                if len(roots) >= max_top_level:
                    break
                ok, message, payload = api.get_note_out_comment(note_id, cursor, token)
                if not ok:
                    return False, message, roots
                data = _dict(_dict(payload).get("data"))
                batch = data.get("comments") or []
                roots.extend(x for x in batch if isinstance(x, dict))
                nxt = str(data.get("cursor") or "")
                if not data.get("has_more") or not nxt or nxt in seen or not batch:
                    break
                seen.add(nxt)
                cursor = nxt
            roots = roots[:max_top_level]
            if include_replies and max_replies_per_comment:
                for root in roots:
                    if not root.get("sub_comment_has_more"):
                        continue
                    cursor = str(root.get("sub_comment_cursor") or "")
                    replies, reply_seen = [], set()
                    while len(replies) < max_replies_per_comment:
                        ok, _, payload = api.get_note_inner_comment(root, cursor, token)
                        if not ok:
                            break
                        data = _dict(_dict(payload).get("data"))
                        batch = data.get("comments") or []
                        replies.extend(x for x in batch if isinstance(x, dict))
                        nxt = str(data.get("cursor") or "")
                        if not data.get("has_more") or not nxt or nxt in reply_seen or not batch:
                            break
                        reply_seen.add(nxt)
                        cursor = nxt
                    root["sub_comments"] = replies[:max_replies_per_comment]
            return True, "success", roots
        try:
            ok, message, comments = await asyncio.to_thread(run)
            return {"status": "success" if ok else _error_status(message), "comments": comments,
                    "count": len(comments), "replies_count": sum(len(x.get("sub_comments") or []) for x in comments),
                    "error": None if ok else str(message)[:300],
                    "metadata": {"note_id": note_id, "include_replies": include_replies,
                                 "max_top_level": max_top_level, "max_top_pages": max_top_pages,
                                 "max_replies_per_comment": max_replies_per_comment}}
        except PermissionError as exc:
            return {"status": "auth_required", "comments": [], "error": self._safe_error(exc)}
        except Exception as exc:
            return {"status": _error_status(str(exc)), "comments": [], "error": self._safe_error(exc)}

    def close(self):
        if self.auth is not None:
            self.auth.close()
        self.auth = self.api = None

    async def aclose(self):
        await asyncio.to_thread(self.close)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.aclose()
