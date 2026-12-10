# Source Access Audit — 2026-12-10

| Platform | Status | Tested capability | Limitation |
|---|---|---|---|
| Google/Web Search | success | Search and read pages/PDFs | Search index coverage is not exhaustive. |
| Reddit | partial | Browser search page and AI summary readable | Visible post results were mostly irrelevant; no useful primary discussion captured. |
| X | partial | Archived mirror of Z.ai X announcement found | No live X connector or direct search validated; archive mirrors may be stale. |
| Hacker News | success | Search result and discussion/comments readable | Comments are anecdotal and must be attributed to commenters. |
| GitHub | success | GitHub Connector search and fetch of repos, PRs, tags | Code activity is not proof of deployment reliability. |
| arXiv | success | Paper search, abstract, HTML full text | Paper conclusions remain workload-specific. |
| Xiaohongshu | partial | Existing browser tab exposed a note and 44 comments | Not a repeatable broad search API; page was an existing open tab. |
| Zhihu | partial | Signed-in search page and AI-generated summary readable | Summary is AI-generated; underlying source links need independent verification. |
| Quora | blocked | Web search attempted | robots.txt blocked access; no page content collected. |

## Operational decision
- Use Google/Web Search, GitHub, arXiv, HN as the reliable V0.1 research backbone.
- Use Reddit, X, Xiaohongshu, Zhihu as supplemental sources with explicit access labels and source-level quality checks.
- Keep Quora as blocked until an authorized, compliant interface is available.
- Never report a blocked/unsupported platform as an empty search.
- Never count an archive mirror or platform AI summary as an independent primary source.
