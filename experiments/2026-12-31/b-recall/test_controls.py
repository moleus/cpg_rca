"""Small, generated controls. No benchmark inputs required."""
import unittest
from collections import Counter
from acquire import original
from retrieval import parse, rank, ARMS, references, expand


def example():
    methods = []
    for package in ('noise', 'other', 'actual'):
        count = 80 if package == 'noise' else 12
        source = 'package '+package+';\nclass Reader {\n'
        for i in range(count):
            body = ('/* data buffer read failure actual.Reader.load7 other.Reader.load7 10 */' if package == 'noise' else
                    'throw new IllegalStateException("mismatched type in format");'
                    if package == 'actual' and i == 7 else '')
            source += f'void load{i}() ' + '{' + body + '}\n'
        source += '}'
        methods.extend(parse(f'src/main/java/{package}/Reader.java', source.encode()))
    return methods


class Controls(unittest.TestCase):
    def setUp(self):
        self.ms = example()
        self.goal = len(self.ms)-5
        self.base = 'data buffer read failure '

    def test_positive_and_negative(self):
        good = 'at actual.Reader.load7(Reader.java:10)'
        bad = 'at other.Reader.load7(Reader.java:10)'
        pos = rank(self.ms, self.base+good)['order']
        neg = rank(self.ms, self.base+bad)['order']
        self.assertNotIn(self.goal, pos['BM25'])
        self.assertEqual(self.goal, pos[ARMS[-1]][2])
        self.assertNotIn(self.goal, neg[ARMS[-1]])
        self.assertEqual(self.goal-12, neg[ARMS[-1]][2])
        for order in list(pos.values()) + list(neg.values()):
            self.assertEqual(len(set(order)), 50)

    def test_qualified(self):
        for text in ('actual.Reader', 'actual/Reader.java', 'actual.Reader.java',
                     'at actual.Reader.load7(Reader.java:10)'):
            priority, _ = references(self.ms, text, True)
            self.assertEqual(set(priority), set(range(92,104)))
        for text in ('fake.Reader', 'fake/Reader.java', 'at fake.Reader.load7(Reader.java:10)'):
            self.assertFalse(references(self.ms,text,True)[0])
        for text in ('Reader', 'Reader.java'):
            self.assertEqual(len(references(self.ms,text,True)[0]),104)

    def test_no_signal(self):
        orders = rank(self.ms, self.base)['order']
        self.assertTrue(all(v == orders['BM25'] for v in orders.values()))

    def test_cap(self):
        priority = references(self.ms, 'Reader', False)[0]
        _, picked = expand(self.ms, list(range(len(self.ms))), priority, 3)
        self.assertEqual(sorted(Counter(self.ms[i].owner for i in picked).values()), [3,3,3])

    def test_lines_and_diagnostics(self):
        for text in ('actual/Reader.java:10','mismatched type in format','actual.Reader.load7'):
            p = references(self.ms, text, True)[0]
            self.assertEqual(max(p, key=p.get), self.goal)

    def test_rewind_without_comments(self):
        hist = [{'id':'7','items':[dict(field='summary',fromString='First',toString='Later')]}]
        data = dict(fields=dict(summary='Later',description=None,created='time',
                                comment='secret late answer'),changelog=dict(startAt=0,total=1,histories=hist))
        self.assertEqual(original(data),('First','time',1))
        data['changelog']['total'] = 2
        with self.assertRaises(ValueError):
            original(data)


class Labels(unittest.TestCase):
    def test_reverse_patch(self):
        from labels import hunks
        diff = '--- a/A.java\n+++ b/A.java\n@@ -5,3 +4,3 @@\n a\n-fix\n+bug\n z\n'
        self.assertEqual(list(hunks(diff)),[('A.java',3,['a','bug','z'],[1],[])])

    def test_gap_and_ambiguous_context(self):
        from labels import hunks, locate, Rejected
        diff = '--- a/A.java\n+++ b/A.java\n@@ -5,3 +4,2 @@\n a\n-fix\n z\n'
        self.assertEqual(list(hunks(diff)),[('A.java',3,['a','z'],[],[1])])
        with self.assertRaises(Rejected):
            locate(['a','z','a','z'],1,['a','z'])
        self.assertEqual(locate(['x','a','z'],0,['a','z']),1)

    def test_source_alignment(self):
        from io import BytesIO
        from zipfile import ZipFile
        from labels import truth, Rejected
        blob = BytesIO()
        with ZipFile(blob,'w') as archive:
            archive.writestr('revision/A.java','start\nfoo\nbug\nend\n')
        diff = '--- a/A.java\n+++ b/A.java\n@@ -2,3 +2,3 @@\n foo\n-fix\n+bug\n end\n'
        self.assertEqual(truth(blob,diff,[['A.java',1,4],['A.java',2,3]])[0],[1])
        with self.assertRaises(Rejected):
            truth(blob,diff,[['A.java',1,2]])
