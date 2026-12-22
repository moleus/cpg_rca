"""Member-only diagnostic after the complete scope replay. No source text is exported."""
from collections import Counter
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys
import slot_lexical40 as lexical

engine=lexical.engine
DEST=lexical.R/"slots40-member"
CLASSES=lexical.CLASSES


class Observer(engine.Worker):
    def run(self,files,seeds,prod,write,dump=False):
        self.positions=Counter()
        self.first=Counter()
        self.measured=Counter()
        def visit(line):
            if line.startswith(b"SLOT40FIRST\t"):
                _,mid,op,depth,status=line.decode().strip().split("\t")
                self.first[int(mid),op,int(depth),status]+=1
            if line.startswith(b"SLOT40MEM\t"):
                _,mid,op,kind,receiver,hint=line.decode().strip().split("\t")
                self.positions[int(mid),op,kind,receiver,hint]+=1
            if line.startswith(b"SLOT40COUNT\t"):
                _,name,n=line.decode().strip().split("\t")
                assert name not in self.measured
                self.measured[name]=int(n)
            write(line)
        result=super().run(files,seeds,prod,visit,dump)
        for op in ("read","write"):
            for status in ("absent","bound","unbound"):
                matched=sum(n for k,n in self.measured.items() if k.startswith(op+"_"+status+"_"))
                assert matched==result.get("slot_"+op+"_member_"+status,0)
                if status=="absent":
                    assert matched==sum(n for (_,a,*_),n in self.positions.items() if a==op)
                    assert matched==sum(n for (_,a,*_),n in self.first.items() if a==op)
        Observer.last=self
        return result


def build():
    assert not CLASSES.exists()
    shutil.copytree(Path(os.environ["LEXICAL_BASE"]),CLASSES)
    src=CLASSES/"MissingAccess.java"
    body=src.read_text()
    point="SlotLexical.collect(this);"
    assert body.count(point)==1
    src.write_text(body.replace(point,point+"\n        MemberScope.collect(this);"))
    subprocess.run(["java","-Xmx512m","-XX:ActiveProcessorCount=2","-m","jdk.compiler/com.sun.tools.javac.Main",
                    "-proc:none","-implicit:none","-d",CLASSES,"-cp",CLASSES,src,
                    Path(__file__).with_name("MemberScope.java")],check=True)


def controls():
    samples=[
      ("class A {int x;int f(A a){return a.x;}}","read_bound_agree"),
      ("class A {int x;void f(A a){a.x=1;}}","write_bound_agree"),
      ("class P {int x;} class A extends P {int f(A a){return a.x;}}","read_bound_noDirectField"),
      ("class A {int f(java.awt.Point a){return a.x;}}","read_unbound_noSource"),
      ("class A {int f(A a){return a.missing;}}","read_absent_noDirectField"),
      ("import absent.B; class A {int f(){return B.UNKNOWN;}}","read_absent_errorType"),
      ("import absent.B; class A {int f(){return B.C.UNKNOWN;}}","read_absent_errorType"),
      ("import p.X.B; class A {int f(){return B.C.UNKNOWN;}}","read_absent_errorType"),
      ("class X {int x;} class Y {int x;} class A {int f(Y y){return y.x;}}","read_bound_agree"),
    ]
    runner=Observer(heap=512,cpus=2,extra=True,log_info=True)
    try:
        for i,(snippet,counter) in enumerate(samples):
            files={"A.java":snippet.encode()}
            if "import p.X.B" in snippet:
                files["p/X.java"]=b"package p; public class X {public static class B{}}"
            result=runner.run(files,{},lambda _:True,lambda _:None)
            assert not result["syntax"] and runner.measured==Counter({counter:1}),(i,runner.measured)
            if "import absent" in snippet and "B.C." not in snippet:
                assert sum(n for k,n in runner.positions.items() if k[-1]=="topLevelMissing")==1
            if "B.C." in snippet:
                status="declared" if "p.X.B" in snippet else "importWithoutSource"
                assert sum(n for k,n in runner.first.items() if k[-2:]==(1,status))==1,runner.first
        print("verified",len(samples),"member controls")
    finally:
        runner.close()


def save(path,rows):
    tmp=path.with_suffix(".writing")
    with tmp.open("w") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    if path.exists():
        assert path.read_bytes()==tmp.read_bytes()
    tmp.replace(path)


def run(k):
    graphs={r["issue"]:r for r in lexical.read(lexical.R/"twentieth/graphs.csv") if r["view"]=="all"}
    graph=graphs[k]
    assert lexical.eligible(k)
    expected=Counter()
    for r in lexical.read(lexical.OUT/"details"/(k+".csv")):
        if r["form"]=="member":
            expected[int(r["id"]),r["op"]]+=int(r["n"])
    assert expected
    engine.Worker=Observer
    lexical.measure(graph)
    result=Observer.last
    DEST.mkdir(exist_ok=True)
    (DEST/"details").mkdir(exist_ok=True)
    rows=[]
    for (mid,op,status,receiver,hint),n in sorted(result.positions.items()):
        if (mid,op) in expected:
            expected[mid,op]-=n
            rows.append(dict(issue=k,id=mid,op=op,status=status,receiver=receiver,imports=hint,n=n))
    assert not any(expected.values())
    save(DEST/"details"/(k+".csv"),rows)
    (DEST/"first").mkdir(exist_ok=True)
    save(DEST/"first"/(k+".csv"),[dict(issue=k,id=mid,op=op,depth=depth,status=status,n=n)
         for (mid,op,depth,status),n in sorted(result.first.items()) if (mid,op) in expected])
    save(DEST/(k+".csv"),[dict(issue=k,digest=graph["digest"],counter=name,n=n) for name,n in sorted(result.measured.items())])


if __name__=="__main__":
    assert __debug__ and engine.wave=="twentieth" and not os.getenv("WHOLE_PLACEBO")
    if sys.argv[1:]==["build"]:
        build()
        controls()
    elif sys.argv[1:]==["controls"]:
        controls()
    else:
        assert len(sys.argv)==2
        run(sys.argv[1])
