"""Rejoin receipts to pinned file trees, verify every blob and count repeated inputs."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import sys
import zlib
from whole.fit_audit import ROOT,table,indexed,save
from whole.language_export20 import OUT,GRAMMARS,read_xz
from whole.language_inventory import TEST,extension
from whole.languages20 import entries
from whole.native_graph import encode
from whole.native_sources import language,read_blob,sha


def inspect(mirrors,scratch):
    archived=indexed(table(OUT/"snapshots.csv"))
    rows=read_xz(OUT/"files.csv.xz")
    other={(r["issue"],int(r["file"])):r for r in rows}
    assert len(other)==len(rows)
    cache=scratch/("syntax-"+sha(Path("whole/native_syntax.py").read_bytes())[:14])
    assert cache.is_dir()
    known={}
    records=[]
    for ref in table(ROOT/"twentieth/file-graph.csv"):
        key=ref["issue"]
        stats=archived.pop(key)
        coverage=hashlib.sha256()
        diagnostics=Counter()
        for path,(fid,blob,cat) in sorted(entries(ref,mirrors).items()):
            data=read_blob(scratch/"blobs",blob)
            lang=language(path) if cat=="native" else "unsupported"
            if cat=="native":
                coverage.update(encode([path.hex(),fid,blob,lang])+b"\n")
            if lang=="unsupported":
                r=other.pop((key,fid))
                ext=extension(path)
                lang=GRAMMARS[ext]
                assert (r["category"],r["ext"],r["grammar"])==(cat,ext,lang)
                assert (r["blob"],int(r["size"]),r["path_sha"])==(blob,len(data),sha(path))
                syntax=r["syntax"]
                error=int(r["diagnostics"])
                diagnostics["additional"]+=error
            else:
                packed=zlib.decompress((cache/(blob+"."+lang)).read_bytes())
                syntax=sha(packed)
                if (blob,lang) in known:
                    error=known[blob,lang][1]
                else:
                    error=int(any(n[0] in ("error","missing","residual") for n in json.loads(packed)))
                diagnostics["native"]+=error
            assert known.setdefault((blob,lang),(syntax,error))==(syntax,error)
            records.append((key,cat,lang,blob,bool(TEST.search(path)),error,len(data)))
        assert coverage.hexdigest()==stats["coverage_sha256"]
        assert diagnostics["native"]==int(stats["diagnostic_files"])
        assert diagnostics["additional"]==int(stats["additional_diagnostics"])
    assert len(records)==40606 and not archived and not other
    return records


def aggregate(records):
    groups=defaultdict(list)
    for r in records:
        for scope in ("all","test_hint" if r[4] else "no_test_hint"):
            groups[scope,"all","all"].append(r)
            groups[scope,r[1],"all"].append(r)
            groups[scope,r[1],r[2]].append(r)
    for (scope,category,grammar),rows in sorted(groups.items()):
        yield dict(scope=scope,category=category,grammar=grammar,paths=len(rows),snapshots=len({r[0] for r in rows}),
                   blobs=len({r[3] for r in rows}),inputs=len({(r[2],r[3]) for r in rows}),
                   diagnostics=sum(r[5] for r in rows),diagnostic_inputs=len({(r[2],r[3]) for r in rows if r[5]}),
                   empty=sum(not r[6] for r in rows),total_bytes=sum(r[6] for r in rows))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    data=inspect(*map(Path,sys.argv[1:]))
    report=list(aggregate(data))
    save(OUT/"inputs.csv",report)
    print(report[0])
