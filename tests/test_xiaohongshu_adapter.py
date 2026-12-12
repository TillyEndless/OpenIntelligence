import unittest

from integrations.xiaohongshu.adapter import (
    XiaohongshuAdapter, _error_status, _normalize, _url, _time,
)


def note(note_id, title):
    return {"id": note_id, "xsec_token": "token-" + note_id,
            "note_card": {"title": title, "desc": "Description",
                          "user": {"nickname": "author"}}}


class FakeApi:
    def __init__(self):
        self.items = [note("65abcdef1234567890abc001", "one"),
                      note("65abcdef1234567890abc002", "two"),
                      note("65abcdef1234567890abc003", "three")]

    def search_note(self, query, page=1):
        return True, "success", {"data": {"items": self.items, "has_more": False}}

    def get_note_info(self, url):
        return True, "success", {"data": {"items": [
            {"note_card": {"title": "Fetched title", "desc": "Fetched body",
                           "user": {"nickname": "note author"}}}]}}

    def get_note_out_comment(self, note_id, cursor, token):
        return True, "success", {"data": {"comments": [{"id": "c1", "content": "hello"}],
                                          "cursor": "next", "has_more": True}}




class EmptyDetailApi(FakeApi):
    def get_note_info(self, url):
        return True, "当前笔记暂时无法浏览", {
            "success": True, "code": -1, "msg": "当前笔记暂时无法浏览", "data": {}
        }


class NormalizationTests(unittest.TestCase):
    def test_normalizes_card(self):
        item = note("65abcdef1234567890abcdef", "Example")
        item["note_card"]["time"] = 1735689600000
        item["note_card"]["interact_info"] = {"liked_count": "12"}
        result = _normalize(item, "qid")
        self.assertEqual(result["title"], "Example")
        self.assertEqual(result["author"], "author")
        self.assertEqual(result["engagement"]["likes"], "12")
        self.assertIn("xsec_token=token-", result["url"])

    def test_rejects_bad_note_id(self):
        self.assertIsNone(_url({"id": "../../etc/passwd"}))

    def test_epoch_milliseconds(self):
        self.assertEqual(_time({"time": 1735689600000}), "2025-01-01T00:00:00+00:00")

    def test_challenge_classification(self):
        self.assertEqual(_error_status("461 risk control"), "blocked")

    def test_auth_classification(self):
        self.assertEqual(_error_status("web_session invalid"), "auth_required")


class AdapterBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_cookie_does_not_make_network_request(self):
        result = await XiaohongshuAdapter(cookie="").search("AI Infra")
        self.assertEqual(result["status"], "auth_required")

    async def test_unimplemented_time_filter_is_explicit(self):
        result = await XiaohongshuAdapter(cookie="").search("AI Infra", time_range="7d")
        self.assertEqual(result["status"], "unsupported")

    async def test_rejects_non_xhs_document_url(self):
        result = await XiaohongshuAdapter(cookie="").fetch_document(
            "https://example.com/explore/123456789")
        self.assertEqual(result["access_status"], "blocked")

    async def test_search_offset_cursor_does_not_drop_results(self):
        adapter = XiaohongshuAdapter(cookie="")
        adapter._client = lambda: FakeApi()
        first = await adapter.search("topic", limit=2)
        second = await adapter.search("topic", limit=2, cursor=first["next_cursor"])
        self.assertEqual([x["title"] for x in first["results"]], ["one", "two"])
        self.assertEqual(first["next_cursor"], "1:2")
        self.assertEqual([x["title"] for x in second["results"]], ["three"])
        self.assertIsNone(second["next_cursor"])


    async def test_empty_upstream_detail_is_not_misreported_as_partial_read(self):
        adapter = XiaohongshuAdapter(cookie="")
        adapter._client = lambda: EmptyDetailApi()
        url = "https://www.xiaohongshu.com/explore/65abcdef1234567890abc001?xsec_token=abc"
        result = await adapter.fetch_document(url, include_comments=False)
        self.assertEqual(result["access_status"], "unavailable")
        self.assertIsNone(result["content"])
        self.assertEqual(result["metadata"]["upstream_message"], "当前笔记暂时无法浏览")
        self.assertIn("no note detail data", result["metadata"]["error"])

    async def test_document_fetch_is_bounded_and_normalized(self):
        adapter = XiaohongshuAdapter(cookie="", max_comment_pages=1)
        adapter._client = lambda: FakeApi()
        url = "https://www.xiaohongshu.com/explore/65abcdef1234567890abc001?xsec_token=abc"
        result = await adapter.fetch_document(url)
        self.assertEqual(result["title"], "Fetched title")
        self.assertEqual(result["author"], "note author")
        self.assertEqual(len(result["comments"]), 1)
        self.assertTrue(result["metadata"]["comment_pages_capped"])


if __name__ == "__main__":
    unittest.main()
