# Xiaohongshu MCP setup

The local stdio MCP server exposes the same adapter and collection pipeline used by the CLI.

## Install

From the repository root:

```bash
./scripts/setup-xhs
./scripts/xhs set-cookie
./scripts/xhs status
```

The installer uses the repository's isolated `.venv`. Cookie values are entered through hidden terminal input and stored in the ignored project-root `.env` file with mode `0600`.

## Start

```bash
./scripts/xhs-mcp
```

The process speaks MCP over stdio. An MCP client launches and manages it; do not type commands into its terminal.

## Registered tools

- `xhs_search_notes(query, limit, cursor)`
- `xhs_search_users(query, limit, page)`
- `xhs_fetch_note(url, include_comments)`
- `xhs_fetch_comments(url, max_top_level, max_replies_per_comment, max_top_pages)`
- `xhs_fetch_user_profile(url)`
- `xhs_fetch_user_notes(url, max_notes)`
- `xhs_collect_search(query, limit, fetch_details, include_comments, max_comment_pages)`
- `xhs_collect_user(url, max_notes, fetch_details, include_comments)`
- `xhs_ledger_stats()`

Collection tools write to the local ignored database at `data/xiaohongshu.sqlite3`.

## Codex configuration

Add to `~/.codex/config.toml`, replacing the path with the absolute path to your clone:

```toml
[mcp_servers.open-intelligence-xhs]
command = "/absolute/path/to/OpenIntelligence/scripts/xhs-mcp"
args = []
```

## Claude Desktop and JSON stdio clients

Add to the client's MCP configuration:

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

Restart the MCP client after saving. Do not duplicate the Cookie in the MCP client configuration.

## Transport boundary

This is a local stdio server for desktop clients that can launch a command. ChatGPT web and other remote clients require the optional authenticated Streamable HTTP service described in [remote_service.md](remote_service.md).
