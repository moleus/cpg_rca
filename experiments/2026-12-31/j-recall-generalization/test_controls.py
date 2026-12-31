"""Generated cases, never included in the observed results."""
import io
import unittest
from zipfile import ZipFile

from common import Exclude, start
start()
from align import map_old, confirm
from blind import as_project
from retrieval import corpus, rank

HEADER = b'--- a/src/main/java/p/App.java\n+++ b/src/main/java/p/App.java\n'
SRC = '''package p;
class App {
 int value(){
    int n = 0;
    return n;
 }
}
'''
EDIT = b'@@ -3,4 +3,4 @@\n  int value(){\n-    int n = 0;\n+    int n = 1;\n     return n;\n  }\n'


def archive(source):
    stream = io.BytesIO()
    with ZipFile(stream, 'w') as z:
        z.writestr('p/App.java', source.encode())
    stream.seek(0)
    return stream


def mapped(patch, src=SRC):
    jar = archive(src)
    ms, _ = corpus(as_project(jar))
    return map_old(jar, patch, [m.identity() for m in ms])


class Controls(unittest.TestCase):
    def test_change_and_cross_release(self):
        labels, info, checks = mapped(HEADER + EDIT)
        self.assertEqual(labels, [0])
        self.assertEqual(info['insertions'], 0)
        confirm(archive(SRC.replace('n = 0', 'n = 1')), checks)
        with self.assertRaisesRegex(Exclude, 'no_unique_transition'):
            confirm(archive(SRC), checks)

    def test_test_files_ignored(self):
        patch = HEADER.replace(b'/main/', b'/test/') + EDIT + HEADER + EDIT
        self.assertEqual(mapped(patch)[1]['hunks'], 1)

    def test_reject_partial_alignment(self):
        with self.assertRaisesRegex(Exclude, 'old_nonunique'):
            mapped(HEADER + EDIT + EDIT.replace(b'n = 0', b'n = 2'))

    def test_unique_old_hunk(self):
        with self.assertRaisesRegex(Exclude, 'old_nonunique'):
            mapped(HEADER + EDIT, SRC + SRC)

    def test_insert_inside_and_across_methods(self):
        insertion = b'@@ -4,2 +4,3 @@\n     int n = 0;\n+    n++;\n     return n;\n'
        self.assertEqual(mapped(HEADER + insertion)[1]['insertions'], 1)
        boundary = b'@@ -6,2 +6,3 @@\n  }\n+ int newer(){ return 1; }\n }\n'
        with self.assertRaisesRegex(Exclude, 'outside_method'):
            mapped(HEADER + boundary)

    def test_wrong_package(self):
        with self.assertRaisesRegex(Exclude, 'file_missing'):
            mapped(HEADER.replace(b'/p/', b'/q/') + EDIT)

    def test_budget_and_stale_class(self):
        methods = '\n'.join('int m%d(){return %d;}' % (i, i) for i in range(90))
        code = 'package p; class App {\n' + methods + '\n}'
        ms, _ = corpus(as_project(archive(code)))
        result = rank(ms, 'q.App.m88(App.java:4)')
        for order in result['order'].values():
            self.assertEqual(len(set(order)), 50)
            self.assertEqual(order, result['order']['BM25'])


class Accounting(unittest.TestCase):
    def test_loss_on_joint_hit(self):
        from summarize import metrics, PRIMARY
        row = dict(BM25='2 49 51')
        row[PRIMARY] = '2 51 9'
        row[PRIMARY + '_entries'] = 1
        row[PRIMARY + '_promotions'] = 1
        row[PRIMARY + '_promoted_targets'] = 1
        out = metrics([row], PRIMARY)
        self.assertEqual(out['50']['both'], 1)
        self.assertEqual(out['target_lost'], 1)
        self.assertEqual(out['target_gained'], 1)
        self.assertEqual(out['joint_hits_losing_target'], 1)
        self.assertEqual(out['new_unlabeled'], 0)

    def test_issue_displacement(self):
        from summarize import metrics, PRIMARY
        row = dict(BM25='50')
        row[PRIMARY] = '51'
        row[PRIMARY + '_entries'] = 1
        row[PRIMARY + '_promotions'] = 1
        row[PRIMARY + '_promoted_targets'] = 0
        out = metrics([row], PRIMARY)
        self.assertEqual(out['50']['losses'], 1)
        self.assertEqual(out['joint_hits_losing_target'], 0)
        self.assertEqual(out['new_unlabeled'], 1)


if __name__ == '__main__':
    unittest.main()
