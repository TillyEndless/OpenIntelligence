import unittest
from integrations.xiaohongshu.adapter import XiaohongshuAdapter


class FakeUserApi:
    def search_user(self, query, page=1):
        return True, "success", {"data": {"has_more": False, "users": [
            {"id": "65abcdef1234567890abcdef", "name": "Researcher", "fans": "123",
             "note_count": 8, "xsec_token": "token", "image": "https://example.com/avatar.jpg"}
        ]}}

    def get_user_info(self, user_id):
        return True, "success", {"data": {"basic_info": {"nickname": "Researcher", "desc": "Bio"}}}

    def get_user_note_info(self, user_id, cursor, xsec_token, xsec_source):
        return True, "success", {"data": {"notes": [], "has_more": False, "cursor": ""}}


class UserAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_user_search_normalizes_name_and_stats(self):
        adapter = XiaohongshuAdapter(cookie="")
        adapter._client = lambda: FakeUserApi()
        result = await adapter.search_users("Researcher")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["results"][0]["title"], "Researcher")
        self.assertEqual(result["results"][0]["engagement"]["followers"], "123")
        self.assertIn("xsec_token=token", result["results"][0]["url"])

    async def test_profile_and_user_posts(self):
        adapter = XiaohongshuAdapter(cookie="")
        adapter._client = lambda: FakeUserApi()
        url = "https://www.xiaohongshu.com/user/profile/65abcdef1234567890abcdef?xsec_token=token"
        profile = await adapter.fetch_user_profile(url)
        self.assertEqual(profile["author"], "Researcher")
        notes = await adapter.fetch_user_notes(url, max_notes=5)
        self.assertEqual(notes["status"], "empty")
        self.assertEqual(notes["count"], 0)

    async def test_rejects_non_profile_url(self):
        adapter = XiaohongshuAdapter(cookie="")
        result = await adapter.fetch_user_profile("https://example.com/user/profile/12345678")
        self.assertEqual(result["access_status"], "blocked")


if __name__ == "__main__":
    unittest.main()
