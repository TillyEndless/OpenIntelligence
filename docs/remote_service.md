# Open Intelligence Remote Service

## Components

- Streamable HTTP MCP: `/mcp`
- Authenticated API: `/v1/*`
- Public liveness only: `/health`
- Registered source adapters: `xiaohongshu`, `zhihu`
- Persistent local ledger: `data/xiaohongshu.sqlite3`

Every path except `/health` requires `Authorization: Bearer <OPEN_INTELLIGENCE_API_TOKEN>`.
The token must be at least 32 characters. The API never returns the token or Cookie.

## Local Docker deployment

1. Ensure the existing project-root `.env` contains `XHS_COOKIE` if using Xiaohongshu. For Zhihu, configure the host profile with `./scripts/zhihu-auth`; the existing `./data` volume carries that private profile into the container.
2. Generate or retrieve the API token (the command prints it only when explicitly run):

       ./scripts/xhs-api-token

3. Add the current macOS UID/GID for the bind-mounted database:

       printf '\nLOCAL_UID=%s\nLOCAL_GID=%s\n' "$(id -u)" "$(id -g)" >> .env
       chmod 600 .env

   If these keys already exist, update them rather than appending duplicates.

4. Build and start:

       docker compose up -d --build

5. Verify:

       curl http://127.0.0.1:8000/health
       TOKEN="$(./scripts/xhs-api-token)"
       curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/v1/connectors

The Compose port binds to 127.0.0.1 by default. This intentionally does not expose
the service directly to the public internet.

## API

### Synchronous search

    curl -X POST http://127.0.0.1:8000/v1/search \
      -H "Authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"source":"xiaohongshu","query":"AI Infra","limit":10}'

### Asynchronous collection

    curl -X POST http://127.0.0.1:8000/v1/jobs/search \
      -H "Authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"source":"xiaohongshu","query":"AI Infra","limit":20,"include_comments":false}'

The response contains a `job_id`. Poll `GET /v1/jobs/{job_id}` until status is
success, partial, empty or failed. Recent jobs are available at `GET /v1/jobs`.

Other endpoints:
- `GET /v1/connectors`
- `POST /v1/jobs/user` (profile URL and max_notes)
- `GET /v1/ledger/stats`

## Remote HTTPS

For ChatGPT web or any remote MCP client, place a TLS-terminating reverse proxy
or a managed HTTPS tunnel in front of this service. Keep the application bound
to loopback and forward only HTTPS traffic to `127.0.0.1:8000`. Configure the
MCP endpoint as `https://YOUR_DOMAIN/mcp` and supply the Bearer token as the
client's API-key/Bearer authentication credential.

Do not set `OI_BIND_HOST=0.0.0.0` on an internet-facing machine without a
proper TLS reverse proxy, firewall, authentication and rate limiting. Do not
commit `.env`, Cookie values, API tokens or the SQLite database.

The service uses an in-process background task runner backed by persistent job
records. A server restart marks queued/running tasks as interrupted rather than
silently pretending they completed. For multi-worker or high-availability
deployment, replace this runner with a dedicated queue (e.g. Redis-backed
workers) before scaling beyond one application process.

## ChatGPT Research Workflow

The generic MCP tools `research_search(source, query, limit)` and
`research_collect(source, query, limit, include_comments)` use the connector
registry. The registered connectors are `xiaohongshu` and `zhihu`. Other sources are
not represented as implemented until their adapters are actually registered.


## macOS persistent services (personal remote MCP)

The repository includes `scripts/oi-service`, which creates two per-user LaunchAgents:

- `app.openintelligence.api`: starts `scripts/xhs-api` on loopback port 8000.
- `app.openintelligence.tunnel`: starts the existing `tunnel-client run --profile open-intelligence` process, which launches the combined stdio MCP server defined by the existing tunnel profile.

Install once after `scripts/setup` and tunnel-client configuration:

    ./scripts/oi-service install
    ./scripts/oi-service status

The LaunchAgents use `RunAtLoad` and `KeepAlive`, so they start at user login and recover after process exit. Use `./scripts/oi-service restart` after manual code changes. Prefer `./scripts/update` for normal updates; it performs a fast-forward pull, updates submodules/dependencies and reinstalls/restarts the LaunchAgents. Logs are stored in the repository's `logs/` directory.

The service manager does not store credentials in plist files. It relies on the existing private `.env`, Zhihu profile under `data/zhihu-cli`, and tunnel runtime key under `~/.config/tunnel-client/open-intelligence/`. Do not commit these files.
