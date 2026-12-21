"""Run the supplied analyzer on synthetic Java source. No program under test executes."""
import hashlib
import os
import struct
import subprocess
import unittest

from atlas.diagnostic_rules import encode

FIXTURE = b"""import java.util.*;
class A {
 List<String> getParts(){return null;}
 void read(){for(String s:(getParts())){} getParts().get(0);}
 void write(){getParts().add("X");}
}
class B {
 List<String> getParts(){return null;}
 void other(){getParts().add("Y");}
}
"""

def run(roots,files,extra=b""):
    cp = os.pathsep.join([os.environ["COLLECTION_CLASSES"],os.environ["WHOLE_CLASSES"]])
    body = struct.pack(">i",len(roots))+b"".join(struct.pack(">i",v) for v in roots)
    body += struct.pack(">i",len(files))
    for name,flag,data in files:
        body += encode(name)+struct.pack(">i",flag)+encode(data)
    return subprocess.run(["java","-cp",cp,"CollectionOrigins"],input=body+extra,capture_output=True)


class TestReader(unittest.TestCase):
    def test_binding_and_name(self):
        response = run([2],[("X.java",1,FIXTURE)])
        self.assertEqual(response.returncode,0,response.stderr)
        lines = response.stdout.decode().splitlines()
        expected = [f"W\t{k}\t2\t{idx}\t4\t{line}\t1\t{getter}\t{op}\tadd"
            for op in ("each","get") for k,idx,line,getter in (("same",3,5,1),("different",5,9,4))]
        self.assertEqual([x for x in lines if x.startswith("W")],expected)
        order = "".join(f"{i}\tX.java:{n}-{n} {name}\n" for i,(n,name) in enumerate(
            [(3,"getParts"),(4,"read"),(5,"write"),(8,"getParts"),(9,"other")],1))
        self.assertEqual(lines[-1],"D\t1\t5\t1\t0\t0\t"+hashlib.sha256(order.encode()).hexdigest())

    def test_no_root_or_pair(self):
        for roots,flag,src in [([],1,FIXTURE),([2],0,FIXTURE),([2,3,5],1,FIXTURE),([],1,b"class Empty{}")]:
            result=run(roots,[("X.java",flag,src)])
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertNotIn(b"W\t",result.stdout)
            self.assertIn(b"D\t",result.stdout)

    def test_missing_and_invalid(self):
        for roots,message in [([6],b"invalid root"),([0],b"invalid root"),([2,2],b"duplicate root")]:
            p=run(roots,[("X.java",1,FIXTURE)])
            self.assertNotEqual(p.returncode,0)
            self.assertIn(message,p.stderr)
        self.assertIn(b"empty inventory",run([],[]).stderr)
        self.assertIn(b"trailing bytes",run([],[("X.java",1,FIXTURE)],b"x").stderr)


if __name__=="__main__":
    unittest.main()
