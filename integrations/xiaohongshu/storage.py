"""Local SQLite Source Ledger for Xiaohongshu research collection.

Stores normalized records and selected document text/comments; never stores
Cookie headers, request headers, or full upstream response bodies.
"""
from __future__ import annotations
import hashlib, json, sqlite3, os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(os.getenv("XHS_DB_PATH") or
                  (Path(os.getenv("XHS_DATA_DIR", str(Path(__file__).resolve().parents[2] / "data"))) / "xiaohongshu.sqlite3"))

def _now():
    return datetime.now(timezone.utc).isoformat()

def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)

class SourceLedger:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self._init_schema()

    def _init_schema(self):
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS collection_runs (
          run_id TEXT PRIMARY KEY, kind TEXT NOT NULL, query TEXT,
          status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT,
          items_found INTEGER NOT NULL DEFAULT 0, items_saved INTEGER NOT NULL DEFAULT 0,
          error TEXT, config_json TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS search_queries (
          query_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES collection_runs(run_id),
          platform TEXT NOT NULL, query TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1,
          status TEXT NOT NULL, result_count INTEGER NOT NULL DEFAULT 0,
          error TEXT, executed_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS documents (
          source_id TEXT PRIMARY KEY, platform TEXT NOT NULL, url TEXT NOT NULL,
          canonical_url TEXT, title TEXT, author TEXT, published_at TEXT,
          collected_at TEXT NOT NULL, content TEXT, content_hash TEXT,
          access_status TEXT NOT NULL, independence_group TEXT,
          engagement_json TEXT NOT NULL DEFAULT '{}',
          metadata_json TEXT NOT NULL DEFAULT '{}',
          normalized_json TEXT NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_platform_url ON documents(platform, url);
        CREATE INDEX IF NOT EXISTS idx_documents_collected ON documents(collected_at DESC);
        CREATE INDEX IF NOT EXISTS idx_documents_author ON documents(author);
        CREATE TABLE IF NOT EXISTS comments (
          comment_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES documents(source_id) ON DELETE CASCADE,
          parent_comment_id TEXT, author TEXT, content TEXT, like_count TEXT,
          published_at TEXT, metadata_json TEXT NOT NULL DEFAULT '{}', collected_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_comments_source ON comments(source_id);
        CREATE TABLE IF NOT EXISTS user_profiles (
          user_id TEXT PRIMARY KEY, url TEXT NOT NULL, nickname TEXT, description TEXT,
          profile_json TEXT NOT NULL, collected_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS media_assets (
          media_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES documents(source_id) ON DELETE CASCADE,
          media_type TEXT, url TEXT, width INTEGER, height INTEGER,
          metadata_json TEXT NOT NULL DEFAULT '{}', collected_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS collection_jobs (
          job_id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL,
          status TEXT NOT NULL, config_json TEXT NOT NULL, result_json TEXT,
          error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_collection_jobs_created ON collection_jobs(created_at DESC);
        """)
        self.db.commit()

    def start_run(self, kind: str, query: str | None = None, config: dict | None = None) -> str:
        import uuid
        run_id = str(uuid.uuid4())
        self.db.execute("INSERT INTO collection_runs(run_id,kind,query,status,started_at,config_json) VALUES(?,?,?,?,?,?)",
                        (run_id, kind, query, "running", _now(), _json(config or {})))
        self.db.commit()
        return run_id

    def finish_run(self, run_id: str, status: str, found: int, saved: int, error: str | None = None):
        self.db.execute("UPDATE collection_runs SET status=?,finished_at=?,items_found=?,items_saved=?,error=? WHERE run_id=?",
                        (status, _now(), found, saved, (error or "")[:500] or None, run_id))
        self.db.commit()

    def record_query(self, run_id: str, query_id: str, query: str, page: int, status: str,
                     result_count: int, error: str | None = None):
        self.db.execute("INSERT OR REPLACE INTO search_queries(query_id,run_id,platform,query,page,status,result_count,error,executed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (query_id, run_id, "xiaohongshu", query, page, status, result_count,
                         (error or "")[:500] or None, _now()))
        self.db.commit()

    def upsert_document(self, item: dict[str, Any], content: str | None = None) -> bool:
        source_id = str(item["source_id"])
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest() if content else None
        old = self.db.execute("SELECT source_id FROM documents WHERE source_id=?", (source_id,)).fetchone()
        self.db.execute("""
        INSERT INTO documents(source_id,platform,url,canonical_url,title,author,published_at,collected_at,
          content,content_hash,access_status,independence_group,engagement_json,metadata_json,normalized_json)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(source_id) DO UPDATE SET
          url=excluded.url,canonical_url=excluded.canonical_url,title=COALESCE(excluded.title,documents.title),
          author=COALESCE(excluded.author,documents.author),published_at=COALESCE(excluded.published_at,documents.published_at),
          collected_at=excluded.collected_at,content=COALESCE(excluded.content,documents.content),
          content_hash=COALESCE(excluded.content_hash,documents.content_hash),
          access_status=excluded.access_status,independence_group=excluded.independence_group,
          engagement_json=excluded.engagement_json,metadata_json=excluded.metadata_json,normalized_json=excluded.normalized_json
        """, (source_id, item.get("platform","xiaohongshu"), item["url"], item["url"], item.get("title"),
              item.get("author"), item.get("published_at"), _now(), content, content_hash,
              item.get("access_status","metadata_only"), item.get("independence_group"),
              _json(item.get("engagement") or {}), _json(item.get("metadata") or {}), _json(item)))
        self.db.commit()
        return old is None

    def upsert_profile(self, profile: dict[str, Any]):
        self.db.execute("INSERT OR REPLACE INTO user_profiles(user_id,url,nickname,description,profile_json,collected_at) VALUES(?,?,?,?,?,?)",
                        (profile["user_id"], profile["url"], profile.get("author"), profile.get("description"),
                         _json(profile), _now()))
        self.db.commit()

    def save_comments(self, source_id: str, comments: list[dict[str, Any]]) -> int:
        count = 0
        def save(comment, parent=None):
            nonlocal count
            cid = str(comment.get("id") or comment.get("comment_id") or "")
            if not cid:
                cid = hashlib.sha256(_json(comment).encode()).hexdigest()[:24]
            user = comment.get("user_info") or comment.get("user") or {}
            user = user if isinstance(user, dict) else {}
            content = comment.get("content") or comment.get("text") or comment.get("note")
            self.db.execute("""INSERT OR REPLACE INTO comments
              (comment_id,source_id,parent_comment_id,author,content,like_count,published_at,metadata_json,collected_at)
              VALUES(?,?,?,?,?,?,?,?,?)""",
              (cid, source_id, parent, user.get("nickname") or user.get("nick_name"),
               str(content) if content is not None else None,
               str(comment.get("like_count") or comment.get("liked_count") or ""),
               str(comment.get("create_time") or comment.get("time") or "") or None,
               _json({k:v for k,v in comment.items() if k not in {"content","text","note","sub_comments"}}), _now()))
            count += 1
            for child in comment.get("sub_comments") or []:
                if isinstance(child, dict):
                    save(child, cid)
        for comment in comments:
            if isinstance(comment, dict):
                save(comment)
        self.db.commit()
        return count

    def save_media(self, source_id: str, media: list[dict[str, Any]]) -> int:
        count = 0
        for item in media:
            url = item.get("url") or item.get("url_default") or item.get("url_pre")
            if not url:
                continue
            media_id = hashlib.sha256(f"{source_id}:{url}".encode()).hexdigest()[:32]
            self.db.execute("INSERT OR REPLACE INTO media_assets(media_id,source_id,media_type,url,width,height,metadata_json,collected_at) VALUES(?,?,?,?,?,?,?,?)",
                            (media_id, source_id, item.get("media_type"), url, item.get("width"), item.get("height"),
                             _json(item), _now()))
            count += 1
        self.db.commit()
        return count

    def list_runs(self, limit=20):
        rows = self.db.execute("SELECT * FROM collection_runs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(x) for x in rows]

    def export_documents(self, limit=1000):
        rows = self.db.execute("SELECT normalized_json,content,collected_at FROM documents ORDER BY collected_at DESC LIMIT ?", (limit,)).fetchall()
        for row in rows:
            item = json.loads(row["normalized_json"])
            if row["content"]:
                item["content"] = row["content"]
            item["collected_at"] = row["collected_at"]
            yield item


    def create_job(self, job_id: str, source: str, kind: str, config: dict):
        now = _now()
        self.db.execute(
            "INSERT INTO collection_jobs(job_id,source,kind,status,config_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (job_id, source, kind, "queued", _json(config), now, now))
        self.db.commit()

    def update_job(self, job_id: str, status: str, result: dict | None = None, error: str | None = None):
        self.db.execute(
            "UPDATE collection_jobs SET status=?,result_json=?,error=?,updated_at=? WHERE job_id=?",
            (status, _json(result) if result is not None else None,
             (error or "")[:500] or None, _now(), job_id))
        self.db.commit()

    def get_job(self, job_id: str):
        row = self.db.execute("SELECT * FROM collection_jobs WHERE job_id=?", (job_id,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["config"] = json.loads(item.pop("config_json"))
        item["result"] = json.loads(item.pop("result_json")) if item.get("result_json") else None
        item.pop("result_json", None)
        return item

    def list_jobs(self, limit: int = 50):
        rows = self.db.execute("SELECT job_id FROM collection_jobs ORDER BY created_at DESC LIMIT ?",
                               (max(1, min(int(limit), 200)),)).fetchall()
        return [self.get_job(row["job_id"]) for row in rows]

    def recover_interrupted_jobs(self):
        self.db.execute(
            "UPDATE collection_jobs SET status='interrupted',error='Server restarted before job completion.',updated_at=? WHERE status IN ('queued','running')",
            (_now(),))
        self.db.commit()

    def counts(self):
        return {table: self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("collection_runs","search_queries","documents","comments","user_profiles","media_assets","collection_jobs")}

    def close(self):
        self.db.close()
