"""Small source-only fixtures for writer reach. No application is executed."""
from whole.access_origins import engine,validate


def check():
    files={"Example.java": b"""
class Example {
    void info(int v) {}
    void store(java.awt.Point p) { p.x = 5; }
    void other(java.awt.Point p) { p.y = 5; }
    void show(java.awt.Point p, int[] a) { info(p.x + a.length); }
    void unrelated(java.awt.Point p) { info(p.y); }
    void constant() { info(42); }
}"""}
    worker=engine.Worker(heap=512,cpus=1,extra=True,log_info=True)
    try:
        for name,want in (("show","store"),("unrelated","other"),("constant",None)):
            result={}
            candidates={1:[],3:[]}
            def capture(line):
                if line.startswith(b"U\t"):
                    _,mode,i=line.split()
                    candidates[int(mode)].append(int(i))
                elif line.startswith(b"R\t"):
                    _,i,key,*_=line.split(b"\t")
                    result[int(i)]=key.decode().rsplit(" ",1)[-1]
            stats=worker.run(files,{"anchors":["Example.java:1-9 "+name]},lambda _:True,capture)
            validate(stats)
            assert stats["touch_instance_jdk_cross_symbols"]==2
            assert stats["construct_read_arrayLength_FIELD_other"]==1
            assert stats["logs"]==1
            for values in candidates.values():
                assert [result[i] for i in values]==([want] if want else []), (name,values,result)
    finally:
        worker.close()
    print("verified two reachable field writers, one unrelated log and array length")


if __name__=="__main__":
    assert __debug__
    check()
