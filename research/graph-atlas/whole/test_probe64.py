"""Synthetic tests. No network, lab or real issues required."""
import json
import unittest
from whole.probe64 import check, page, events_for


class Audit(unittest.TestCase):
    def embedded(self,records):
        row={}
        html='<script type="application/json">'+json.dumps({"tree":records})+'</script>'
        v=page(html,dict(node_id="n",title="a",body="b"),row)
        return row,v

    def test_absence(self):
        row,v=self.embedded([dict(id="n",title="a",body="b"),dict(id="m",lastEditedAt=None)])
        self.assertEqual(row["edit_present"],0)
        self.assertNotIn("edit_null",row)
        self.assertIsNone(v)

    def test_explicit_null(self):
        row,v=self.embedded([dict(__id="n",title="a",body="b",lastEditedAt=None)])
        self.assertEqual((row["edit_present"],row["edit_null"],row["same_text"]),(1,1,1))
        self.assertIn("lastEditedAt",v)

    def test_html_or_split_record(self):
        row,v=self.embedded([dict(id="n",bodyHTML="b",title="a",lastEditedAt=None),
                             dict(id="n",body="b")])
        self.assertEqual(row["edit_present"],1)
        self.assertIsNone(v)

    def test_changed_text(self):
        row,v=self.embedded([dict(id="n",title="a",body="c",lastEditedAt=None)])
        self.assertEqual(row["same_text"],0)

    def test_missing_page(self):
        class Client:
            def get(self,*args):
                return [],{"link":'<https://example.org/>; rel="next"'}
        self.assertIsNone(events_for(Client(),"/fixed","a",{}))

    def test_bridge(self):
        link=dict(issue="GHPROJECT-1",repo="project",committed=1,fix="a"*40)
        self.assertEqual(check(link,{"number":1,"url":"https://api.github.com/repos/apache/project/issues/1",
                                     "pull_request":{}}),"pull")


if __name__=="__main__":
    unittest.main()
