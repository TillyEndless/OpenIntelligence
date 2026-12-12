import unittest

from integrations.xiaohongshu.mcp_server import mcp


class MCPServerTests(unittest.TestCase):
    def test_expected_tools_are_registered(self):
        names = {tool.name for tool in mcp._tool_manager.list_tools()}
        self.assertTrue({
            "xhs_search_notes", "xhs_search_users", "xhs_fetch_note",
            "xhs_fetch_comments", "xhs_fetch_user_profile", "xhs_fetch_user_notes",
            "xhs_collect_search", "xhs_collect_user", "xhs_ledger_stats",
            "zhihu_search", "zhihu_fetch_document", "zhihu_search_users",
            "zhihu_fetch_user_profile", "zhihu_collect_search",
            "research_search", "research_collect",
            "reddit_search_posts", "reddit_fetch_post", "reddit_fetch_user_profile", "reddit_collect_search",
        }.issubset(names))


if __name__ == "__main__":
    unittest.main()
