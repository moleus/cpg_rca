"""Routing and locked scoring for intake 18. No outcome files in the prediction loop."""
import csv
import gzip
import json
import lzma
import os
import sys
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from . import eighteenth_policy as policy
from . import seventeenth_predict as old
from .seventeenth_predict import choice, expanded, rules, sha, transfer

WAVE="eighteenth"
FOLDER=choice.ROOT/WAVE
LOCK=Path("results/eighteenth-lock.sha256")
DIGEST="70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f"
MODELS=(*old.MODELS,"two",policy.PRIMARY)
OUTPUTS=old.OUTPUTS


def check_lock():
    if not __debug__ or os.environ.get("ATLAS_INTAKE")!=WAVE or sha(LOCK.read_bytes())!=DIGEST:
        raise RuntimeError("Wrong wave, registration hash or assertions disabled")
    entries=[s.split("  ",1) for s in LOCK.read_text().splitlines()]
    assert len(entries)==25 and len({f for _,f in entries})==25
    for digest,path in entries:
        assert sha(Path(path).read_bytes())==digest,path
    assert policy.PRIMARY=="isolated" and len(set(MODELS))==9


def prepare():
    from .ninth import descriptions, save_json
    from .failure_signals import recover
    from whole.body_signal import observe
    check_lock()
    flags=transfer.indexed(FOLDER/"eligibility.csv")
    assert len(flags)==35
    keys=[k for k,r in flags.items() if r["primary"]=="1"]
    text=descriptions()
    records={}
    if keys:
        for key,(logs,headers,frames) in zip(keys,observe([text[k] for k in keys]),strict=True):
            records[key]=dict(logs=logs,headers=headers,frames=frames,extra=recover(text[key],logs))
            expanded(records[key])
    path=Path(os.environ["BODY_CACHE"])/(WAVE+"-observed.gz")
    if not path.exists():
        save_json(path,records)
    assert json.loads(gzip.decompress(path.read_bytes()))==records
    print(len(keys),"eligible inputs")


def apply(rows,terms,weights,files,record,production):
    assert all(r[0]=="" and len(r)==len(choice.HEADER) for r in rows)
    expanded(record)
    bases=transfer.predict(rows,terms,weights)
    scores,channels,info,marks,recovered=old.apply(rows,bases,files,record,production)
    more,counts=policy.order(rows,scores)
    scores.update(more)
    assert tuple(scores)==MODELS and all(len(v)==len(rows) and np.isfinite(v).all() for v in scores.values())
    return scores,channels,dict(info,**counts),marks,recovered


def collect(keep=False):
    from .ninth_graph import prod, production_for, sources
    check_lock()
    cache=Path(os.environ["BODY_CACHE"])
    observed=json.loads(gzip.decompress((cache/(WAVE+"-observed.gz")).read_bytes()))
    pins=transfer.indexed(Path("results/eighteenth-census.csv"))
    assert set(observed)<=pins.keys()
    data={name:[] for name in OUTPUTS}
    vectors={}
    if not observed:
        return data,vectors
    stats=transfer.indexed(cache/WAVE/"source.csv")
    assert stats.keys()==observed.keys()
    weights=transfer.models("future")
    with threadpool_limits(limits=1),lzma.open(FOLDER/"methods.tsv.xz","rt") as f:
        reader=csv.reader(f,delimiter="\t")
        assert next(reader)==choice.HEADER
        for key,part in groupby(reader,lambda r:r[0]):
            if key not in observed:
                continue
            record=observed.pop(key)
            rows=list(part)
            assert len({r[1] for r in rows})==len(rows)
            pin=pins[key]
            ref=dict(issue=key,parent=pin["parent"],manifest=pin["java_manifest_sha256"])
            terms=transfer.body_rank.signal(cache/WAVE,ref,rows,stats[key])
            files=sources(pin) if any(expanded(record)) or any(rules.screen(record)) else {}
            for r in rows:
                r[0]=""
            scores,channels,info,marks,recovered=apply(rows,terms,weights,files,record,production_for(WAVE,prod))
            del files
            for r in rows:
                r[0]=key
            data["predictions"].extend(transfer.receipt(key,rows,scores))
            data["channels"].append(dict(issue=key,**channels))
            data["compiler"].append(dict(issue=key,**info))
            data["marks"].extend(dict(issue=key,**m) for m in marks)
            data["recovered"].extend(dict(issue=key,**m) for m in recovered)
            if keep:
                vectors[key]=([r[2] for r in rows],scores,[r[1] for r in rows])
    assert not observed and len(data["predictions"])==9*len(stats)
    return data,vectors


def receipt_files(data,create=False):
    empty=dict(predictions="issue model pool candidate_order scores ahead tied cutoff",
               channels="issue logs headers frames extra recognized matched invalid matrix",
               compiler="issue trigger field_screen clause_count dispatch_screen pool declarations order "
               +" ".join("compiler_"+x for x in rules.STATS)+" "+" ".join(old.COUNT)
               +" sites field dispatch clause tier1 tier2 two isolated",
               marks="issue "+" ".join(rules.DETAIL),
               recovered="issue id negative_end charset cast initialization")
    for name,rows in data.items():
        path=FOLDER/(name+".csv")
        fields=list(rows[0]) if rows else empty[name].split()
        if create and not path.exists():
            with path.open("x") as f:
                out=csv.DictWriter(f,fieldnames=fields,lineterminator="\n")
                out.writeheader()
                out.writerows(rows)
        with path.open() as f:
            reader=csv.DictReader(f)
            assert reader.fieldnames==fields
            assert list(reader)==[{k:str(v) for k,v in row.items()} for row in rows],name


if __name__=="__main__":
    if sys.argv[2:]==["prepare"]:
        prepare()
    else:
        assert sys.argv[2:]==["seal"]
        for name in ("all-audit.csv","targets.tsv.gz","prior-audit.csv","evaluation"):
            assert not (FOLDER/name).exists()
        data,_=collect()
        receipt_files(data,create=True)
        print("sealed",len(data["predictions"]),"vectors")
