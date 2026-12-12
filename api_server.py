"""Authenticated HTTP API and Streamable HTTP MCP gateway."""
from __future__ import annotations

import asyncio
import hmac
import json
import os
import uuid
from contextlib import asynccontextmanager
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env", override=False)
os.environ.setdefault("ZHIHU_CLI_HOME", str(PROJECT_ROOT / "data" / "zhihu-cli"))

from integrations.registry import registry
from integrations.xiaohongshu.mcp_server import mcp
from integrations.xiaohongshu.pipeline import XiaohongshuPipeline
from integrations.xiaohongshu.storage import SourceLedger


class BearerAuthMiddleware:
    """Protect all HTTP routes, including MCP, with one constant-time Bearer token check."""
    def __init__(self, app, token: str):
        self.app, self.token = app, token

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        if path == "/health":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        raw = headers.get(b"authorization", b"").decode("latin-1")
        scheme, _, supplied = raw.partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(supplied, self.token):
            response = JSONResponse({"error": "unauthorized"}, status_code=401,
                                    headers={"WWW-Authenticate": "Bearer"})
            return await response(scope, receive, send)
        return await self.app(scope, receive, send)


def _ledger():
    return SourceLedger()


def _safe_error(exc: Exception) -> str:
    message = str(exc).replace("\n", " ").strip()
    for secret in (os.getenv("XHS_COOKIE", ""), os.getenv("OPEN_INTELLIGENCE_API_TOKEN", ""),
                   os.getenv("REDDIT_CLIENT_SECRET", ""), os.getenv("REDDIT_CLIENT_ID", "")):
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message[:300] or type(exc).__name__


def _public_job(job: dict) -> dict:
    if not job:
        return job
    job = dict(job)
    config = dict(job.get("config") or {})
    url = config.get("url")
    if url:
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        query.pop("xsec_token", None)
        config["url"] = urlunparse(parsed._replace(query=urlencode(query, doseq=True)))
    job["config"] = config
    return job


def _parse_limit(payload: dict, default=20, maximum=100):
    try:
        value = int(payload.get("limit", default))
    except (TypeError, ValueError):
        raise ValueError("limit must be an integer")
    if not 1 <= value <= maximum:
        raise ValueError(f"limit must be between 1 and {maximum}")
    return value


async def health(request: Request):
    return JSONResponse({"status": "ok", "service": "open-intelligence-api",
                         "mcp_path": "/mcp", "api_version": "v1"})


async def connectors(request: Request):
    return JSONResponse({"connectors": registry.names()})


async def search(request: Request):
    try:
        payload = await request.json()
        source = str(payload.get("source", "xiaohongshu"))
        query = str(payload.get("query", "")).strip()
        if not query:
            return JSONResponse({"error": "query is required"}, status_code=400)
        limit = _parse_limit(payload)
        result = await registry.search(source, query, limit)
        return JSONResponse(result)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"error": _safe_error(exc)}, status_code=502)


async def _run_job(job_id: str):
    ledger = _ledger()
    adapter = None
    try:
        job = ledger.get_job(job_id)
        if not job:
            return
        ledger.update_job(job_id, "running")
        config = job["config"]
        adapter = registry.create(job["source"])
        if job["kind"] == "collect_search":
            if job["source"] == "xiaohongshu":
                pipeline = XiaohongshuPipeline(adapter, ledger)
                result = await pipeline.collect_search(
                    config["query"], limit=config["limit"],
                    fetch_details=config.get("fetch_details", True),
                    include_comments=config.get("include_comments", False),
                    max_comment_pages=config.get("max_comment_pages", 2))
            elif job["source"] == "zhihu":
                if config.get("include_comments", False):
                    raise ValueError("Zhihu comment collection is not enabled in this release.")
                from integrations.zhihu.pipeline import ZhihuPipeline
                result = await ZhihuPipeline(adapter, ledger).collect_search(
                    config["query"], limit=config["limit"],
                    fetch_details=config.get("fetch_details", True))
            elif job["source"] == "reddit":
                from integrations.reddit.pipeline import RedditPipeline
                result = await RedditPipeline(adapter, ledger).collect_search(
                    config["query"], limit=config["limit"], subreddit=config.get("subreddit", "all"),
                    sort=config.get("sort", "relevance"), time_filter=config.get("time_filter", "all"),
                    fetch_details=config.get("fetch_details", True), max_comments=config.get("max_comments", 0))
            else:
                raise ValueError("Unsupported source for search collection.")
        elif job["kind"] == "collect_user" and job["source"] == "xiaohongshu":
            pipeline = XiaohongshuPipeline(adapter, ledger)
            result = await pipeline.collect_user(
                config["url"], max_notes=config["max_notes"],
                fetch_details=config.get("fetch_details", True),
                include_comments=config.get("include_comments", False))
        else:
            raise ValueError("Unsupported job kind.")
        ledger.update_job(job_id, result.get("status", "success"), result=result)
    except Exception as exc:
        ledger.update_job(job_id, "failed", error=_safe_error(exc))
    finally:
        if adapter is not None:
            await adapter.aclose()
        ledger.close()


