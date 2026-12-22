"""Preserve shortest compatible paths on the 25 original difficult cases only."""
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

from .ninth_graph import Worker, observations, prod, production_for, sources, wave, by_key
from pm_frames import WAVES, DEST
from routes_seal import RESULTS, read, sha, keyed


def run(root):
    assert wave in WAVES
    base=root/"return-observer"
    base.mkdir(exist_ok=True)
    truth=keyed(DEST/"graphs.csv")
    keys={r["issue"] for r in read(DEST/"cases.csv") if r["wave"]==wave and r["primary"]=="1"}
    assert len(keys)==dict(zip(WAVES,(8,3,10,4)))[wave]
    refs={r["issue"]:r for r in read(RESULTS/wave/"graphs.csv") if r["view"]=="all"}
    pins=by_key(wave+"-census")
    side=Path(os.environ["RETURN_SIDE"])
    worker=Worker(heap=5400,cpus=3,extra=True,log_info=True)
    try:
        for k in sorted(keys):
            dest=base/(k+".gz")
            marker=dest.with_suffix(".sha")
            if marker.exists():
                assert sha(dest.read_bytes())==marker.read_text()
                continue
            print(wave,k,"start",flush=True)
            ref,old,pin=refs[k],truth[k],pins[k]
            assert ref["tree"]==pin["tree"] and ref["parent"]==pin["parent"]
            assert ref["manifest"]==old["manifest"]==pin["java_manifest_sha256"]
            roots=observations(k,"all")
            assert sha(json.dumps(roots,sort_keys=True).encode())==old["old"]
            h=hashlib.sha256()
            side.write_bytes(b"")
            stats=worker.run(sources(pin),roots,production_for(wave,prod),h.update)
            assert stats["digest"]==old["digest"] and h.hexdigest()==old["original_stream"],k
            assert all(str(stats.get(t,0))==(ref[t] or "0") for t in
                       ("methods","nodes","edges","syntax","diagnostics","methodEdges","parsed"))
            blob=side.read_bytes()
            assert blob.startswith(b"CHECK\t") and blob.splitlines()[-1].startswith(b"END\t2\t")
            dest.write_bytes(gzip.compress(blob,compresslevel=2,mtime=0))
            marker.write_text(sha(dest.read_bytes()))
            print(k,"OK",len(blob),flush=True)
            del blob
    finally:
        worker.close()


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    run(Path(os.environ["PMROOT"]))
