---
name: multi_platform_search
description: Search configured platforms and preserve per-platform coverage and failure states.
---
# Multi-platform Search
1. Execute planned queries using available authorized tools.
2. Keep platform results and status separate.
3. Log query, round, timestamp, result count, and errors.
4. Normalize URLs and retain original URLs.
5. Mark metadata-only, snippet-only, partial, or full-text-read.
6. Never convert blocked/auth-required/unsupported into empty.
7. Flag reposts and likely common-origin duplicates.

Output: query ledger and objects conforming to `schemas/search_result.schema.json`.
