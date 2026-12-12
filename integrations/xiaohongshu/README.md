# Xiaohongshu connector

The connector is an Open Intelligence adapter over the upstream `cv-cat/Spider_XHS` PC read APIs, pinned as a Git submodule at `third_party/Spider_XHS`.

## Install

From the repository root, follow the [main README](../../README.md#quick-start-macos--linux). The one-command installer is:

```bash
./scripts/setup-xhs
```

Then enter a Cookie from your own normally authenticated session:

```bash
./scripts/xhs set-cookie
./scripts/xhs status
```

## Capabilities

- Keyword note search with bounded pagination.
- Creator search, public profile retrieval and creator-post pagination.
- Note detail retrieval.
- Bounded top-level comments and nested replies.
- Media metadata extraction when the upstream response exposes media URLs.
- Local SQLite Source Ledger for collection runs, queries, normalized documents, comments, profiles and media metadata.
- JSONL export.
- Local stdio MCP server exposing nine tools to desktop MCP clients.

The connector stores normalized records and selected note text/comments. It does not persist full upstream HTTP response bodies, request headers or credentials. Media files are not downloaded automatically; only exposed media metadata/URLs are indexed.

## Operational boundaries

- Unofficial PC web endpoints can change without notice.
- A user-provided Cookie from a normally authenticated session is required.
- No QR/SMS login, automated security challenge, or anti-bot bypass is performed.
- Requests are sequential and bounded.
- Respect platform terms, privacy, rate limits and data-retention requirements. Collect only material you are authorized to access.
