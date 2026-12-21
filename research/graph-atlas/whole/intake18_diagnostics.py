"""Post-seal audit of compiler counts and of the existing fusion terms. No new scores."""
import csv
import gzip
import lzma
import re
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from fifteenth_verify import BASE, design, keyed, load_weights, reconstruct, sha, worst, write

ROOT = BASE/"eighteenth"


def errors(folder):
    streams = keyed(ROOT/"streams.csv","issue","view")
    earlier = {}
    for view in ("prior","all"):
        for k,r in keyed(ROOT/(view+"-audit.csv")).items():
            file = folder/("graphs-"+view)/(k+".all.tsv.gz")
            assert sha(file.read_bytes())==streams[k,view]["sha256"]
            counts = Counter()
            with gzip.open(file,"rt") as f:
                for line in f:
                    if line.startswith("X\t"):
                        _,code,n = line.rstrip().split("\t")
                        assert re.fullmatch(r"compiler\.err\.[A-Za-z0-9._-]+",code) and code not in counts
                        counts[code] = int(n)
            assert sum(counts.values())==int(r["diagnostics"])+int(r["syntax"])
            if view=="prior":
                earlier[k]=counts
            else:
                assert earlier.pop(k)==counts
                for code,n in sorted(counts.items()):
                    yield dict(issue=k,repo=r["repo"],code=code,count=n)
    assert not earlier


def components(cache, explanations):
    edits = keyed(ROOT/"evaluation/edits.csv","issue","id")
    recs = keyed(ROOT/"predictions.csv","issue","model")
    body = keyed(BASE/"body/eighteenth/source.csv")
    weights = load_weights(False)
    with lzma.open(ROOT/"methods.tsv.xz","rt") as f:
        reader = csv.reader(f,delimiter="\t")
        next(reader)
        for k,part in groupby(reader,lambda r:r[0]):
            if k not in body:
                continue
            rows = list(part)
            with np.load(cache/"eighteenth"/(k+".npz"),allow_pickle=False) as data:
                assert str(data["digest"])==body[k]["order"]==recs[k,"fusion"]["candidate_order"]
                assert sha(data["scores"].tobytes())==body[k]["signals"]
                data_terms = data["scores"].astype("<f8")
                scores = reconstruct(rows,data_terms,weights)
            assert sha(scores["fusion"].astype("<f8").tobytes())==recs[k,"fusion"]["scores"]
            graph = design(rows,data_terms)[0]
            beta = weights["mass"]
            mass = scores["mass"]
            matrix = np.column_stack([graph[c] for c in beta]).astype("<f4").astype("<f8")
            effects = matrix*np.array(list(beta.values()))
            np.testing.assert_allclose(effects.sum(axis=1),mass,rtol=1e-12,atol=1e-12)
            leaders = np.argsort(-mass,kind="stable")
            parts = {m:worst(scores[m]) for m in ("supplied","mass","body_boundary")}
            assert np.array_equal(sum(1/(10+v) for v in parts.values()),scores["fusion"])
            for i,r in enumerate(rows):
                if (k,r[1]) not in edits:
                    continue
                edit = edits.pop((k,r[1]))
                assert int(edit["fusion"])==int((scores["fusion"]>=scores["fusion"][i]).sum())
                j = next(idx for idx in leaders if idx!=i)
                for col,name in enumerate(beta):
                    explanations.append(dict(issue=k,id=r[1],other=rows[j][1],feature=name,
                            weight=beta[name],value=matrix[i,col],other_value=matrix[j,col],
                            contribution=effects[i,col],difference=effects[i,col]-effects[j,col]))
                yield dict(issue=k,id=r[1],initialized=edit["initialized"],
                           **{name:int(v[i]) for name,v in parts.items()},fusion=edit["fusion"],
                           total=scores["fusion"][i])
    assert not edits


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    with threadpool_limits(limits=1):
        write(ROOT/"compiler-errors.csv",list(errors(Path(sys.argv[1]))))
        contributions = []
        write(ROOT/"evaluation/components.csv",list(components(Path(sys.argv[2]),contributions)))
        if contributions:
            write(ROOT/"evaluation/mass-features.csv",contributions)
