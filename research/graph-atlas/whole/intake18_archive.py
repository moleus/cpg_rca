"""Lossless local graph stream storage. Requires zstd and matching Python/zlib."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import subprocess
import zlib
from collections import defaultdict
from pathlib import Path

ROOT = Path("whole/results/eighteenth")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def zipped(data):
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="",fileobj=buffer,mode="wb",mtime=0,compresslevel=2) as f:
        f.write(data)
    return buffer.getvalue()


def save(file,content):
    file.parent.mkdir(exist_ok=True,parents=True)
    if file.exists():
        assert file.read_bytes()==content
    else:
        with file.open("xb") as f:
            f.write(content)


def inventory(extra):
    cases = defaultdict(dict)
    source = ROOT/("excerpt/cases.csv" if extra else "streams.csv")
    with source.open() as f:
        for r in csv.DictReader(f):
            v = r["view"]
            if extra and (v=="all" or v!=r["projection"]):
                continue
            path = Path(v if extra else "graphs-"+v)/(r["issue"]+".all.tsv.gz")
            assert path not in cases[r["repo"]]
            cases[r["repo"]][path] = r["stream" if extra else "sha256"]
    assert sum(map(len,cases.values()))==(51 if extra else 70)
    return cases


def encode(src,out,repo,files):
    records = []
    dst = out/(repo+".zst")
    assert not dst.exists()
    with subprocess.Popen(["zstd","-q","--long=27","-9","-T1","-o",dst],stdin=subprocess.PIPE) as p:
        for file,expected in files.items():
            side = file.with_suffix("").with_suffix(".json")
            key = (src/side).read_bytes()
            save(out/side,key)
            x = json.loads(key)
            data = (src/file).read_bytes()
            assert x["sha256"]==sha(data)==expected
            raw = gzip.decompress(data)
            assert raw.endswith(("D\t"+x["digest"]+"\n").encode()) and zipped(raw)==data
            records.append(dict(file=str(file),sidecar=str(side),metadata=sha(key),size=len(raw),
                                compressed=len(data),sha256=expected,stream=sha(raw),zlib=zlib.ZLIB_RUNTIME_VERSION))
            p.stdin.write(raw)
        p.stdin.close()
        assert p.wait()==0
    save(out/(repo+".json"),json.dumps(records,sort_keys=True).encode())


def check(src,out,repo,files,restore):
    entries = json.loads((out/(repo+".json")).read_bytes())
    pending = dict(files)
    with subprocess.Popen(["zstd","-qdc","--long=27",out/(repo+".zst")],stdout=subprocess.PIPE) as p:
        for item in entries:
            file = Path(item["file"])
            expected = pending.pop(file)
            side = file.with_suffix("").with_suffix(".json")
            assert item["sidecar"]==str(side)
            meta = (out/side).read_bytes()
            assert sha(meta)==item["metadata"]
            raw = p.stdout.read(item["size"])
            assert len(raw)==item["size"] and sha(raw)==item["stream"]
            data = zipped(raw)
            assert sha(data)==item["sha256"]==json.loads(meta)["sha256"]==expected
            if restore:
                save(src/file,data)
                save(src/side,meta)
            if (src/file).exists():
                assert (src/file).read_bytes()==data and (src/side).read_bytes()==meta
        assert p.stdout.read(1)==b"" and p.wait()==0 and not pending
    return len(entries),sum(x["compressed"] for x in entries),(out/(repo+".zst")).stat().st_size


if __name__=="__main__":
    assert __debug__
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=("pack","verify","restore"))
    parser.add_argument("source",type=Path)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--extra",action="store_true")
    args = parser.parse_args()
    if args.mode=="pack":
        args.archive.mkdir(exist_ok=True,parents=True)
    counts = []
    for repo,files in inventory(args.extra).items():
        if args.mode=="pack" and not (args.archive/(repo+".json")).exists():
            encode(args.source,args.archive,repo,files)
        counts.append(check(args.source,args.archive,repo,files,args.mode=="restore"))
    print("verified streams, gzip bytes, zstd bytes excluding metadata:",*map(sum,zip(*counts)))
