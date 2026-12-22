"""Populate the exact two Maven Java trees and verify every blob without lazy fetches."""
import csv
from hashlib import sha1,sha256
import os
from pathlib import Path
import subprocess
import sys


def main():
    assert __debug__ and os.environ["GIT_NO_LAZY_FETCH"]==os.environ["GIT_NO_REPLACE_OBJECTS"]=="1"
    root=Path(sys.argv[1])
    path=root/"nested/maven.git"
    cmd=["git","-C",path,"-c","http.version=HTTP/1.1","-c","fetch.negotiationAlgorithm=noop"]
    catalog=Path("results/twentyfirst-modules.csv").read_bytes()
    assert subprocess.check_output(["perl","atlas/modules21.pl",root])==catalog
    assert subprocess.check_output(cmd+["remote","get-url","origin"]).strip()==b"https://github.com/apache/maven.git"
    rows=list(csv.DictReader(catalog.decode().splitlines()))
    assert len(rows)==2 and sum(int(r["regular_java"]) for r in rows)==2029
    writer=csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(["issue","host","path","parent","occurrences","distinct","bytes","sha256"])
    for r in rows:
        entries=subprocess.check_output(cmd+["ls-tree","-rz","--full-tree",r["tree"]])
        objects=[x.split(b"\t",1)[0].split()[2] for x in entries.split(b"\0") if x.endswith(b".java")]
        assert len(objects)==int(r["regular_java"])
        ids=sorted(set(objects))
        states=subprocess.check_output(cmd+["cat-file","--batch-check=%(objectname) %(objecttype)"],
                                       input=b"\n".join(ids)+b"\n").splitlines()
        missing=[i for i,state in zip(ids,states,strict=True) if state==i+b" missing"]
        if missing:
            subprocess.run(cmd+["fetch","--no-tags","--no-auto-maintenance","--no-write-fetch-head",
                                "--no-filter","--stdin","origin"],input=b"\n".join(missing)+b"\n",check=True)
        total=0
        digest=sha256()
        with subprocess.Popen(cmd+["cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
            for oid in ids:
                p.stdin.write(oid+b"\n")
                p.stdin.flush()
                actual,kind,size=p.stdout.readline().split()
                assert actual==oid and kind==b"blob"
                raw=p.stdout.read(int(size))
                assert len(raw)==int(size) and p.stdout.read(1)==b"\n"
                assert sha1(b"blob "+size+b"\0"+raw).hexdigest().encode()==oid
                digest.update(oid+b" "+sha256(raw).hexdigest().encode()+b"\n")
                total+=len(raw)
            p.stdin.close()
            assert p.wait()==0
        writer.writerow([r["issue"],r["host"],r["path"],r["parent"],len(objects),len(ids),total,digest.hexdigest()])


if __name__=="__main__":
    main()
