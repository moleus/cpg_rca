"""Reconcile language counters with the full file graph. No text or path names."""
import csv
from collections import Counter,defaultdict
import hashlib
import json
import lzma
from pathlib import Path
import sys
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"languages20"
METRICS="""empty_types nodes contains error missing diagnostics functions types call_sites parameters
locals globals fields static assignments names reads writes calls unresolved_names
single_name ambiguous_name links""".split()
CATEGORIES=("native","jvm","scripts")
FIELDS="issue file path_sha blob size category ext grammar".split()+METRICS+["syntax"]
GRAMMARS={".go":"go",".m":"objc",".groovy":"groovy",".scala":"scala",".js":"javascript",
          ".jsx":"javascript",".ts":"typescript",".php":"php",".py":"python",".sh":"bash",
          ".sql":"sql",".pl":"perl"}


def typed(r):
    assert list(r)==FIELDS
    assert len(bytes.fromhex(r["blob"]))==20
    for name in ("path_sha","syntax"):
        assert len(bytes.fromhex(r[name]))==32
    assert r["category"] in CATEGORIES and r["grammar"]==GRAMMARS[r["ext"]]
    result=dict(r)
    for k in ["file","size",*METRICS]:
        result[k]=int(r[k])
        assert result[k]>=0
    assert result["empty_types"]<=result["nodes"]
    assert result["nodes"]==1+result["contains"]
    assert result["links"]==result["names"]==sum(result[s] for s in ("unresolved_names","single_name","ambiguous_name"))
    assert result["diagnostics"] in (0,1)
    if result["error"] or result["missing"]:
        assert result["diagnostics"]
    return result


def reconcile(ref,native,rows):
    for col in ("issue","repo","parent","file_graph","native"):
        assert ref[col]==native[col]
    n=lambda k:int(native[k])
    assert n("verified")==n("native") and not n("absent")
    assert n("parsed")==n("c")+n("cpp")==n("native")-n("unsupported")
    assert n("unit")+n("error_roots")==n("parsed")
    assert n("checked_nodes")==n("parsed")+n("symbol")+n("contains")
    assert n("checked_edges")==sum(n(k) for k in ("contains","candidate","reads","writes","calls"))
    assert n("calls")==n("call") and n("reads")==n("read")+n("update")
    assert n("writes")==n("write")+n("update")+n("init")
    for op in ("read","write","update","call"):
        assert n(op)==sum(n(op+"_"+kind) for kind in ("lexical","unique","ambiguous","unknown"))
    data=[typed(r) for r in rows]
    digest=hashlib.sha256()
    for r in data:
        assert r["issue"]==ref["issue"]
        digest.update((json.dumps(r,sort_keys=True)+"\n").encode())
    assert digest.hexdigest()==native["additional_sha256"]
    assert len(data)==n("additional_parses")==len({r["file"] for r in data})==n("additional_paths")
    assert len({r["path_sha"] for r in data})==len(data)
    assert sum(r["diagnostics"] for r in data)==n("additional_diagnostics")
    counts=Counter(r["category"] for r in data)
    assert counts["jvm"]==int(ref["jvm"]) and counts["scripts"]==int(ref["scripts"])
    assert counts["native"]==n("unsupported")
    assert Counter(r["ext"][1:] for r in data if r["category"]=="native")==json.loads(native["extensions"])
    assert len(data)+n("parsed")==sum(int(ref[c]) for c in CATEGORIES)


def read_xz(path):
    with lzma.open(path,"rt") as f:
        return list(csv.DictReader(f))


def pack(path,rows):
    if not path.exists():
        temp=path.with_suffix(".writing")
        with lzma.open(temp,"wt",preset=5) as f:
            writer=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        assert read_xz(temp)==rows
        temp.replace(path)
    assert read_xz(path)==rows


def publish(folder,checkpoint=False):
    inventory=table(ROOT/"twentieth/file-graph.csv")
    assert len(indexed(inventory))==39
    summary=[]
    more=[]
    if not folder:
        archive=indexed(table(OUT/"snapshots.csv"))
        grouped=defaultdict(list)
        for r in read_xz(OUT/"files.csv.xz"):
            grouped[r["issue"]].append(r)
    for ref in inventory:
        key=ref["issue"]
        if folder:
            source=folder/(key+".csv")
            if checkpoint and not source.exists():
                continue
            native,=table(source)
            other=folder/(key+".files.csv")
            rows=table(other) if other.exists() else []
            assert table(source)==[native] and (table(other) if other.exists() else [])==rows
        else:
            native=archive.pop(key)
            rows=grouped.pop(key,[])
        reconcile(ref,native,rows)
        summary.append(native)
        more.extend(rows)
    if not folder:
        assert not grouped and not archive
    print(len(summary),"verified snapshots",len(more),"additional files")
    if checkpoint:
        return
    assert [sum(int(r[c]) for r in inventory) for c in CATEGORIES]==[14720,848,25038]
    assert len(summary)==39 and len(more)+sum(int(r["parsed"]) for r in summary)==40606
    grouped=defaultdict(list)
    for r in more:
        grouped[r["category"],r["ext"],r["grammar"]].append(r)
    metrics=[]
    for (kind,ext,grammar),rows in sorted(grouped.items()):
        metrics.append(dict(category=kind,ext=ext,grammar=grammar,paths=len(rows),blobs=len({r["blob"] for r in rows}),
                            snapshots=len({r["issue"] for r in rows}),**{c:sum(int(r[c]) for r in rows) for c in METRICS}))
    totals=[]
    for family in ("all","hawq","netbeans","other"):
        subset=[r for r in summary if family=="all" or (family=="other" and r["repo"] not in ("hawq","netbeans"))
                or r["repo"]==family]
        nums={k:sum(int(r[k]) for r in subset) for k in summary[0] if k not in
              ("repo","parent","issue","file_graph","extensions","graph_sha256","coverage_sha256","additional_sha256")}
        totals.append(dict(group=family,snapshots=len(subset),**nums))
    if not folder:
        assert all((OUT/k).is_file() for k in ("extensions.csv","totals.csv"))
    OUT.mkdir(exist_ok=True)
    save(OUT/"snapshots.csv",summary)
    save(OUT/"extensions.csv",metrics)
    save(OUT/"totals.csv",totals)
    pack(OUT/"files.csv.xz",more)
    print("verified two reads of aggregate and per-file data")


if __name__=="__main__":
    assert __debug__ and (len(sys.argv)==2 or (len(sys.argv)==3 and sys.argv[2]=="--checkpoint"))
    publish(None if sys.argv[1]=="--verify" else Path(sys.argv[1]),len(sys.argv)==3)
