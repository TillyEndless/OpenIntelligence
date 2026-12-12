# Reddit MCP setup (read-only)

Open Intelligence uses the official Reddit Data API through Async PRAW. Reddit requires OAuth for API access; do not use copied browser cookies, anonymous scraping, or spoofed User-Agent values.

## 1. Register a Reddit application

Sign in to Reddit and create an application at https://www.reddit.com/prefs/apps. Choose the **script** application type for your own self-hosted, read-only research client. Record the client ID (the short identifier under the app name) and client secret. If Reddit does not grant Data API access to the application, follow Reddit's current developer access process rather than trying an unauthenticated endpoint.

## 2. Configure credentials

Edit the private project-root `.env` file (created by `./scripts/setup`) and set:

```dotenv
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...
REDDIT_USER_AGENT=macos:open-intelligence:v0.1 (by /u/your_reddit_username)
```

Use a truthful, descriptive User-Agent that identifies your app and Reddit username. Keep `.env` private (`chmod 600 .env`); never commit or paste credentials into chat. Restart the MCP client or API service after changing credentials.

## 3. MCP tools

- `reddit_search_posts(query, limit=20, subreddit="all", sort="relevance", time_filter="all")`: bounded post search.
- `reddit_fetch_post(url, max_comments=100)`: fetch a post and a bounded number of comments.
- `reddit_fetch_user_profile(username)`: fetch public account metadata.
- `reddit_collect_search(...)`: persist search results, optional post bodies and optional comments into the shared SQLite ledger.
- `research_search(source="reddit", query=..., limit=...)`: unified search entry point.
- `research_collect(source="reddit", query=..., limit=...)`: unified collection entry point (post body fetch; no comments by default).

Global user search is explicitly unsupported; the supported Data API does not provide a dependable global user-search endpoint.

## 4. Data policy and operational limits

- OAuth read-only mode only; no submit, vote, comment, message, follow, or moderation write actions.
- Requests use Async PRAW and a descriptive User-Agent; the library handles OAuth and rate-limit responses. Keep limits bounded and respect returned throttling.
- Reddit's Data API requires OAuth and use in accordance with Reddit's Developer Terms and Data API Terms. The current free-access guidance documents 100 queries per minute per OAuth client ID; this is an upper bound, not a target.
- Remove stored content and author-identifying data when content/accounts are deleted. Reddit recommends routinely deleting stored user data and content within 48 hours.
- Reddit prohibits using its content for model training without explicit consent.
- Do not treat this connector as an unrestricted archive or bulk export tool.
