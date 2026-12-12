import tempfile
import unittest
from pathlib import Path
from integrations.reddit.pipeline import RedditPipeline
from integrations.xiaohongshu.storage import SourceLedger

class FakeAdapter:
    async def search(self, query, **kwargs):
        return {'status':'success','results':[{'source_id':'reddit:submission:abc','platform':'reddit','url':'https://www.reddit.com/r/test/comments/abc/title/','title':'test','access_status':'metadata_only'}]}
    async def fetch_post(self, url, max_comments=0):
        return {'source_id':'reddit:submission:abc','platform':'reddit','url':url,'title':'test','access_status':'full_text_read','content':'post body','comments':[]}

class RedditPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_collect_search_persists_document(self):
        with tempfile.TemporaryDirectory() as d:
            ledger=SourceLedger(Path(d)/'test.sqlite3')
            try:
                result=await RedditPipeline(FakeAdapter(),ledger,request_delay=0).collect_search('AI Infra',limit=1)
                self.assertEqual(result['status'],'success')
                self.assertEqual(result['items_found'],1)
                docs=list(ledger.export_documents())
                self.assertEqual(docs[0]['platform'],'reddit')
                self.assertEqual(docs[0]['content'],'post body')
            finally: ledger.close()

if __name__ == '__main__': unittest.main()
