"""Reproduce the four parse errors on the already locked pre-fix snapshot."""
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

from .collection_reader import by_key, prod, production_for, sources, wave, encode, RESULTS, read, batches
from stored_graphs import write


def run():
    k = "TUSCANY-2229"
    assert wave=="eighteenth"
    files = sources(by_key(wave+"-census")[k])
    paths = sorted(files)
    d = hashlib.sha256()
    for path in paths:
        d.update(path.encode()+b"\0"+hashlib.sha256(files[path]).digest())
    ref = next(r for r in read(RESULTS/wave/"source-content.csv") if r["issue"]==k)
    assert d.hexdigest()==ref["path_content_sha256"]
    product = production_for(wave,prod)
    cp = os.pathsep.join([os.environ["COLLECTION_CLASSES"],os.environ["WHOLE_CLASSES"]])
    buf = bytearray(struct.pack(">i",len(paths)))
    for path in paths:
        buf.extend(encode(path)+struct.pack(">i",int(product(path)))+encode(files[path]))
    output = subprocess.check_output(["java","-Xmx2g","-XX:ActiveProcessorCount=2","-cp",cp,"RouteSyntax"],
                                     input=buf).decode().splitlines()
    assert output.pop()=="D\t"+str(len(paths))
    info = next(r for r in read(RESULTS/wave/"graphs.csv") if r["issue"]==k and r["view"]=="all")
    assert len(output)==int(info["syntax"])==4 and len(paths)==int(info["parsed"])
    _,methods = next(batches(wave,{k}))
    spans = {}
    for row in methods:
        path,span = row[2].rsplit(":",1)
        if row[1].isdigit():
            spans[int(row[1])] = (path,*map(int,span.split(" ")[0].split("-")))
    assert [int(r[1]) for r in methods if int(r[15])]==[4845]
    results = []
    for line in output:
        p,ln,col,code = line.split("\t")
        path = paths[int(p)-1]
        inside = [i for i,(file,a,b) in spans.items() if file==path and a<=int(ln)<=b]
        results.append(dict(issue=k,path_id=p,line=ln,column=col,code=code,production=int(product(path)),
             in_file_root=int(path==spans[4845][0]),in_file_edit=int(path==spans[13945][0]),
             in_root=int(4845 in inside),in_edit=int(13945 in inside),methods=" ".join(map(str,inside))))
    write(RESULTS/"route18/syntax.csv",results)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    run()
