"""Recompile only changed, strict frame unions. Original roots stay read-only."""
import gzip
import hashlib
import json
import sys
from pathlib import Path

from .ninth_graph import Worker, observations, prod, production_for, sources, wave, by_key
from stored_graphs import RESULTS, read, sha


def run(scratch):
    assert wave in ("fifteenth","sixteenth","seventeenth","eighteenth")
    pins=by_key(wave+"-census")
    out=scratch/"augmented"
    out.mkdir(exist_ok=True)
    worker=Worker(heap=5120,cpus=3,extra=True,log_info=True)
    lookup={r["issue"]:r for r in read(RESULTS/wave/"graphs.csv") if r["view"]=="all"}
    changed=[]
    for k,g in sorted(lookup.items()):
        before=observations(k,"all")
        assert sha(json.dumps(before,sort_keys=True).encode())==g["roots_sha256"]
        after=json.loads(gzip.decompress((scratch/(wave+"-union")/(k+".gz")).read_bytes()))
        assert after["anchors"]==before["anchors"] and after["lines"]==before["lines"]
        assert after["stack"][:len(before["stack"])]==before["stack"]
        if before!=after:
            changed.append((k,g,after))
    print(wave,len(lookup),"changed",len(changed),flush=True)
    try:
        for k,g,after in changed:
            pin=pins[k]
            assert g["manifest"]==pin["java_manifest_sha256"] and g["parent"]==pin["parent"]
            dest=out/(k+".gz")
            if dest.exists():
                assert sha(dest.read_bytes())==(out/(k+".sha")).read_text()
                continue
            files=sources(pin)
            tmp=dest.with_suffix(".writing")
            with gzip.open(tmp,"wb",compresslevel=1) as f:
                stats=worker.run(files,after,production_for(wave,prod),f.write)
            del files
            for field in ("digest","methods","nodes","edges","methodEdges","parsed","diagnostics",
                          "syntax","sourceCalls","invocations","boundMethods","boundAccess","logs","logMethods"):
                assert str(stats.get(field,0))==(g[field] or "0"),(k,field,stats.get(field),g[field])
            (out/(k+".sha")).write_text(sha(tmp.read_bytes()))
            tmp.replace(dest)
            print(k,stats["methods"],stats["frameMethods"],flush=True)
    finally:
        worker.close()


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    run(Path(sys.argv[2]))
