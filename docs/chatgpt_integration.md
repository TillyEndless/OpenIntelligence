# ChatGPT and Codex Integration

## What is implemented

The service exposes Streamable HTTP MCP at `/mcp`, protected by Bearer authentication.
The MCP tool list includes:
- `research_search(source, query, limit)`
- `research_collect(source, query, limit, include_comments)`
- XHS-specific note, creator, comment and ledger tools.

The REST API also has an OpenAPI description at `openapi.yaml`.

## ChatGPT plan and product boundary

As of 10 December 2026, OpenAI's current Help Center says custom MCP server connections and full MCP support on ChatGPT web are available to Business and Enterprise/Edu workspaces. The article's FAQ separately describes Pro access for read/fetch-style custom connectors; it does not list Plus as eligible for custom MCP connections. Deep Research custom apps are read/fetch only, not write actions.

Personal ChatGPT accounts (including Plus) also cannot create new custom GPTs according to the current GPT creation Help Center article. Therefore, do not assume the Plus account can attach this MCP server directly to a Project or create a GPT Action as a workaround.

Official references:
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- https://help.openai.com/en/articles/8554397-creating-and-editing-gpts
- https://help.openai.com/en/articles/9442513-configuring-actions-in-gpts

If the user has access to an eligible Business/Enterprise/Edu workspace, add the custom MCP server from Plugins > Add custom MCP server, use the HTTPS endpoint ending in `/mcp`, configure Bearer authentication, review the tools and risk warning, and test before publishing. Pro access, where available, should be limited to read/fetch tools; disable collection/write tools for a Deep Research connection.

## Codex

The existing local stdio launcher remains available:

    ./scripts/xhs-mcp

The Streamable HTTP server can also be registered in a Codex client that supports remote MCP using the HTTPS `/mcp` endpoint and Bearer token. Do not place the Xiaohongshu Cookie in Codex config; only the separate Open Intelligence API token is used for client authentication.

## Current deployment status

The API and MCP protocol run locally on port 8000. Docker Compose is configured for a loopback-only deployment. A public endpoint still requires either a stable named HTTPS tunnel/domain or an eligible OpenAI Secure MCP Tunnel. Anonymous Cloudflare Quick Tunnel provisioning returned HTTP 429 during this setup, so no public hostname is currently active.
