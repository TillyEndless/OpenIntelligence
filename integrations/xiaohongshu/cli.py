"""Manage the local Xiaohongshu Cookie without exposing it in terminal output."""
from __future__ import annotations

import argparse
import getpass
import os
import re
import stat
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
KEY = "XHS_COOKIE"
COOKIE_KEYS = {"a1", "web_session"}


def cookie_fields(cookie: str) -> dict[str, str]:
    fields = {}
    for segment in cookie.strip().split(";"):
        if "=" not in segment:
            continue
        name, value = segment.strip().split("=", 1)
        if name.strip():
            fields[name.strip()] = value.strip()
    return fields


def _read_env_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def save_cookie(cookie: str, path: Path = ENV_FILE) -> None:
    cookie = cookie.strip()
    if not cookie:
        raise ValueError("Cookie cannot be empty.")
    if "\n" in cookie or "\r" in cookie:
        raise ValueError("Cookie must be a single HTTP header line.")
    fields = cookie_fields(cookie)
    missing = COOKIE_KEYS - fields.keys()
    missing |= {name for name in COOKIE_KEYS if not fields.get(name)}
    if missing:
        raise ValueError("Cookie is missing required field(s): " + ", ".join(sorted(missing)))

    lines = _read_env_lines(path)
    output = []
    replaced = False
    for line in lines:
        if re.match(r"^\s*(?:export\s+)?XHS_COOKIE\s*=", line):
            if not replaced:
                escaped = cookie.replace("\\", "\\\\").replace("'", "\\'")
                output.append(f"XHS_COOKIE='{escaped}'")
                replaced = True
            continue
        output.append(line)
    if not replaced:
        if output and output[-1].strip():
            output.append("")
        escaped = cookie.replace("\\", "\\\\").replace("'", "\\'")
        output.append(f"XHS_COOKIE='{escaped}'")

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".env.", dir=str(path.parent), text=True)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(output) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def read_cookie(path: Path = ENV_FILE) -> str:
    if not path.exists():
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*(?:export\s+)?XHS_COOKIE\s*=\s*(.*)\s*$", line)
        if match:
            value = match.group(1).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                quote = value[0]
                value = value[1:-1]
                if quote == "'":
                    value = value.replace("\\'", "'").replace("\\\\", "\\")
            return value
    return ""


def remove_cookie(path: Path = ENV_FILE) -> bool:
    if not path.exists():
        return False
    lines = _read_env_lines(path)
    filtered = [line for line in lines
                if not re.match(r"^\s*(?:export\s+)?XHS_COOKIE\s*=", line)]
    if filtered == lines:
        return False
    # Retain all unrelated settings, comments, and file permissions.
    fd, temporary = tempfile.mkstemp(prefix=".env.", dir=str(path.parent), text=True)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(filtered).rstrip() + ("\n" if filtered else ""))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    return True


def command_set_cookie(args) -> int:
    print("Paste the complete Cookie header from your own logged-in Xiaohongshu session.")
    print("Input is hidden; the Cookie will not be echoed.")
    try:
        cookie = getpass.getpass("XHS Cookie: ")
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return 130
    try:
        save_cookie(cookie)
    except ValueError as exc:
        print(f"Not saved: {exc}")
        return 2
    print(f"Cookie saved to {ENV_FILE} (permissions: 600).")
    print("Secret value was not displayed.")
    return 0


def command_status(args) -> int:
    cookie = read_cookie()
    if not cookie:
        print("Xiaohongshu Cookie: NOT CONFIGURED")
        print("Run: ./scripts/xhs set-cookie")
        return 1
    fields = cookie_fields(cookie)
    missing = COOKIE_KEYS - fields.keys()
    if missing:
        print("Xiaohongshu Cookie: PRESENT, BUT INCOMPLETE")
        print("Missing fields: " + ", ".join(sorted(missing)))
        return 2
    mode = stat.S_IMODE(ENV_FILE.stat().st_mode)
    print("Xiaohongshu Cookie: CONFIGURED")
    print("Required fields: a1 ✓, web_session ✓")
    print(f"Cookie length: {len(cookie)} characters")
    print(f".env permissions: {mode:04o}" + (" ✓" if mode == 0o600 else " (recommended: 0600)"))
    print("Cookie value: [REDACTED]")
    return 0


def command_remove_cookie(args) -> int:
    if remove_cookie():
        print("XHS_COOKIE removed from .env. Other settings were preserved.")
    else:
        print("No XHS_COOKIE entry found; nothing changed.")
    return 0



def _run_async(coro):
    import asyncio
    return asyncio.run(coro)


def command_collect_search(args) -> int:
    from .adapter import XiaohongshuAdapter
    from .pipeline import XiaohongshuPipeline
    from .storage import SourceLedger
    adapter = XiaohongshuAdapter()
    ledger = SourceLedger(args.db)
    try:
        pipeline = XiaohongshuPipeline(adapter, ledger, request_delay=args.delay)
        result = _run_async(pipeline.collect_search(
            args.query, limit=args.limit, fetch_details=not args.no_details,
            include_comments=args.comments, max_comment_pages=args.comment_pages))
        for key, label in (("run_id","Run"),("status","Status"),("items_found","Results found"),
                           ("new_documents","New documents"),("database","Database")):
            print(f"{label}: {result.get(key)}")
        for error in result.get("errors", []):
            print(f"Warning: {error}")
        return 0 if result["status"] in {"success","partial","empty"} else 1
    finally:
        ledger.close()
        _run_async(adapter.aclose())



