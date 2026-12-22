from collections import Counter
import os
from pathlib import Path
import tempfile
import unittest
from whole import languages20 as new,language_syntax as old


class EmptyTypes(unittest.TestCase):
    def test_lossless(self):
        rows=[b"N 1 0 0 12 1 66 - -\n",b"N 2 1 10 10 0  - -\n",b"E reads abc 3 unresolved_names\n"]
        counts=Counter()
        self.assertEqual(list(new.typed_lines(rows,counts)),[rows[0],b"N 2 1 10 10 0 - - -\n",rows[2]])
        self.assertEqual(counts,{"empty_types":1})
        with self.assertRaises(AssertionError):
            list(new.typed_lines([b"N 1 0 0 12 1 66  -\n"],counts))

    def test_ordinary_input(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as path:
            raw=b"a = call(argument)\n"
            self.assertEqual(new.analyze(raw,"python",Path(path)),dict(empty_types=0,**old.analyze(raw,"python",Path(path))))
