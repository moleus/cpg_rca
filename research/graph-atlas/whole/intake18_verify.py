"""Recompute the nine arms and family denominators independently of the scorer."""
import csv
import gzip
import lzma
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from fifteenth_verify import BASE, CHANNELS, FIELDS, keyed, load_weights, read, reconstruct, sha, worst
from seventeenth_verify import ARMS as EARLIER, compare_vector, promotions, recovered

ROOT = BASE / "eighteenth"
RESULT = ROOT / "evaluation"
ARMS = EARLIER + ("two", "isolated")
SEPARATE = {"ACE","BIGTOP","CLOUDSTACK","FOP","HTRACE","TUSCANY"}


def line_tiers(header, rows):
    indices = [header.index("all_"+c) for c in ("raw_exact","raw_methods","deep_receiver")]
    tiers = np.zeros((2, len(rows)), dtype=np.int64)
    for i, row in enumerate(rows):
        if row[3] == "1" and row[1].isdigit():
            exact, raw, deep = [int(row[j]) for j in indices]
            tiers[0,i] = exact == 2
            tiers[1,i] = exact == 2 and max(raw,deep) < 0
    return dict(zip(ARMS[-2:], tiers, strict=True))


def totals(cohort, cases):
    data = keyed(RESULT/"summary.csv","family","group","model")
    for scope in ("separate", "related", "disjoint"):
        chosen = [k for k in cases if scope=="disjoint" or
                  (k.split("-")[0] in SEPARATE) == (scope=="separate")]
        for group in ("primary","unique","outside"):
            keys = [k for k in chosen if int(cohort[k][group])]
            hits = {m:{k for k in keys if 1<=int(cases[k][m])<=10} for m in ARMS}
            for model, got in hits.items():
                row = data.pop((scope,group,model))
                assert int(row["reports"])==len(keys) and int(row["hits"])==len(got)
                assert int(row["repos"])==len({cohort[k]["repo"] for k in keys})
                for plus,minus,base in [("gains","losses","union"),("gained_initial","lost_initial","initialized")]:
                    assert int(row[plus])==len(got-hits[base]) and int(row[minus])==len(hits[base]-got)
                assert row["need"] == (str(len(keys)-len(keys)//5) if keys else "")
                assert row["reaches_threshold"] == (str(int(5*len(got)>=4*len(keys))) if keys else "")
                assert row["fraction"] == (str(len(got)/len(keys)) if keys else "")
    assert not data


def verify(cache=None):
    cohort = keyed(ROOT/"eligibility.csv")
    primary = {k for k,r in cohort.items() if int(r["primary"])}
    audit = keyed(ROOT/"all-audit.csv")
    inputs = keyed(ROOT/"source-content.csv")
    census = keyed(BASE.parents[1]/"results/eighteenth-census.csv")
    assert set(cohort)==set(audit)==set(inputs)==set(census) and len(cohort)==35
    assert sum(int(x["paths"]) for x in inputs.values())==59708
    body = keyed(BASE/"body/eighteenth/source.csv") if primary else {}
    cases = keyed(RESULT/"cases.csv")
    edits = keyed(RESULT/"edits.csv","issue","id")
    channels,info = keyed(ROOT/"channels.csv"),keyed(ROOT/"compiler.csv")
    assert primary==set(cases)==set(channels)==set(body)==set(info)
    receipts = keyed(ROOT/"predictions.csv","issue","model")
    ranks = keyed(RESULT/"ranks.csv","issue","model")
    labels,points,hints = defaultdict(set),defaultdict(list),defaultdict(list)
    for name,group in (("marks",points),("recovered",hints)):
        for r in read(ROOT/(name+".csv")):
            assert r["issue"] in primary
            group[r["issue"]].append(r)
    with gzip.open(ROOT/"targets.tsv.gz","rt") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            k = r["issue"]
            assert k in cohort and r["method"] not in labels[k]
            labels[k].add(r["method"])
    weights = load_weights(False)
    count = full = 0
    with lzma.open(ROOT/"methods.tsv.xz","rt") as stream:
        reader = csv.reader(stream,delimiter="\t")
        header = next(reader)
        assert header == ["issue","id","method","production","prior_score"] + [
            v+"_"+c for v in ("prior","all") for c in FIELDS]
        for k,part in groupby(reader,lambda r:r[0]):
            ref,pin = audit.pop(k),census[k]
            assert inputs[k]["manifest"]==pin["java_manifest_sha256"]==ref["manifest"]
            assert inputs[k]["paths"]==pin["regular_java"]==ref["parsed"]
            assert inputs[k]["parent"]==pin["parent"] and inputs[k]["tree"]==pin["tree"]
            rows = list(part)
            count += len(rows)
            names = Counter(r[2] for r in rows)
            edit = [i for i,r in enumerate(rows) if names[r[2]]==1 and r[2] in labels[k]]
            assert len(labels[k])==int(ref["gold"]) and len(edit)==int(ref["mapped"])
            assert len(rows)==len({r[1] for r in rows})==int(ref["pool"])
            prior = np.array([float(r[4] or 0) for r in rows])
            pos = min((int((prior>=prior[i]).sum()) for i in edit),default=0)
            assert pos==int(ref["initialized"])
            if k not in primary:
                continue
            full += len(rows)
            b = body[k]
            order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
            assert b["order"]==order and b["manifest"]==ref["manifest"]
            assert b["parent"]==pin["parent"] and int(b["rows"])==len(rows)==int(info[k]["pool"])
            if int(info[k]["trigger"]):
                assert info[k]["compiler_paths"]==pin["regular_java"]
            old = recovered(rows,hints[k],channels[k])
            levels = promotions(rows,points[k],info[k])
            levels.update(line_tiers(header,rows))
            for arm in ARMS[-2:]:
                assert int(info[k][arm]) == levels[arm].sum()
            vectors = {"initialized":prior}
            if cache:
                with np.load(cache/"eighteenth"/(k+".npz"),allow_pickle=False) as data:
                    assert str(data["digest"])==order and tuple(data["names"])==CHANNELS
                    terms = data["scores"]
                    assert terms.shape==(len(rows),5) and sha(terms.tobytes())==b["signals"]
                vectors = reconstruct(rows,terms.astype("<f8"),weights)
                vectors["registered"] = len(rows)*old-worst(vectors["fusion"])
                for arm,t in levels.items():
                    base = vectors["union" if arm in ARMS[-2:] else "registered"]
                    vectors[arm] = len(rows)*t-worst(base) if t.any() else base
                    if edit:
                        level,value = max((t[i],base[i]) for i in edit)
                        rank = ((t>level)|((t==level)&(base>=value))).sum()
                        assert int(cases[k][arm])==rank
            for i in edit:
                observed = edits.pop((k, rows[i][1]))
                for arm in ARMS:
                    if arm in vectors:
                        v = vectors[arm]
                        assert int(observed[arm])==int(np.searchsorted(np.sort(-v),-v[i],side="right"))
            for name in ARMS:
                rec,rank = receipts.pop((k,name)),ranks.pop((k,name))
                assert rec["candidate_order"]==order and int(rec["pool"])==len(rows)
                assert int(rank["top10"])==int(0<int(rank["rank"])<=10)
                assert rank["rank"]==cases[k][name]
                if name in vectors:
                    compare_vector(vectors[name],edit,rec,rank)
                if name in levels and not levels[name].any():
                    assert rank["rank"]==cases[k]["union" if name in ARMS[-2:] else "registered"]
    assert not audit and not receipts and not ranks and not edits
    totals(cohort,cases)
    print(len(cohort),"reports",count,"candidates",full,"eligible candidates",
          "full reconstruction" if cache else "offline table and initialization check")


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        verify(Path(sys.argv[1]) if len(sys.argv)>1 else None)
