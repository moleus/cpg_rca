"""Create local toy snapshots with synthetic prior scores. Never use a real workspace."""
from pathlib import Path
import csv
import gzip
import hashlib
from itertools import groupby
import json
import lzma
import os
import subprocess
import sys
import numpy as np
from atlas.ninth import pairs, dest, wave, cache, write_csv
from whole import body_signal, choice
from whole.source import filehash

OUT = Path("whole/results/twentysecond")


def setup():
    assert not cache.exists() and not dest.exists()
    cache.mkdir()
    (dest / "roots").mkdir(parents=True)
    env = dict(os.environ, GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
               GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid",
               GIT_AUTHOR_DATE="2001-01-01T00:00:00Z", GIT_COMMITTER_DATE="2001-01-01T00:00:00Z")
    census = []
    for i, (k,r) in enumerate(pairs.items()):
        place = cache / (r["repo"] + ".git")
        if not place.exists():
            subprocess.run(["git","init","-q","--bare",place],check=True)
        def git(command, *args, data):
            return subprocess.check_output(["git","-C",place,command,*args],input=data,env=env).decode().strip()
        methods = [f"int m{j}(String input) {{ return Integer.parseInt(input) + {j}; }}"
                   for j in range(3+i)]
        src = "\r".join(["class Sample {",*methods,"}",""]).encode()
        oid = git("hash-object","-w","--stdin",data=src)
        tree = git("mktree",data=f"100644 blob {oid}\tSample.java\n".encode())
        parent = git("commit-tree",tree,data=b"Artificial example\n")
        census.append(dict(**r,parent=parent,tree=tree,regular_java=1,
                           java_manifest_sha256=filehash({"Sample.java":oid})))
        roots = dict(anchors=[],stack=[],lines=[])
        (dest / "roots" / (k+".gz")).write_bytes(gzip.compress(json.dumps(roots).encode(),mtime=0))
    write_csv(Path("results/twentysecond-census.csv"),census)
    write_csv(dest/"root-counts.csv",list(pairs.values()))


def features():
    (dest/"prior").mkdir()
    for key in pairs:
        with gzip.open(dest/"graphs-prior"/(key+".all.tsv.gz"),"rt") as src:
            methods = [s.split("\t")[2] for s in src if s.startswith("R\t")]
        assert methods
        with gzip.open(dest/"prior"/(key+"-features.tsv.gz"),"wt") as out:
            out.write("method\tinitialized\n")
            for j,name in enumerate(methods):
                out.write(f"{name}\t{j%3}\n")


def body():
    folder = Path(os.environ["BODY_CACHE"]) / wave
    folder.mkdir()
    obs,stats = {},[]
    with (OUT/"graphs.csv").open() as graphs:
        meta = {r["issue"]:r for r in csv.DictReader(graphs) if r["view"]=="all"}
    with lzma.open(OUT/"methods.tsv.xz","rt") as f:
        reader = csv.reader(f,delimiter="\t")
        assert next(reader)==choice.HEADER
        for i,(k,part) in enumerate(groupby(reader,lambda r:r[0])):
            g = meta[k]
            rows = list(part)
            digest = body_signal.row_hash(rows)
            scores = np.zeros((len(rows),5))
            np.savez(folder/(k+".npz"), scores=scores,digest=digest,names=(*body_signal.CHANNELS,"mutation"))
            stats.append(dict(issue=k,rows=len(rows),parent=g["parent"],manifest=g["manifest"],order=digest,
                              files=1,without_declaration=0,signals=hashlib.sha256(scores.tobytes()).hexdigest()))
            logs = ["ERROR NumberFormatException" if i%2 else "ERROR test"]
            obs[k]=dict(logs=logs,headers=[],frames=[],extra=[])
    write_csv(folder/"source.csv",stats)
    write_csv(OUT/"body.csv",stats)
    (folder.parent/(wave+"-observed.gz")).write_bytes(gzip.compress(json.dumps(obs).encode(),mtime=0))


if __name__=="__main__":
    assert __debug__ and Path.cwd()==Path(os.environ["RUN"])/"reader"
    assert cache==Path(os.environ["RUN"])/"lab/twentysecond"
    assert list(pairs.values())==[dict(issue=f"SYN{i%7}-{i+1}",repo=f"synthetic{i%7}") for i in range(10)]
    {"setup":setup,"features":features,"body":body}[sys.argv[2]]()
