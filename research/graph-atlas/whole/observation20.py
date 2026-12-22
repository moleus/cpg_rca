"""Reproduce the exact sealed stream, adding only isolated, unranked side measurements."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import numpy as np
from atlas.ninth import dest, wave, write_csv
from atlas.ninth_graph import by_key, observations, sources, prod, production_for
from whole.worker import Worker

OUT=Path(os.environ["OBS20"])
DIR=Path("whole/results/twentieth")
NAMES=("log","both","error","error_stack","first_line","first_line_stack","last_line","last_line_stack","bracket","bracket_stack")


def build():
    code=Path("whole/Extra.java").read_text()
    end="            if (emit)g.outStream.println(row);\n        }"
    assert code.count(end)==1
    OUT.mkdir(exist_ok=True)
    (OUT/"Extra.java").write_text(code.replace(end,end+"\n        Observation20.export(this);"))
    subprocess.run(["javac","-proc:none","-cp",os.environ["WHOLE_CLASSES"],"-d",OUT,
                    OUT/"Extra.java","whole/Observation20.java"],check=True)


def check(k,raw,meta):
    reader=io.BytesIO(raw)
    def integer():
        return struct.unpack(">i",reader.read(4))[0]
    n=integer()
    assert n==meta["methods"]
    variants={}
    for name in NAMES:
        size=integer()
        depth=np.frombuffer(reader.read(n),"i1")
        assert len(depth)==n and np.all((depth==-1)|((depth>0)&(depth<=24)))
        assert size>0 or not np.any(depth>0)
        variants[name]=(size,depth)
    assert not reader.read(1)
    assert variants["both"][0]==meta["extra_deep_receiver_roots"]
    assert variants["log"][0]==meta["logs"]
    with gzip.open(dest/"graphs-all"/(k+".all.tsv.gz"),"rb") as f:
        control=np.fromiter((int(line.split(b"\t",13)[12]) for line in f if line.startswith(b"R\t")),dtype=np.int32)
    assert np.array_equal(control,variants["both"][1])
    return variants


class Stream:
    def __init__(self):
        self.hash=hashlib.sha256()

    def write(self,data):
        self.hash.update(data)


def replay(worker,k,p):
    meta=json.loads((dest/"graphs-all"/(k+".all.json")).read_bytes())
    seeds=observations(k,"all")
    assert hashlib.sha256(json.dumps(seeds,sort_keys=True).encode()).hexdigest()==meta["roots_sha256"]
    source=OUT.parent/"selected"/(k+".txt")
    shutil.copyfile(source,OUT/"input")
    sink=Stream()
    with gzip.GzipFile(filename="",fileobj=sink,mode="wb",mtime=0,compresslevel=2) as compressed:
        stats=worker.run(sources(p),seeds,production_for(wave,prod),compressed.write)
    assert stats.items()<=meta.items() and sink.hash.hexdigest()==meta["sha256"]
    raw=(OUT/"depth").read_bytes()
    check(k,raw,meta)
    path=OUT/(k+".gz")
    data=gzip.compress(raw,mtime=0)
    if not path.exists():
        path.write_bytes(data)
    assert gzip.decompress(path.read_bytes())==raw
    print(k,meta["parsed"],meta["methods"],"identical",flush=True)


def run():
    assert wave=="twentieth" and __debug__ and (dest/"replay.commit").read_text().strip()==sys.argv[3]
    assert len(list((OUT.parent/"selected").glob("*.txt")))==39
    pins=by_key("twentieth-census")
    assert len(pins)==39
    os.environ["WHOLE_CLASSES"]=str(OUT)+os.pathsep+os.environ["WHOLE_CLASSES"]
    worker=Worker(heap=9200,cpus=3,extra=True,log_info=True)
    try:
        for k,p in sorted(pins.items(),key=lambda x:x[1]["repo"]=="netbeans"):
            if (OUT/(k+".gz")).exists():
                continue
            replay(worker,k,p)
            if p["repo"]=="netbeans":worker.close()
    finally:
        worker.close()


if __name__=="__main__":
    {"build":build,"run":run}[sys.argv[2]]()
