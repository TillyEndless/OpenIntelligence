import unittest
from unittest.mock import patch

from integrations.zhihu.adapter import ZhihuAdapter, _disable_automatic_challenges, _error_status, _normalise_result, _safe_error, _valid_url


class ZhihuAdapterTests(unittest.IsolatedAsyncioTestCase):
    def test_url_validation_is_https_and_host_restricted(self):
        self.assertTrue(_valid_url("https://www.zhihu.com/answer/123"))
        self.assertTrue(_valid_url("https://zhuanlan.zhihu.com/p/123"))
        self.assertFalse(_valid_url("http://www.zhihu.com/answer/123"))
        self.assertFalse(_valid_url("https://evil.example/answer/123"))
        self.assertFalse(_valid_url("https://www.zhihu.com.evil.example/answer/123"))

    def test_automatic_captcha_and_eo_bot_handlers_are_disabled(self):
        class FakeSession:
            disabled_challenges = set()
        session = FakeSession()
        _disable_automatic_challenges(session)
        self.assertEqual(session.disabled_challenges, {"captcha", "eo_bot"})

    def test_auth_and_risk_control_errors_are_classified_without_query_tokens(self):
        exc = RuntimeError("account verification need_login=true https://www.zhihu.com/account/unhuman?session=secret-token")
        self.assertEqual(_error_status(exc), "auth_required")
        safe = _safe_error(exc)
        self.assertNotIn("secret-token", safe)
        self.assertNotIn("?session=", safe)
        self.assertEqual(_error_status(RuntimeError("risk control 403")), "blocked")

    def test_search_result_normalization(self):
        item = _normalise_result({"type": "article", "id": "42", "title": "Infra",
                                  "url": "https://zhuanlan.zhihu.com/p/42",
                                  "stats": {"voteup_count": 12, "comment_count": 3}}, "AI Infra")
        self.assertEqual(item["source_id"], "zhihu:article:42")
        self.assertEqual(item["platform"], "zhihu")
        self.assertEqual(item["engagement"]["voteup_count"], 12)

    async def test_search_rejects_empty_query_and_cursor(self):
        adapter = ZhihuAdapter()
        with self.assertRaises(ValueError):
            await adapter.search(" ")
        with self.assertRaises(ValueError):
            await adapter.search("AI Infra", cursor="next")

    async def test_fetch_rejects_external_url_before_network(self):
        adapter = ZhihuAdapter()
        with self.assertRaises(ValueError):
            await adapter.fetch_document("https://example.com/answer/123")

    async def test_search_uses_normalized_result_contract(self):
        normalized = _normalise_result({"type": "question", "id": "123", "title": "GPU inference",
                                        "url": "https://www.zhihu.com/question/123", "answer_count": 7}, "GPU")
        with patch("integrations.zhihu.adapter._search_sync", return_value={
            "platform": "zhihu", "query": "GPU", "status": "success",
            "results": [normalized], "next_cursor": None, "errors": []
        }) as mocked:
            result = await ZhihuAdapter().search("GPU", limit=5)
        mocked.assert_called_once()
        self.assertEqual(result["results"][0]["source_id"], "zhihu:question:123")


if __name__ == "__main__":
    unittest.main()
