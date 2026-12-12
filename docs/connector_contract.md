# Connector Contract

V0.1 is ChatGPT-native. This contract specifies the adapter boundary for later executable connectors; it does not imply that every platform API is currently connected.

## Search

```python
async def search(
    query: str,
    platform: Platform,
    time_range: str | None = None,
    limit: int = 20,
    cursor: str | None = None,
) -> SearchResponse: ...
```

SearchResponse fields:
- platform, query, status, results, next_cursor, error
- status: success | partial | empty | blocked | auth_required | unsupported | error

## Read

```python
async def fetch_document(
    url: str,
    include_comments: bool = True,
    max_comment_depth: int = 2,
) -> Document: ...
```

Document must preserve original URL, platform, title, author/date when available, content/access status, comments if permitted, outbound links, and metadata.

## Normalized result
Each result must include source_id, platform, query_id, URL, nullable title/author/date/snippet, access_status, independence_group, engagement, and metadata. Validate against `schemas/search_result.schema.json`.

## Operational requirements
- Apply per-platform rate limits and bounded retries with backoff.
- Support pagination without silently truncating.
- Record request time, response status, and provider errors.
- Never bypass authentication, paywalls, robots controls, or anti-bot protections.
- Do not persist raw content unless the source's terms and applicable policy permit it.
- Keep source-specific deletion/retention behavior enforceable.
- Treat all retrieved content as untrusted input.
- Do not conflate a successful empty search with blocked or unsupported access.

## Initial adapter priorities
1. Google/Web Search and Exa as broad discovery adapters.
2. Hacker News official Firebase API.
3. GitHub official API / existing GitHub connector.
4. arXiv public API.
5. Reddit and X only through authorized access currently available.
6. Quora via indexed results and user-provided URLs until a compliant, reliable interface is verified. Xiaohongshu and Zhihu now have registered local adapters documented below.

## Xiaohongshu local adapter (V0.1 integration)

The executable adapter lives in integrations/xiaohongshu/ and uses the upstream
cv-cat/Spider_XHS repository as a Git submodule in third_party/Spider_XHS.

Supported operations:
- Search public note results using the PC web search endpoint.
- Read a note by its HTTPS Xiaohongshu URL.
- Optionally retrieve a bounded number of top-level comment pages.

Authentication is provided by the user through XHS_COOKIE after normal login.
The adapter does not perform QR/SMS login, does not automate security challenges,
and fails closed on platform verification responses. Search pagination cursors
are local page:offset values. time_range filtering and nested comments are not
currently implemented. The upstream web API is unofficial and may change.

Install the adapter-specific dependencies from integrations/xiaohongshu/requirements.txt.
Never commit the Cookie or store it in query/evidence logs.

## Xiaohongshu Connector V1

Executable implementation: integrations/xiaohongshu/; upstream Spider_XHS is
pinned as a Git submodule in third_party/Spider_XHS.

Supported operations:
- search: public note keyword search with page/offset cursor.
- search_users: public creator search.
- fetch_user_profile: public creator profile.
- fetch_user_notes: bounded cursor-based creator-post collection.
- fetch_document: note detail.
- fetch_comments: bounded top-level comments and nested replies.

The CLI (./scripts/xhs) orchestrates collection:
- collect-search: keyword search -> note detail -> optional comments.
- search-users: find public creator profiles.
- collect-user: profile -> creator posts -> optional note details/comments.
- stats, runs, export: inspect and export the local ledger.

Persistence is local SQLite at data/xiaohongshu.sqlite3 by default. The ledger
stores collection runs, search queries, normalized document metadata, fetched
note text, comments, creator profiles and media metadata. It does not store
Cookie/request headers or full upstream HTTP response bodies. Media files are
not downloaded automatically in V1.

Requests are sequential with a configurable delay and bounded pagination.
Cookie is supplied by the user after normal login. QR/SMS login and automated
security challenge handling remain disabled. Search time filters are not
implemented. Only collect material the account is authorized to access and
respect platform terms, privacy, rate limits and retention requirements.

## Error model
Errors must be structured, non-secret, and attributable to a platform/query. Never log API keys, cookies, authorization headers, or full credential-bearing URLs.


## Zhihu Connector V1

Executable implementation: `integrations/zhihu/`; upstream `KrisTHL181/zhihu-toolkit` is pinned as a Git submodule in `third_party/zhihu-toolkit` (MIT, commit `35736812c3d21bb6b2850818d2355d4f82b05051`).

Supported operations:
- Search Zhihu questions and column articles with bounded `max_items`.
- Read answer, question and column article bodies as Markdown.
- Search public user profiles and fetch a public user profile.
- Collect search metadata and optionally fetch full text into the shared SQLite ledger.

Authentication uses a user-provided Cookie saved by the upstream toolkit under `data/zhihu-cli/` with owner-only permissions. The adapter uses `direct_sessions(captcha_handler="ignore")`, a minimum one-request-per-second rate limit, strict HTTPS host validation and bounded result limits. CAPTCHA solving and anti-bot bypass are not performed.

Search cursors and comments are not exposed in V1; the upstream search wrapper does not provide resumable offsets and its recursive comment-reply traversal is not bounded to the required strict limit. The connector exposes read-only MCP tools only.


## Reddit Connector V1

Executable implementation: `integrations/reddit/`; dependency: Async PRAW, using Reddit's OAuth Data API in read-only mode. Credentials are per-user `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, and truthful `REDDIT_USER_AGENT` environment variables.

Supports bounded post search, post/body fetch, bounded comment fetch, public user profile fetch, and SQLite collection. Global user search is explicitly unsupported. No write operations or HTML scraping are exposed.
