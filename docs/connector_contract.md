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
6. Xiaohongshu, Zhihu, Quora via indexed results and user-provided URLs until a compliant, reliable interface is verified.

## Error model
Errors must be structured, non-secret, and attributable to a platform/query. Never log API keys, cookies, authorization headers, or full credential-bearing URLs.
