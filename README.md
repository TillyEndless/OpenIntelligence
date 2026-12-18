# Open Intelligence

A self-hostable social-media research MCP. The current production connectors are **Xiaohongshu (小红书)**, **Zhihu (知乎)**, and **Reddit**; the connector interface is designed so additional platforms can be added without changing the MCP deployment workflow.

- Local MCP over stdio for Codex, Claude Desktop, Cursor, and other MCP clients.
- Optional authenticated Streamable HTTP API for remote MCP clients.
- Search, note reading, creator search/profile/posts, bounded comments/replies, and a local SQLite research ledger.
- Credentials stay on the user's machine. Each user supplies their own Cookie from a normally authenticated session.

> Platform coverage is explicit: this release implements Xiaohongshu, Zhihu, and Reddit. Other platforms are not advertised as working until their adapters are implemented and tested.

## Quick start (macOS / Linux)

### 1. Clone the repository and its upstream dependency

```bash
git clone --recurse-submodules https://github.com/TillyEndless/OpenIntelligence.git
cd OpenIntelligence
```

If you already cloned without submodules:

```bash
git submodule update --init --recursive
```

### 2. Install the local connector

Requires Python 3.10+ (Python 3.11 recommended), Node.js (for the upstream signing runtime), and Git.

```bash
./scripts/setup
```

The script creates an isolated `.venv`, initializes the pinned Spider_XHS and zhihu-toolkit submodules, installs all connector dependencies, and creates a private `.env` from the example if one does not exist.

### 3. Add your own Xiaohongshu Cookie

Sign in to Xiaohongshu normally in your browser. Then run:

```bash
./scripts/xhs set-cookie
./scripts/xhs status
```

Cookie input is hidden. The CLI checks for the required `a1` and `web_session` fields and writes `.env` with owner-only permissions (`0600`). Never share or commit this file.

### 4. Connect your MCP client

Start the server manually to verify the installation:

```bash
./scripts/xhs-mcp
```

This is an MCP stdio process; an MCP client should launch it. Do not type shell commands into its terminal.

**Codex** — add to `~/.codex/config.toml`:

```toml
[mcp_servers.open-intelligence-xhs]
command = "/absolute/path/to/OpenIntelligence/scripts/xhs-mcp"
args = []
```

**Claude Desktop / JSON MCP clients** — add to the client's MCP configuration:

```json
{
  "mcpServers": {
    "open-intelligence-xhs": {
      "command": "/absolute/path/to/OpenIntelligence/scripts/xhs-mcp",
      "args": []
    }
  }
}
```

Replace the example path with the absolute path on your computer, then restart the MCP client. Do not put Cookie values in the MCP configuration.

## Available MCP tools

| Tool | Purpose |
|---|---|
| `xhs_search_notes` | Search public notes by keyword; supports bounded pagination |
| `xhs_search_users` | Search public creator profiles |
| `xhs_fetch_note` | Read a note's detail page |
| `xhs_fetch_comments` | Fetch bounded comments and replies |
| `xhs_fetch_user_profile` | Read a public creator profile |
| `xhs_fetch_user_notes` | Fetch a bounded set of creator notes |
| `xhs_collect_search` | Search and persist results/details/comments |
| `xhs_collect_user` | Collect a creator profile and recent notes |
| `xhs_ledger_stats` | Inspect local collection counts |

## Useful CLI commands

```bash
./scripts/xhs --help
./scripts/xhs collect-search --query "AI Infra" --limit 20
./scripts/xhs search-users --query "AI Infra" --limit 10
./scripts/xhs collect-user --url "https://www.xiaohongshu.com/user/profile/..."
./scripts/xhs stats
./scripts/xhs runs
./scripts/xhs export --output xhs-export.jsonl
```

The local SQLite ledger defaults to `data/xiaohongshu.sqlite3`; it is private local state and is Git-ignored. Media URLs/metadata are indexed, but media files are not downloaded automatically.

## Zhihu connector

