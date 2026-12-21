"""Recompute assessment directly from numerical receipts, without prediction imports."""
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

WAVE = "seventeenth"
ROOT = BASE / WAVE
RESULT = ROOT / "evaluation"
RULES = ("field", "dispatch", "clause")
ARMS = ("initialized", "fusion", "registered", *RULES, "union")


def recovered(rows, hints, channel):
    mat = np.zeros((len(rows),4),dtype="<i2")
    ids = {r[1]: i for i,r in enumerate(rows)}
    seen = set()
    for r in hints:
        i = ids[r["id"]]
        assert i not in seen and rows[i][3] == "1"
        seen.add(i)
        mat[i] = [int(r[k]) for k in ("negative_end","charset","cast","initialization")]
        assert mat[i].min() >= 0 and mat[i].max() > 0
    assert len(seen) == int(channel["matched"]) and sha(mat.tobytes()) == channel["matrix"]
    return mat.max(axis=1).astype(np.int64)


def promotions(rows, points, info):
    ids = {r[1]: i for i,r in enumerate(rows)}
    ordered = [r for r in rows if not r[1].startswith("u")]
    digest = sha("".join(r[1]+"\t"+r[2]+"\n" for r in ordered).encode())
    assert int(info["declarations"]) == len(ordered) and digest == info["order"]
    if info["trigger"] == "1":
        assert info["compiler_order"] == digest
        assert int(info["compiler_methods"]) == int(info["compiler_visited"]) == len(ordered)
    else:
        assert not points and not info["compiler_paths"]
    assert int(info["sites"]) == len(points)
    tiers = {k:np.zeros(len(rows),dtype=np.int64) for k in RULES}
    for r in points:
        idx = ids[r["id"]]
        assert not r["id"].startswith("u") and rows[idx][3] == r["production"]
        if r["production"] == "0":
            continue
        tag = r["kind"]
        arm = "clause" if tag in ("assembly","producer") else tag
        # Derive the preferred level from the recorded compiler flags.
        mask = int(r["flag"])
        high = tag in ("field","producer") or tag == "dispatch" and (mask & 3) == 1
        level = 2 if high else 1
        assert int(r["tier"]) == level
        tiers[arm][idx] = max(tiers[arm][idx],level)
    for name in RULES:
        assert (tiers[name]>0).sum() == int(info[name])
    tiers["union"] = np.maximum(np.maximum(tiers["field"],tiers["clause"]),tiers["dispatch"])
    for n in (1,2):
        assert (tiers["union"]==n).sum() == int(info["tier"+str(n)])
    return tiers


def compare_vector(v, edit, rec, rank):
    assert sha(v.astype("<f8").tobytes()) == rec["scores"]
    cutoff = sorted(v,reverse=True)[9] if len(v)>=10 else -np.inf
    assert float(rec["cutoff"]) == cutoff
    assert int(rec["ahead"]) == (v>cutoff).sum() and int(rec["tied"]) == (v==cutoff).sum()
    if edit:
        target = max(v[i] for i in edit)
        assert int(rank["ahead"]) == (v>target).sum()
        assert int(rank["tied"]) == (v==target).sum()
        assert int(rank["rank"]) == int(rank["ahead"])+int(rank["tied"])
    else:
        assert rank["rank"] == "0" and not rank["ahead"] and not rank["tied"]


