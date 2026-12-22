import unittest

from whole.storage_overlay import storage_view
from whole.uid_graph import owner

SOURCE = b"""
using Int64 = long;
Int64 generateUniqueValue() {
  static THREAD_P Int64 lastTime = -1;
  static THREAD_P Int64 highOrderBits = -1;
  lastTime = 2;
  return highOrderBits + lastTime;
}
Int64 generateUniqueValueFast() {
  static THREAD_P Int64 lastTime = -1;
  static THREAD_P Int64 highOrderBits = -1;
  return lastTime;
}
"""


class StorageTest(unittest.TestCase):
    def test_scopes(self):
        nodes, decls = storage_view(SOURCE)
        self.assertEqual(len(set(decls.values())), 4)
        for (fn, name), index in decls.items():
            self.assertEqual(nodes[owner(nodes, index)][6], fn)
            start, end = nodes[index][2:4]
            self.assertTrue(SOURCE[start:end].startswith(name.encode()))

    def test_outside_declaration(self):
        with self.assertRaises(ValueError):
            storage_view(SOURCE + b'const char* s = "static THREAD_P";')

    def test_broken_spelling(self):
        with self.assertRaises(ValueError):
            storage_view(SOURCE.replace(b"THREAD_P", b"THREAD_POOL", 1))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            storage_view(SOURCE.replace(b"highOrderBits", b"lastTime", 1))
