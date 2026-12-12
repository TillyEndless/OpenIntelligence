import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from integrations.reddit.adapter import RedditAdapter, _created, _submission_item, _valid_post_url

class RedditAdapterTests(unittest.IsolatedAsyncioTestCase):
    def test_url_validation(self):
        self.assertTrue(_valid_post_url('https://www.reddit.com/r/MachineLearning/comments/abc123/title/'))
        self.assertTrue(_valid_post_url('https://redd.it/abc123'))
        self.assertFalse(_valid_post_url('http://www.reddit.com/r/x/comments/abc123/a/'))
        self.assertFalse(_valid_post_url('https://evil.example/r/x/comments/abc123/a/'))
        self.assertFalse(_valid_post_url('https://www.reddit.com/user/foo/'))

    def test_submission_normalization(self):
        post = SimpleNamespace(id='abc123', permalink='/r/test/comments/abc123/title/', title='GPU inference',
            author='alice', created_utc=1700000000, selftext='body', score=42, upvote_ratio=0.95,
            num_comments=7, subreddit='test', subscribers=1000, is_self=True, link_flair_text='Research',
            over_18=False, spoiler=False, locked=False, stickied=False, domain='self.test', url_overridden_by_dest=None)
        item = _submission_item(post, 'GPU')
        self.assertEqual(item['source_id'], 'reddit:submission:abc123')
        self.assertEqual(item['platform'], 'reddit')
        self.assertEqual(item['engagement']['score'], 42)
        self.assertIn('www.reddit.com', item['url'])

    async def test_missing_credentials_returns_explicit_error(self):
        with patch.dict(os.environ, {}, clear=True):
            adapter = RedditAdapter()
            result = await adapter.search('AI Infra', limit=3)
        self.assertEqual(result['status'], 'error')
        self.assertIn('REDDIT_CLIENT_ID', result['error'])

    async def test_search_validates_limits_and_filters(self):
        adapter = RedditAdapter()
        with self.assertRaises(ValueError): await adapter.search('AI', limit=0)
        with self.assertRaises(ValueError): await adapter.search('AI', sort='unknown')
        with self.assertRaises(ValueError): await adapter.search('AI', subreddit='../bad')

    async def test_fetch_rejects_external_url_before_network(self):
        with self.assertRaises(ValueError): await RedditAdapter().fetch_post('https://evil.example/x')

    async def test_user_search_is_explicitly_unsupported(self):
        result = await RedditAdapter().search_users('AI Infra')
        self.assertEqual(result['status'], 'unsupported')

if __name__ == '__main__': unittest.main()