async def _create_job(source: str, kind: str, config: dict):
    supported = {item["id"] for item in registry.names()}
    if source not in supported:
        raise ValueError(f"Connector '{source}' is not registered.")
    if kind == "collect_user" and source != "xiaohongshu":
        raise ValueError("Creator collection jobs are currently supported only for Xiaohongshu.")
    job_id = str(uuid.uuid4())
    ledger = _ledger()
    try:
        ledger.create_job(job_id, source, kind, config)
    finally:
        ledger.close()
    task = asyncio.create_task(_run_job(job_id), name=f"oi-job-{job_id}")
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return job_id


_TASKS: set[asyncio.Task] = set()


async def create_search_job(request: Request):
    try:
        payload = await request.json()
        query = str(payload.get("query", "")).strip()
        if not query:
            return JSONResponse({"error": "query is required"}, status_code=400)
        source = str(payload.get("source", "xiaohongshu"))
        include_comments = bool(payload.get("include_comments", False))
        if source == "zhihu" and include_comments:
            return JSONResponse({"error": "Zhihu comment collection is not enabled in this release."}, status_code=400)
        maximum = 50 if source in {"zhihu", "reddit"} else 100
        config = {"query": query, "limit": _parse_limit(payload, maximum=maximum),
                  "fetch_details": bool(payload.get("fetch_details", True)),
                  "include_comments": include_comments,
                  "max_comment_pages": max(1, min(int(payload.get("max_comment_pages", 2)), 10)),
                  "subreddit": str(payload.get("subreddit", "all")),
                  "sort": str(payload.get("sort", "relevance")),
                  "time_filter": str(payload.get("time_filter", "all")),
                  "max_comments": max(0, min(int(payload.get("max_comments", 0)), 200))}
        job_id = await _create_job(source, "collect_search", config)
        return JSONResponse({"job_id": job_id, "status": "queued",
                             "status_url": f"/v1/jobs/{job_id}"}, status_code=202)
    except (ValueError, TypeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def create_user_job(request: Request):
    try:
        payload = await request.json()
        url = str(payload.get("url", "")).strip()
        if not url:
            return JSONResponse({"error": "url is required"}, status_code=400)
        max_notes = int(payload.get("max_notes", 60))
        if not 1 <= max_notes <= 300:
            return JSONResponse({"error": "max_notes must be between 1 and 300"}, status_code=400)
        config = {"url": url, "max_notes": max_notes,
                  "fetch_details": bool(payload.get("fetch_details", True)),
                  "include_comments": bool(payload.get("include_comments", False))}
        job_id = await _create_job(str(payload.get("source", "xiaohongshu")), "collect_user", config)
        return JSONResponse({"job_id": job_id, "status": "queued",
                             "status_url": f"/v1/jobs/{job_id}"}, status_code=202)
    except (ValueError, TypeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def get_job(request: Request):
    ledger = _ledger()
    try:
        job = ledger.get_job(request.path_params["job_id"])
        if not job:
            return JSONResponse({"error": "job_not_found"}, status_code=404)
        return JSONResponse(_public_job(job))
    finally:
        ledger.close()


async def list_jobs(request: Request):
    ledger = _ledger()
    try:
        limit = max(1, min(int(request.query_params.get("limit", "20")), 100))
        return JSONResponse({"jobs": [_public_job(job) for job in ledger.list_jobs(limit)]})
    except ValueError:
        return JSONResponse({"error": "limit must be an integer"}, status_code=400)
    finally:
        ledger.close()


async def ledger_stats(request: Request):
    ledger = _ledger()
    try:
        return JSONResponse({"counts": ledger.counts(), "recent_runs": ledger.list_runs(10),
                             "recent_jobs": [_public_job(job) for job in ledger.list_jobs(10)]})
    finally:
        ledger.close()


@asynccontextmanager
async def lifespan(app):
    if len(os.getenv("OPEN_INTELLIGENCE_API_TOKEN", "")) < 32:
        raise RuntimeError("OPEN_INTELLIGENCE_API_TOKEN must be configured (at least 32 characters).")
    ledger = _ledger()
    try:
        ledger.recover_interrupted_jobs()
    finally:
        ledger.close()
    async with mcp.session_manager.run():
        yield
    if _TASKS:
        for task in list(_TASKS):
            task.cancel()
        await asyncio.gather(*_TASKS, return_exceptions=True)


def create_app():
    token = os.getenv("OPEN_INTELLIGENCE_API_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("Set OPEN_INTELLIGENCE_API_TOKEN to a random secret of at least 32 characters.")
    mcp_app = mcp.streamable_http_app()
    routes = [
        Route("/health", health, methods=["GET"]),
        Route("/v1/connectors", connectors, methods=["GET"]),
        Route("/v1/search", search, methods=["POST"]),
        Route("/v1/jobs/search", create_search_job, methods=["POST"]),
        Route("/v1/jobs/user", create_user_job, methods=["POST"]),
        Route("/v1/jobs", list_jobs, methods=["GET"]),
        Route("/v1/jobs/{job_id}", get_job, methods=["GET"]),
        Route("/v1/ledger/stats", ledger_stats, methods=["GET"]),
        Mount("/mcp", app=mcp_app),
    ]
    app = Starlette(routes=routes, middleware=[Middleware(BearerAuthMiddleware, token=token)],
                    lifespan=lifespan)
    return app


app = create_app()
