import unittest

from integrations.registry import registry
from integrations.zhihu.adapter import ZhihuAdapter


class ConnectorRegistryTests(unittest.TestCase):
    def test_zhihu_is_registered_and_constructible(self):
        self.assertIn("zhihu", {item["id"] for item in registry.names()})
        self.assertIsInstance(registry.create("zhihu"), ZhihuAdapter)

    def test_unknown_connector_fails_closed(self):
        with self.assertRaises(ValueError):
            registry.create("unknown-platform")


if __name__ == "__main__":
    unittest.main()
