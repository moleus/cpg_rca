"""Supplemental tests document the frozen collision and the independent writer decomposition."""
from hashlib import sha256
import unittest
import numpy as np
from atlas.state_links import ends,support,combine
from atlas.test_state_links import row
from whole.state_drivers40 import explain


class Diagnostic(unittest.TestCase):
    def test_locked_overlap(self):
        r,w=ends(b"m.putIfAbsent(FLAG,a);",1)
        self.assertFalse(r)
        self.assertEqual(set(w),{("key",b"FLAG"),("access",b"IfAbsent")})
        # The second pattern can matter on another dataset, even with no shared literal key.
        rows=[row(1,role=1),row(2,line=2)]
        base=np.arange(1,3)
        for getter,positive in (("getX",False),("getIfAbsent",True)):
            files={"src/p/q/A.java":(getter+"();\nm.putIfAbsent(FLAG,a);").encode()}
            values,mask,credit,pairs,bad=combine(rows,files,[],base,[[-1,-1],[-1,-1]])
            self.assertEqual(int(pairs[1]),int(positive))
            self.assertEqual(int(credit[1]),int(positive)*10**10)

    def test_decompose(self):
        rows=[row(1,role=1),row(2,line=2),row(3,"B"),row(4,"B",2),row(5,"B",3,production=0),row("u1")]
        files={"src/p/q/A.java":b'this.x; a.get("mode"); o.getTitle();\nthis.x = v;',
               "src/p/q/B.java":b'o.setTitle(v); a.put("mode", v);\nthis.x=1;\no.setTitle(v);'}
        base=np.arange(1,len(rows)+1,dtype="<i4")
        marked,eligible,credit,pairs,invalid=support(rows,files,base,5,set())
        ref=dict(pool=len(base),registered=sha256(base.tobytes()).hexdigest(),
                 order=sha256("".join("\t".join(r[:3])+"\n" for r in rows).encode()).hexdigest(),
                 invalid=invalid,support=sha256(credit.astype("<i8").tobytes()).hexdigest(),
                 witnesses=pairs.sum(),writer_count=(credit>0).sum())
        detail,weight,shifted=explain(rows,files,5,base,ref)
        self.assertEqual([x["roots"] for x in (detail[1],detail[2])],[1,2])
        for k,i in (("file",1),("access",2),("key",2)):
            # The receiver a is a fourth key even though it has no local writer.
            self.assertAlmostEqual(detail[i][k],1/4)
        self.assertEqual(detail[3]["peers"],0)
        self.assertTrue(np.array_equal(shifted,np.roll(credit,3)*eligible))
