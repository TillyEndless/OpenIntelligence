# Zhihu connector setup

The Zhihu connector uses the upstream [KrisTHL181/zhihu-toolkit](https://github.com/KrisTHL181/zhihu-toolkit) project, pinned as a Git submodule at `third_party/zhihu-toolkit`. The upstream license is MIT. Open Intelligence exposes a read-only subset through its own connector contract and MCP tools.

## Install

From the repository root:

```bash
./scripts/setup
```

The setup script initializes both upstream submodules, creates the project virtual environment, installs the Xiaohongshu dependencies, and installs the pinned Zhihu toolkit in editable mode.

## Configure your own Zhihu login

1. Sign in to Zhihu normally in your browser.
2. Open browser Developer Tools → Network and copy the Cookie header from a request to `www.zhihu.com`.
3. Run:

   ```bash
   ./scripts/zhihu-auth
   ```

   The Cookie is entered with hidden terminal input and passed directly to the upstream credential parser. The toolkit stores it under `data/zhihu-cli/cache/profiles/`; POSIX permissions are owner-only (directories `0700`, credential files `0600`). The data directory is Git-ignored.

4. Verify the profile:

   ```bash
   ./scripts/zhihu auth status
   ```

Do not commit, share, or paste the Cookie into ChatGPT, shell history, MCP configuration, or issue reports.

## Local MCP tools

Start the combined social connector MCP server:

```bash
./scripts/xhs-mcp
```

The server exposes:

- `zhihu_search(query, limit, kinds)`: search questions and column articles.
- `zhihu_fetch_document(url)`: fetch an answer, question, or column article as Markdown.
- `zhihu_search_users(query, limit)`: search public user profiles.
- `zhihu_fetch_user_profile(url)`: fetch a public user profile.
- `zhihu_collect_search(query, limit, fetch_details)`: save normalized search results and optionally fetched text to the shared SQLite ledger.
- `research_search(source="zhihu", query, limit)`: unified connector entry point.
- `research_collect(source="zhihu", query, limit)`: unified collection workflow.

The existing Codex stdio configuration remains unchanged; see [xiaohongshu_mcp_setup.md](xiaohongshu_mcp_setup.md). Restart the MCP client after pulling the new version.

## Scope and safety

- Read-only operations only. Publishing, voting, following, messaging, and other write operations are not exposed.
- Search supports questions and column articles. It does not currently expose a resumable offset cursor.
- Full-text reading supports answer, question, and column article URLs on the two official Zhihu HTTPS hosts.
- Comment collection is disabled in this release because the upstream recursive reply traversal cannot currently be bounded to the strict limits required by this connector.
- The connector uses `direct_sessions(captcha_handler="ignore")`: it does not solve CAPTCHAs or automate anti-bot challenges. A sign-in gate or risk-control response is returned as an explicit failure; complete any required verification manually in the official browser and refresh your Cookie.
- Requests are rate-limited to approximately one request per second per operation. Keep collection limits small and respect platform terms, privacy and retention requirements.
- Unofficial web endpoints and request signatures can change without notice.

## Docker / remote MCP

The Docker image installs the same pinned toolkit submodule. The API service stores Zhihu credential profiles in `/app/data/zhihu-cli`, backed by the existing `./data` volume. Configure the Cookie on the host first using `./scripts/zhihu-auth`; then restart the service. Keep the service loopback-bound and put it behind HTTPS before remote access.
