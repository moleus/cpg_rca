"""Non-interference check with a local synthetic two-file project."""
import hashlib
import os
import unittest
from unittest.mock import patch

from worker import Worker

FILES = {"p/A.java":b"""package p;
class A {
 static void error(int input) {}
 static void run(B b) {
   int x = b.answer();
   if (x == 0) error(x);
 }
}
""","p/B.java":b"""package p;
class B {
 int raw;
 int answer() { return raw; }
}
"""}
SEED = dict(anchors=["p/A.java:4-7 run"],stack=["p/B.java:4-4 answer"],lines=["B\tanswer\t4"])


def stream(cp, dump):
    with patch.dict(os.environ, WHOLE_CLASSES=cp):
        worker=Worker(heap=512,cpus=1,extra=True,log_info=True)
        try:
            lines=[]
            stats=worker.run(FILES,SEED,lambda path: True,lines.append,dump=dump)
            assert stats["parsed"]==2 and stats["methods"]==3
            return lines
        finally:
            worker.close()


class Hook(unittest.TestCase):
    def test_bytes(self):
        for dump in (False,True):
            a=stream(os.environ["ORIGINAL_CLASSES"],dump)
            b=stream(os.environ["PM_CLASSES"]+os.pathsep+os.environ["ORIGINAL_CLASSES"],dump)
            q=[x.split(b"\t")[1] for x in b if x.startswith(b"Q\t")]
            j={x.split(b"\t")[1] for x in b if x.startswith(b"J\t")}
            self.assertEqual(q,[b"exact",b"wide",b"call"])
            self.assertEqual(set(q),j)
            self.assertEqual([x for x in b if not x.startswith((b"Q\t",b"J\t"))],a)
            raw=b"".join(a)
            print("dump",int(dump),len(raw),hashlib.sha256(raw).hexdigest())


if __name__=="__main__":
    unittest.main()