def command_search_users(args) -> int:
    from .adapter import XiaohongshuAdapter
    adapter = XiaohongshuAdapter()
    try:
        result = _run_async(adapter.search_users(args.query, limit=args.limit, page=args.page))
        print(f"Status: {result['status']}")
        for item in result.get("results", []):
            print(f"- {item.get('title')} | followers={item.get('engagement', {}).get('followers')} | notes={item.get('engagement', {}).get('note_count')}")
            print(f"  {item['url']}")
        if result.get("error"):
            print(f"Error: {result['error']}")
        return 0 if result["status"] in {"success","empty"} else 1
    finally:
        _run_async(adapter.aclose())


def command_collect_user(args) -> int:
    from .adapter import XiaohongshuAdapter
    from .pipeline import XiaohongshuPipeline
    from .storage import SourceLedger
    adapter, ledger = XiaohongshuAdapter(), SourceLedger(args.db)
    try:
        result = _run_async(XiaohongshuPipeline(adapter, ledger, request_delay=args.delay).collect_user(
            args.url, max_notes=args.max_notes, fetch_details=not args.no_details,
            include_comments=args.comments))
        for key, value in result.items():
            if key != "errors":
                print(f"{key}: {value}")
        return 0 if result["status"] in {"success","empty"} else 1
    finally:
        ledger.close()
        _run_async(adapter.aclose())


def command_stats(args) -> int:
    from .storage import SourceLedger
    ledger = SourceLedger(args.db)
    try:
        print(f"Database: {ledger.path}")
        for key, value in ledger.counts().items():
            print(f"{key}: {value}")
        return 0
    finally:
        ledger.close()


def command_runs(args) -> int:
    from .storage import SourceLedger
    ledger = SourceLedger(args.db)
    try:
        for row in ledger.list_runs(args.limit):
            print(f"{row['started_at']} | {row['kind']} | {row['status']} | found={row['items_found']} saved={row['items_saved']} | {row['run_id']}")
        return 0
    finally:
        ledger.close()


def command_export(args) -> int:
    import json
    from .storage import SourceLedger
    ledger = SourceLedger(args.db)
    try:
        with open(args.output, "w", encoding="utf-8") as handle:
            for item in ledger.export_documents(args.limit):
                handle.write(json.dumps(item, ensure_ascii=False, default=str) + "\n")
        print(f"Exported to {args.output}")
        return 0
    finally:
        ledger.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="xhs", description="Xiaohongshu collection tools for Open Intelligence.")
    sub = parser.add_subparsers(dest="command", required=True)
    set_parser = sub.add_parser("set-cookie", help="securely enter and save your Cookie")
    set_parser.set_defaults(func=command_set_cookie)
    status_parser = sub.add_parser("status", help="check Cookie configuration without revealing it")
    status_parser.set_defaults(func=command_status)
    remove_parser = sub.add_parser("remove-cookie", help="remove the saved Cookie")
    remove_parser.set_defaults(func=command_remove_cookie)

    search = sub.add_parser("collect-search", help="collect keyword search results into the local Source Ledger")
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=20)
    search.add_argument("--no-details", action="store_true")
    search.add_argument("--comments", action="store_true")
    search.add_argument("--comment-pages", type=int, default=2)
    search.add_argument("--delay", type=float, default=1.0)
    search.add_argument("--db", default=None)
    search.set_defaults(func=command_collect_search)

    user_search = sub.add_parser("search-users", help="search public Xiaohongshu creator profiles")
    user_search.add_argument("--query", required=True)
    user_search.add_argument("--limit", type=int, default=10)
    user_search.add_argument("--page", type=int, default=1)
    user_search.set_defaults(func=command_search_users)

    user = sub.add_parser("collect-user", help="collect a public creator profile and recent notes")
    user.add_argument("--url", required=True)
    user.add_argument("--max-notes", type=int, default=60)
    user.add_argument("--no-details", action="store_true")
    user.add_argument("--comments", action="store_true")
    user.add_argument("--delay", type=float, default=1.0)
    user.add_argument("--db", default=None)
    user.set_defaults(func=command_collect_user)

    stats = sub.add_parser("stats", help="show local Source Ledger counts")
    stats.add_argument("--db", default=None)
    stats.set_defaults(func=command_stats)
    runs = sub.add_parser("runs", help="list recent collection runs")
    runs.add_argument("--limit", type=int, default=20)
    runs.add_argument("--db", default=None)
    runs.set_defaults(func=command_runs)
    export = sub.add_parser("export", help="export normalized documents as JSONL")
    export.add_argument("--output", default="xhs-export.jsonl")
    export.add_argument("--limit", type=int, default=1000)
    export.add_argument("--db", default=None)
    export.set_defaults(func=command_export)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
