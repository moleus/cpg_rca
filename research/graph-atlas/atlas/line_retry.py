"""One separate technical retry for each failed stock parser run, before scoring labels."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .line_predict import (BASES, CACHE, OUT, SCRATCH, apply, by_key, choice, digest, fingerprint,
                           prod, production_for, rules, saved_rows, sources, transfer, wave)
from whole.body_signal import row_hash

SCANNER = "e545981a424914df4ff3a3f9f0e40a06e6c95198bfcc276218059bab25765698"


def run():
    config = Path(os.environ["DIAGNOSTIC_PARSER"])
    patch, = [p for p in config.rglob("*") if p.is_file()]
    assert hashlib.sha256(patch.read_bytes()).hexdigest()==SCANNER
    os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler="+str(config)
    failed = {r["issue"]:r for r in choice.read(OUT/"audit.csv") if r["wave"]==wave and r["error"]}
    if not failed:
        return
    assert wave!="ninth"
    source = by_key(wave+"-census")
    manifest = transfer.indexed(OUT/"sources.csv")
    previous = transfer.indexed(CACHE/wave/"source.csv")
    weights = transfer.models("future")
    snapshots = []
    for key,rows in saved_rows(failed):
        audit = failed.pop(key)
        ref = manifest[key]
        pin = source[key]
        assert row_hash(rows)==audit["order"] and pin["parent"]==ref["parent"]
        record = json.loads(gzip.decompress((SCRATCH/(key+".gz")).read_bytes()))
        assert fingerprint(record)==ref["observed"]
        terms = transfer.body_rank.signal(CACHE/wave,ref,rows,previous[key])
        files = sources(pin)
        for r in rows:
            r[0] = ""
        scores,levels,marks,info = apply(rows,terms,weights,record,files,production_for(wave,prod),None)
        del files
        if not info["error"]:
            assert info["paths"]==int(ref["paths"]) and info["methods"]==int(ref["declarations"])
        with np.load(SCRATCH/(key+".npz")) as prior:
            for model in BASES:
                assert np.array_equal(prior[model],scores[model])
                for arm,mask in levels.items():
                    v = rules.promote(scores[model],mask)
                    snapshots.append(dict(wave=wave,issue=key,scanner_sha256=SCANNER,original=audit["error"],
                        model=model,arm=arm,promoted=int(mask.sum()) if not info["error"] else "",
                        scores=digest(v) if not info["error"] else "",
                        ids=" ".join(str(rows[i][1]) for i in np.flatnonzero(mask)),**info))
        print(key,info["paths"],info["error"] or "ok",len(marks),flush=True)
    assert not failed
    path = SCRATCH/"retry.json"
    if not path.exists():
        path.write_text(json.dumps(snapshots))
    assert json.loads(path.read_bytes())==snapshots


if __name__=="__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        run()