The repository also includes a read-only Zhihu connector backed by the MIT-licensed, pinned [zhihu-toolkit](https://github.com/KrisTHL181/zhihu-toolkit) library.

Configure your own Zhihu login (Cookie input is hidden):

```bash
./scripts/zhihu-auth
./scripts/zhihu auth status
```

Available tools include `zhihu_search`, `zhihu_fetch_document`, `zhihu_search_users`, `zhihu_fetch_user_profile`, and `zhihu_collect_search`. The unified `research_search(source="zhihu", ...)` and `research_collect(source="zhihu", ...)` entry points are also available. See [Zhihu MCP setup](docs/zhihu_mcp_setup.md) for details and limitations.

The Zhihu integration exposes read-only search and fetch operations. It does not expose publishing or social interaction tools, and it does not automate CAPTCHA or anti-bot challenges. Comment collection and resumable search cursors are not enabled in this release.

## Reddit connector

Reddit is integrated through the official Reddit Data API using [Async PRAW](https://asyncpraw.readthedocs.io/), in OAuth read-only mode. Each user must register their own Reddit app and supply its credentials; this connector does not scrape logged-out HTML or use browser cookies.

Add these values to your private `.env`:

```dotenv
REDDIT_CLIENT_ID=your_app_client_id
REDDIT_CLIENT_SECRET=your_app_client_secret
REDDIT_USER_AGENT=macos:open-intelligence:v0.1 (by /u/your_reddit_username)
```

MCP tools: `reddit_search_posts`, `reddit_fetch_post`, `reddit_fetch_user_profile`, and `reddit_collect_search`. Unified search also supports `research_search(source="reddit", query="AI Infra", limit=10)`. Search supports `subreddit`, `sort`, and `time_filter`; post collection can optionally fetch a bounded number of comments. Global user search is not provided because the supported Data API does not expose a dependable global user-search endpoint.

See [Reddit connector setup](docs/reddit_mcp_setup.md). Reddit API access requires OAuth and is subject to Reddit's Developer Terms, Data API Terms, rate limits, and deletion/retention requirements. Do not use collected Reddit content for model training without Reddit's explicit consent.

## Optional remote MCP (Streamable HTTP)

For clients that cannot launch a local process, the repository also includes an authenticated HTTP service:

```bash
cp .env.example .env
chmod 600 .env
# Set XHS_COOKIE (if using XHS) and a random OPEN_INTELLIGENCE_API_TOKEN (at least 32 characters).
# For Zhihu, first run ./scripts/zhihu-auth on the host.
docker compose up --build -d
```

The service binds to `127.0.0.1:8000` by default. Reddit OAuth values in `.env` are loaded by the API service and shared MCP tools. Put it behind your own HTTPS reverse proxy or tunnel before exposing it remotely. Keep the API token and Cookie private; do not expose the service directly to the public internet without TLS and authentication. See [Remote service deployment](docs/remote_service.md).

### macOS: keep the remote MCP and API services current

For the personal Mac + OpenAI Tunnel setup, install persistent per-user LaunchAgents once:

```bash
./scripts/oi-service install
./scripts/oi-service status
```

This manages the local Streamable HTTP API (`127.0.0.1:8000`) and the existing `open-intelligence` tunnel-client profile. Both start at login and are restarted by macOS if they exit. It does not change the tunnel ID, runtime key, `.env`, Zhihu profile, or local database. To stop/start/restart them, use `./scripts/oi-service stop|start|restart`.

**Use `./scripts/update` instead of plain `git pull`** when updating this Mac. It fast-forwards Git, updates submodules and Python dependencies, then restarts both services so the running MCP tool catalog and API registry cannot remain on stale code. Logs are written under `logs/`.

## Safety, privacy, and platform limits

- Uses a Cookie supplied by the user from a normally authenticated session.
- Does not automate QR/SMS login, defeat CAPTCHA, or bypass security challenges.
- Requests are sequential and bounded; do not increase request rates to evade platform controls.
- Unofficial web endpoints can change or stop working at any time.
- Respect Xiaohongshu's terms, applicable law, privacy, and data-retention requirements. Only access content you are authorized to view.
- The local database stores normalized metadata and content you explicitly collect. Keep it private and delete it when no longer needed.

## Development

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_xiaohongshu_*.py' -v
```

See [Xiaohongshu connector details](integrations/xiaohongshu/README.md), [local MCP setup](docs/xiaohongshu_mcp_setup.md), [Zhihu MCP setup](docs/zhihu_mcp_setup.md), and [third-party notices](THIRD_PARTY_NOTICES.md).
