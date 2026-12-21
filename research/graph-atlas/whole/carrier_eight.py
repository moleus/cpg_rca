"""Descriptive diagnostic on the eight already evaluated reports. No rankings."""
import csv
import gzip
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from body_signal import observe
from carrier_scan import BASE, RESULTS, build, read, scan_issue, select, worker_for, write


def run(dest):
    from atlas.ninth import descriptions
    reports = descriptions()
    keys = sorted(r["issue"] for r in read(RESULTS / "transfer/cases.csv"))
    assert len(keys) == 8
    target = defaultdict(set)
    with gzip.open(BASE / "targets.tsv.gz","rt") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            target[r["issue"]].add(r["method"])
    assert sum(len(target[k]) for k in keys) == 20
    cases, decisions, edits, sites = [], [], [], []
    with tempfile.TemporaryDirectory() as scratch:
        cp = build(Path(scratch))
        for key in keys:
            worker = worker_for(cp)
            try:
                g, meta = scan_issue(worker,key)
            finally:
                worker.close()
            logs = observe([reports[key]])[0][0]
            info = {"issue":key, **{k:meta[k] for k in (
                "parent","manifest","digest","parsed","methods","nodes","edges","syntax","diagnostics")}}
            unique = set()
            stats = Counter()
            site_counts = Counter()
            for index, log in enumerate(logs,1):
                outcome, literals, hits = select(log,list(g.sites.values()))
                stats[outcome] += 1
                if outcome == "unique":
                    unique.add(hits[0])
                    site_counts[hits[0]] += 1
                decisions.append(dict(issue=key,observation=index,outcome=outcome,
                                      literal_candidates=" ".join(map(str,literals)),
                                      with_level=" ".join(map(str,hits))))
            for s in g.sites.values():
                sites.append(dict(issue=key,site=s.id,method=g.methods[s.owner],line=s.line,level=s.level,
                                  literal_parts=len(s.parts),chosen=site_counts[s.id]))
            counts = Counter(b.family for b in g.bridges)
            info.update(logs=len(logs),candidates=len(g.sites),unique=stats["unique"],ambiguous=stats["ambiguous"],
                        missing_level=stats["missing_level"],no_match=stats["no_match"],selected_sites=len(unique),
                        list_edges=counts["list"],array_edges=counts["array"],buffer_edges=counts["buffer"])
            methods = defaultdict(list)
            for i, method in g.methods.items():
                if method in target[key]:
                    methods[method].append(i)
            assert methods.keys() == target[key] and all(len(v)==1 for v in methods.values())
            info["edited"] = len(methods)
            keys_here = []
            for name in sorted(methods):
                i, = methods[name]
                record = dict(issue=key,id=i,method=name)
                for label, roots in (("any",g.sites),("selected",unique)):
                    for mask,suffix in enumerate(("base","augmented")):
                        distances = [g.routes[root,mask][i] for root in roots if i in g.routes[root,mask]]
                        col = label+"_"+suffix
                        record[col] = min(distances,default=-1)
                        keys_here.append(col)
                        info[col] = info.get(col,0)+int(bool(distances))
                        info[col+"_24"] = info.get(col+"_24",0)+int(any(d<=24 for d in distances))
                edits.append(record)
            for suffix in ("","_24"):
                for mode in ("any","selected"):
                    assert info[mode+"_base"+suffix] <= info[mode+"_augmented"+suffix]
            cases.append(info)
            print(key,info["parsed"],info["methods"],len(logs),stats,counts,flush=True)
            del g
    for name,rows in (("eight",cases),("decisions",decisions),("sites",sites),("edits",edits)):
        write(dest / (name+".csv"),rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(Path(sys.argv[2]))
