"""Private observation routing, full-tree checks and label-free score receipts."""
import csv
import gzip
import json
import lzma
import hashlib
import sys
import traceback
from collections import defaultdict
from itertools import groupby

import numpy as np
from threadpoolctl import threadpool_limits

from .line_inputs import CACHE, ROOT, SCRATCH, WAVES, choice, fingerprint, wave
from .ninth_graph import by_key, prod, production_for, sources
from .sixteenth_predict import expanded, score
from whole import line_rules as rules, transfer
from whole.body_signal import row_hash

OUT = ROOT / "line-transfer"
BASES = ("initialized", "registered")


def digest(vec):
    return hashlib.sha256(vec.astype("<f8").tobytes()).hexdigest()


def saved_rows(selected):
    with lzma.open(ROOT / wave / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == choice.HEADER
        for k, part in groupby(reader, lambda r:r[0]):
            if k in selected:
                yield k, list(part)


def shifted(selected):
    data = defaultdict(dict)
    if wave == "ninth":
        with gzip.open(ROOT / wave / "observations.tsv.gz", "rt") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                k, i = r["issue"], r["id"]
                if k in selected:
                    assert i not in data[k]
                    data[k][i] = tuple(int(r[c]) for c in ("raw_exact","moved_exact"))
    return data


def apply(rows, terms, weights, record, files, product, moved):
    # All routing takes place outside this function. The first field is blank.
    assert all(r[0] == "" for r in rows)
    b = transfer.predict(rows, terms, weights)
    scores, evidence, invalid = score(rows, b, files, expanded(record))
    spec = rules.screen(record)
    marks, stats, counts, error = [], {}, {}, ""
    if any(spec):
        try:
            marks, stats, counts = rules.compiler(spec, files, product)
            ordered = [r for r in rows if not r[1].startswith("u")]
            h = hashlib.sha256("".join(r[1]+"\t"+r[2]+"\n" for r in ordered).encode()).hexdigest()
            assert stats["order"] == h
            assert stats["methods"] == stats["visited"] == len(ordered)
        except Exception as exc:
            traceback.print_exc()
            marks, error = [], type(exc).__name__
    levels = rules.tiers(rows, marks, moved)
    audit = dict(frames=len(spec[0]), pairs=len(spec[1]), invalid=invalid,
                 recovery=int(evidence.any(axis=1).sum()), error=error,
                 **{c:stats.get(c, "") for c in rules.STATS},
                 **{c:counts.get(c, 0) for c in rules.FIELDS})
    return scores, levels, marks, audit


def predict():
    selected = {r["issue"]:r for r in choice.read(OUT/"sources.csv") if r["wave"] == wave}
    source = by_key(wave + "-census")
    previous = transfer.indexed(CACHE/wave/"source.csv")
    weights = transfer.models("future")
    moves = shifted(selected)
    builds = transfer.indexed(ROOT/wave/"observations-build.csv") if wave == "ninth" else {}
    receipts = {}
    if wave in ("sixteenth","seventeenth"):
        receipts = {(r["issue"],r["model"]):r for r in choice.read(ROOT/wave/"predictions.csv")
                    if r["model"] in ("initialized","fusion","registered")}
    records = []
    for key, rows in saved_rows(selected):
        ref = selected.pop(key)
        pin = source[key]
        assert int(ref["declarations"]) == sum(not r[1].startswith("u") for r in rows)
        assert not ref["error"] and pin["parent"] == ref["parent"]
        record = json.loads(gzip.decompress((SCRATCH/(key+".gz")).read_bytes()))
        assert fingerprint(record) == ref["observed"]
        order = row_hash(rows)
        terms = transfer.body_rank.signal(CACHE/wave, ref, rows, previous[key])
        moved = None
        if wave == "ninth":
            vec = [moves[key].get(r[1],(-1,-1)) for r in rows]
            assert all(x[0] == int(r[choice.HEADER.index("all_raw_exact")]) for r,x in zip(rows,vec))
            assert sum(a!=b for a,b in vec) == int(builds[key]["changed"])
            moved = np.array([b for a,b in vec])
        for r in rows:
            r[0] = ""
        files = sources(pin) if any(expanded(record)) or any(rules.screen(record)) else {}
        scores, levels, marks, audit = apply(rows, terms, weights, record, files, production_for(wave, prod), moved)
        del files
        if wave in ("sixteenth","seventeenth"):
            for name,v in scores.items():
                frozen = receipts.pop((key,name))
                assert frozen["candidate_order"] == order and frozen["scores"] == digest(v)
        snapshots = []
        for model in BASES:
            for arm, mask in levels.items():
                depends = arm in ("loop","combined") and audit["frames"] or (
                    arm in ("numeric","swapped","combined") and audit["pairs"])
                missing = bool(audit["error"] and depends)
                v = rules.promote(scores[model], mask)
                cutoff = np.partition(v,-10)[-10]
                snapshots.append(dict(model=model, arm=arm, status="failed" if missing else "ok",
                    promoted="" if missing else int(mask.sum()), scores="" if missing else digest(v),
                    ahead="" if missing else int((v>cutoff).sum()), tied="" if missing else int((v==cutoff).sum())))
        data = dict(issue=key, wave=wave, pool=len(rows), order=order, audit=audit, marks=marks, receipts=snapshots)
        records.append(data)
        # Keep base scores in private scratch for a fresh numerical join after publication.
        np.savez_compressed(SCRATCH/(key+".npz"),**{name:scores[name] for name in BASES})
        if audit["frames"] or audit["pairs"]:
            print(key, audit["paths"], audit["error"] or "ok", len(marks), flush=True)
    assert not selected and not receipts
    (SCRATCH/"sealed.json").write_text(json.dumps(records, sort_keys=True))
    print("finished",wave,len(records),flush=True)


def publish():
    seen, audit, marks, receipts = set(), [], [], []
    for w in WAVES:
        folder = SCRATCH.parent/w
        for r in json.loads((folder/"sealed.json").read_bytes()):
            key = r["issue"]
            assert key not in seen and r["wave"] == w
            seen.add(key)
            ref = dict(wave=w, issue=key)
            item = dict(r["audit"])
            item["method_order"] = item.pop("order")
            audit.append(dict(**ref, pool=r["pool"], order=r["order"], **item))
            marks.extend(dict(**ref,**s) for s in r["marks"])
            receipts.extend(dict(**ref,**s) for s in r["receipts"])
    assert len(seen)==238 and len(receipts)==238*14+32*4
    for name,rows in [("audit",audit),("marks",marks),("receipts",receipts)]:
        path = OUT/(name+".csv")
        fields = list(rows[0]) if rows else ["wave","issue",*rules.DETAIL]
        if not path.exists():
            with path.open("x") as f:
                writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        assert choice.read(path) == [{k:str(v) for k,v in r.items()} for r in rows]
    print("receipts",len(receipts),"marks",len(marks),"failures",sum(bool(r["error"]) for r in audit))


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        if sys.argv[2:] == ["publish"]:
            publish()
        else:
            assert len(sys.argv)==2
            predict()
