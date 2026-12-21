"""Wave-specific orchestration of the locked, unlabelled seventeenth predictor."""
import csv
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from whole import choice, transfer
from . import diagnostic_rules as rules
from .sixteenth_predict import expanded, score

WAVE = "seventeenth"
FOLDER = choice.ROOT / WAVE
LOCK = Path("results/seventeenth-lock.sha256")
DIGEST = "626b99e71c4aff4c56d895f8bdf14359ef076d36f6da4a5ed0f1e61e52335b9a"
MODELS = ("initialized","fusion","registered",*rules.RULES,"union")
OUTPUTS = ("predictions","channels","compiler","marks","recovered")
COUNT = ("dereferences fieldReads initialized delegated wrongType prefixes throwSites interfaces "
         "implementations sameNameArity incompatibleCall incompatibleReceiver chains ambiguousLocal "
         "unresolvedValue unresolvedProducer").split()


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def check_lock():
    if not __debug__ or os.environ.get("ATLAS_INTAKE") != WAVE or sha(LOCK.read_bytes()) != DIGEST:
        raise RuntimeError("Unexpected wave, disabled checks or wrong registration")
    entries = [s.split("  ",1) for s in LOCK.read_text().splitlines()]
    assert len(entries) == 13
    for digest, path in entries:
        assert sha(Path(path).read_bytes()) == digest, path
    assert json.loads((choice.ROOT/"transfer/policy.json").read_bytes())["primary"] == "fusion"


def prepare():
    from whole.body_signal import observe
    from .failure_signals import recover
    from .ninth import descriptions, expected, save_json

    check_lock()
    flags = transfer.indexed(FOLDER/"eligibility.csv")
    assert len(flags) == expected == 81
    keys = [k for k,r in flags.items() if r["primary"] == "1"]
    if not keys:
        raise ValueError("Empty primary set, skip prediction")
    text = descriptions()
    records = {}
    for k,(logs,headers,frames) in zip(keys,observe([text[k] for k in keys]),strict=True):
        assert logs
        records[k] = dict(logs=logs, headers=headers, frames=frames, extra=recover(text[k],logs))
        expanded(records[k])
    path = Path(os.environ["BODY_CACHE"])/(WAVE+"-observed.gz")
    if path.exists():
        assert json.loads(gzip.decompress(path.read_bytes())) == records
    else:
        save_json(path, records)


def inventory(rows):
    h = hashlib.sha256()
    count = 0
    for r in rows:
        if not r[1].startswith("u"):
            count += 1
            assert str(count) == r[1]
            h.update((r[1]+"\t"+r[2]+"\n").encode())
    return count,h.hexdigest()


def apply(rows, bases, files, record, product):
    # The issue identity is not a feature. File names and positions come from the snapshot.
    views = expanded(record)
    scores,mat,invalid = score(rows,bases,files,views)
    spec = rules.screen(record)
    result = rules.compiler(spec,files,product) if any(spec) else dict(inventory={},counts={},marks=[])
    info,marks = result["inventory"], result["marks"]
    count,digest = inventory(rows)
    if any(spec):
        assert info["methods"] == info["visited"] == count and info["order"] == digest
        assert info["paths"] == len(files)
    assert set(result["counts"]) <= set(COUNT)
    levels = rules.tiers(rows,marks)
    for name,tier,vec in rules.variants(scores["registered"],levels):
        if name in (*rules.RULES,"union"):
            assert len(vec) == len(rows) and np.isfinite(vec).all()
            if not tier.any():
                assert np.array_equal(vec,scores["registered"])
            scores[name] = vec
    assert tuple(scores) == MODELS
    union = np.maximum.reduce([levels[k] for k in rules.RULES])
    meta = dict(trigger=int(any(spec)),field_screen=int(bool(spec[0])),clause_count=len(spec[1]),
                dispatch_screen=int(bool(spec[2])),pool=len(rows),declarations=count,order=digest,
                **{"compiler_"+c:info.get(c,"") for c in rules.STATS},
                **{c:result["counts"].get(c,0) for c in COUNT},
                sites=len(marks),**{k:int(np.count_nonzero(levels[k])) for k in rules.RULES},
                tier1=int((union==1).sum()),tier2=int((union==2).sum()))
    channels = dict(**{k:len(record[k]) for k in ("logs","headers","frames","extra")},
                    recognized=len(views[1]), matched=int(mat.any(axis=1).sum()), invalid=invalid,
                    matrix=sha(mat.astype("<i2").tobytes()))
    recovered = [dict(id=rows[i][1], **dict(zip(("negative_end","charset","cast","initialization"),
                                                map(int,mat[i]),strict=True))) for i in np.flatnonzero(mat.any(axis=1))]
    return scores,channels,meta,marks,recovered


def predictions():
    from .ninth_graph import prod, production_for, sources

    check_lock()
    cache = Path(os.environ["BODY_CACHE"])
    observed = json.loads(gzip.decompress((cache/(WAVE+"-observed.gz")).read_bytes()))
    pins = transfer.indexed(Path("results/seventeenth-census.csv"))
    assert observed and set(observed) <= pins.keys()
    with threadpool_limits(limits=1):
        for key,rows,bases in transfer.stream(WAVE,cache,set(observed)):
            record = observed.pop(key)
            files = sources(pins[key]) if any(expanded(record)) or any(rules.screen(record)) else {}
            scores,channels,meta,marks,recovered = apply(rows,bases,files,record,production_for(WAVE,prod))
            del files
            yield key,rows,scores,channels,meta,marks,recovered
    assert not observed


def collect(keep=False):
    data = {n:[] for n in OUTPUTS}
    vectors = {}
    for k,rows,scores,channels,meta,marks,recovered in predictions():
        data["predictions"].extend(transfer.receipt(k,rows,scores))
        data["channels"].append(dict(issue=k,**channels))
        data["compiler"].append(dict(issue=k,**meta))
        data["marks"].extend(dict(issue=k,**m) for m in marks)
        data["recovered"].extend(dict(issue=k,**m) for m in recovered)
        if keep:
            assert k not in vectors
            vectors[k] = ([r[2] for r in rows], scores)
    return data,vectors


def receipt_files(data, create=False):
    for name,rows in data.items():
        path = FOLDER/(name+".csv")
        if rows:
            cols = list(rows[0])
        else:
            assert name in ("marks","recovered")
            cols = ["issue",*(rules.DETAIL if name=="marks" else
                              ("id","negative_end","charset","cast","initialization"))]
        if create and not path.exists():
            with path.open("x") as f:
                out = csv.DictWriter(f,fieldnames=cols,lineterminator="\n")
                out.writeheader()
                out.writerows(rows)
        with path.open() as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == cols
            assert list(reader) == [{k:str(v) for k,v in row.items()} for row in rows],name


if __name__ == "__main__":
    if sys.argv[2:] == ["prepare"]:
        prepare()
    elif sys.argv[2:] == ["seal"]:
        receipt_files(collect()[0],create=True)
    else:
        raise ValueError("expected WORK prepare or WORK seal")
