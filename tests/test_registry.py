import unittest

from integrations.registry import registry
from integrations.zhihu.adapter import ZhihuAdapter


class ConnectorRegistryTests(unittest.TestCase):
    def test_zhihu_is_registered_and_constructible(self):
        self.assertEqual({item["id"] for item in registry.names()}, {"xiaohongshu", "zhihu", "reddit"})
        self.assertIsInstance(registry.create("zhihu"), ZhihuAdapter)
        from integrations.reddit.adapter import RedditAdapter
        self.assertIsInstance(registry.create("reddit"), RedditAdapter)

    def test_unknown_connector_fails_closed(self):
        with self.assertRaises(ValueError):
            registry.create("unknown-platform")


if __name__ == "__main__":
    unittest.main()
