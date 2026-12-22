import unittest

from whole.transfer_audit67 import block_p, family, kind, path_rows, account, combined


class Transfers(unittest.TestCase):
    def test_grouped_signs(self):
        self.assertEqual(block_p({}),1.)
        self.assertEqual(block_p({"a":1,"b":1,"c":1}),.25)
        self.assertEqual(block_p({"a":2,"c":1}),.5)
        self.assertEqual(block_p({"a":2,"c":-2}),1.)
        self.assertEqual(family("maven2-example"),family("maven-plugin"))

    def test_overlapping_shapes(self):
        self.assertEqual(kind("DUD"),"multi")
        self.assertEqual(kind("UU"),"direct")
        edits={"a":{4:dict(seq="UDD",shape="siblings",ids="1 2 3 4",call=3,clean=1),
                    7:dict(seq="DDU",shape="shared",ids="1 5 6 7",call=3,clean=0)},
               "b":{2:dict(seq="",shape="none",ids="",call=30,clean=0)}}
        by={(r["view"],r["shape"]):(r["withReport"],r["methods"])
            for r in path_rows("hard",set(edits),edits)}
        self.assertEqual(by["original","any"],(1,2))
        self.assertEqual(by["production","any"],(1,1))
        self.assertEqual(by["original","siblings"],(1,1))
        self.assertEqual(by["production","shared"],(0,0))
        self.assertEqual(by["production","uncovered"],(1,2))

    def test_union(self):
        base={"x":4,"y":12,"z":21}
        marks={(k,"producer"):{1} for k in base}
        for a in ("siblings","production"):
            marks.update({("x",a):{1},("y",a):{2},("z",a):{1}})
        actual=list(combined("all",set(base),base,marks))
        for r in actual:
            self.assertEqual((r["ceiling"],r["distinctEdits"]),(3,4))
            self.assertEqual((r["bothOnMiss"],r["bothSameEditOnMiss"]),(2,1))

    def test_control_uses_own_marks_and_bound(self):
        ref=dict(test="producers66",panel="historical",group="hard",arm="shift",reports=2,
                 edits=2,before=1,hits=1,gained=1,lost=1,active=2,editBefore=1,editHits=1,
                 editGains=1,editLosses=1,gains="new",losses="old",ceiling=1,markedReports=0)
        cases={"new":dict(repo="r",distant=11,shift=9,shiftN=2),
               "old":dict(repo="s",distant=10,shift=12,shiftN=1)}
        edits={"new":{9:dict(selected=0,distant=11,shift=9)},"old":{3:dict(selected=0,distant=10,shift=12)}}
        metrics={("new","shift"):dict(marked=2,markedIDs="9",markedEdits=1,entered=2,
                                      enteredEdits=1,dropped=2,droppedEdits=0),
                 ("old","shift"):dict(marked=1,markedIDs="",markedEdits=0,entered=1,
                                      enteredEdits=0,dropped=1,droppedEdits=1)}
        stats=account(ref,set(cases),cases,edits,metrics)
        self.assertEqual(stats["ceiling"],2)
        self.assertEqual(stats["addedOther"],2)
        self.assertEqual(stats["activeNoMatch"],1)


if __name__=="__main__":
    unittest.main()