def verify(cache=None):
    cohort = keyed(ROOT/"eligibility.csv")
    by_edit = keyed(ROOT/"sensitivity/edits.csv", "issue", "id")
    roles = keyed(BASE.parents[1]/"results/seventeenth-roles.csv", "issue", "id")
    assert set(roles) == set(by_edit) and len(roles) == 24
    primary = {k for k,r in cohort.items() if int(r["primary"])}
    audit = keyed(ROOT/"all-audit.csv")
    inputs = keyed(ROOT/"source-content.csv")
    census = keyed(BASE.parents[1]/"results/seventeenth-census.csv")
    assert set(cohort) == set(audit) == set(inputs) == set(census) and len(cohort)==81
    assert sum(int(x["paths"]) for x in inputs.values()) == 74413
    body = keyed(BASE/"body"/WAVE/"source.csv")
    cases = keyed(RESULT/"cases.csv")
    channels,info = keyed(ROOT/"channels.csv"),keyed(ROOT/"compiler.csv")
    assert primary == set(cases) == set(channels) == set(body) == set(info)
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
        assert next(reader) == ["issue","id","method","production","prior_score"] + [
            v+"_"+c for v in ("prior","all") for c in FIELDS]
        for k,part in groupby(reader,lambda r:r[0]):
            ref,pin = audit.pop(k),census[k]
            assert inputs[k]["manifest"] == pin["java_manifest_sha256"] == ref["manifest"]
            assert inputs[k]["paths"] == pin["regular_java"] == ref["parsed"]
            assert inputs[k]["parent"] == pin["parent"] and inputs[k]["tree"] == pin["tree"]
            rows = list(part)
            count += len(rows)
            names = Counter(r[2] for r in rows)
            edit = [i for i,r in enumerate(rows) if names[r[2]]==1 and r[2] in labels[k]]
            assert len(labels[k]) == int(ref["gold"]) and len(edit) == int(ref["mapped"])
            assert len(rows) == len({r[1] for r in rows}) == int(ref["pool"])
            prior = np.array([float(r[4] or 0) for r in rows])
            pos = min((int((prior>=prior[i]).sum()) for i in edit),default=0)
            assert pos == int(ref["initialized"])
            if k not in primary:
                continue
            full += len(rows)
            b = body[k]
            order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
            assert b["order"] == order and b["manifest"] == ref["manifest"]
            assert b["parent"] == pin["parent"] and int(b["rows"]) == len(rows) == int(info[k]["pool"])
            if int(info[k]["trigger"]):
                assert info[k]["compiler_paths"] == pin["regular_java"]
            old = recovered(rows,hints[k],channels[k])
            levels = promotions(rows,points[k],info[k])
            vectors = {"initialized":prior}
            if cache:
                with np.load(cache/WAVE/(k+".npz"),allow_pickle=False) as data:
                    assert str(data["digest"]) == order and tuple(data["names"]) == CHANNELS
                    terms = data["scores"]
                    assert terms.shape == (len(rows),5) and sha(terms.tobytes()) == b["signals"]
                vectors = reconstruct(rows,terms.astype("<f8"),weights)
                base = len(rows)*old-worst(vectors["fusion"])
                vectors["registered"] = base
                for arm,t in levels.items():
                    vectors[arm] = len(rows)*t-worst(base) if t.any() else base
                    # Tuple ordering checks the result independently of scalar encoding.
                    if edit:
                        level,value = max((t[i],base[i]) for i in edit)
                        rank = ((t>level)|((t==level)&(base>=value))).sum()
                        assert int(cases[k][arm]) == rank
            for i in edit:
                key = k, rows[i][1]
                observed = by_edit.pop(key)
                assert observed["role"] == roles[key]["role"]
                for arm in ARMS:
                    if arm in vectors:
                        v = vectors[arm]
                        assert int(observed[arm]) == int(np.searchsorted(np.sort(-v), -v[i], side="right"))
            for name in ARMS:
                rec,rank = receipts.pop((k,name)),ranks.pop((k,name))
                assert rec["candidate_order"] == order and int(rec["pool"]) == len(rows)
                assert int(rank["top10"]) == (0<int(rank["rank"])<=10)
                assert rank["rank"] == cases[k][name]
                if name in vectors:
                    compare_vector(vectors[name],edit,rec,rank)
                if name in levels and not levels[name].any():
                    assert rank["rank"] == cases[k]["registered"]
    assert not audit and not receipts and not ranks and not by_edit
    totals = keyed(RESULT/"summary.csv","group","model")
    for group in ("primary","unique","outside"):
        keys = [k for k in primary if int(cohort[k][group])]
        hits = {m:{k for k in keys if 1<=int(cases[k][m])<=10} for m in ARMS}
        for name,curr in hits.items():
            r = totals.pop((group,name))
            assert int(r["reports"]) == len(keys) and int(r["hits"]) == len(curr)
            assert int(r["gains"]) == len(curr-hits["initialized"])
            assert int(r["losses"]) == len(hits["initialized"]-curr)
            assert int(r["from_registered"]) == len(curr-hits["registered"])
            assert int(r["lost_registered"]) == len(hits["registered"]-curr)
            assert int(r["need"]) == len(keys)-len(keys)//5
            assert r["reaches_threshold"] == (str(int(5*len(curr)>=4*len(keys))) if keys else "")
    assert not totals
    print(len(cohort),"reports",count,"candidates",full,"primary candidates",
          "full reconstruction" if cache else "offline table and initialization check")


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        verify(Path(sys.argv[1]) if len(sys.argv)>1 else None)
