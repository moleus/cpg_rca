"""Reproduce the exact structural stream from a saved pre-fix tree, in private scratch."""
import gzip
import hashlib
import json
import sys
from pathlib import Path

from .ninth_graph import Worker, observations, prod, production_for, sources, wave
from .report import by_key
from whole.routes_extract import RESULTS, read, panel, sha


def run(folder):
    assert __debug__ and wave in ("seventeenth","eighteenth")
    keys = sorted(k for k,r in panel().items() if r["wave"]==wave) if wave=="seventeenth" else [
        "FOP-3129","TUSCANY-1939","TUSCANY-2229","ACE-307"]
    folder.mkdir(exist_ok=True,parents=True)
    by_issue = {r["issue"]:r for r in read(RESULTS/wave/"graphs.csv") if r["view"]=="all"}
    pins = by_key(wave+"-census")
    worker = Worker(heap=3072,cpus=2,extra=True,log_info=True)
    try:
        for key in keys:
            path = folder/(key+".gz")
            ref = by_issue[key]
            h = hashlib.sha256()
            roots = observations(key,"all")
            assert sha(json.dumps(roots,sort_keys=True).encode())==ref["roots_sha256"]
            if path.exists():
                with gzip.open(path,"rb") as src:
                    for line in src:
                        if line[:2] in (b"M\t",b"N\t",b"E\t",b"C\t"):
                            h.update(line)
                    assert line==b"D\t"+ref["digest"].encode()+b"\n"
                assert h.hexdigest()==ref["digest"]
            else:
                pending = path.with_suffix(".writing")
                with gzip.open(pending,"wb",compresslevel=1) as out:
                    def collect(line):
                        if line[:2] in (b"M\t",b"N\t",b"E\t",b"C\t"):
                            h.update(line)
                        if line[:2] in (b"M\t",b"N\t",b"E\t",b"C\t",b"R\t",b"Z\t",b"D\t"):
                            out.write(line)
                    stats = worker.run(sources(pins[key]),roots,production_for(wave,prod),collect,dump=True)
                assert h.hexdigest()==stats["digest"]==ref["digest"]
                for c in ("edges","methods","nodes","parsed","logs","frameCalls","extra_rawLines","syntax","diagnostics"):
                    assert stats.get(c,0)==int(ref[c] or 0)
                pending.replace(path)
            print(wave,key,h.hexdigest(),flush=True)
    finally:
        worker.close()


if __name__=="__main__":
    run(Path(sys.argv[2]))
