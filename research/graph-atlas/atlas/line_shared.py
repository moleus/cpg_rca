"""Additional score hashes. Absence of a cast reuses the already sealed base and loop scores."""
import gzip
import json
import os

import numpy as np

from .line_predict import (BASES, OUT, SCRATCH, by_key, choice, digest, fingerprint,
                           prod, production_for, rules, saved_rows, sources, transfer, wave)
from whole.body_signal import row_hash


def run():
    os.environ["LINE_CLASSES"] = os.environ["SHARED_CLASSES"]
    original = transfer.indexed(OUT/"audit.csv")
    inputs = transfer.indexed(OUT/"sources.csv")
    marked = choice.read(OUT/"marks.csv")
    pins = by_key(wave+"-census")
    pairs = {}
    for key,r in original.items():
        if r["wave"]!=wave:
            continue
        record = json.loads(gzip.decompress((SCRATCH/(key+".gz")).read_bytes()))
        assert fingerprint(record)==inputs[key]["observed"]
        spec = rules.screen(record)
        assert len(spec[1])==int(r["pairs"])
        if spec[1]:
            pairs[key] = spec[1]
    result = []
    for key,rows in saved_rows(pairs):
        spec = ([],pairs.pop(key))
        assert original[key]["order"]==row_hash(rows)
        ref = inputs[key]
        pin = pins[key]
        assert pin["parent"]==ref["parent"]
        files = sources(pin)
        marks,stats,counts = rules.compiler(spec,files,production_for(wave,prod))
        assert stats["paths"]==len(files)==int(ref["paths"])
        assert stats["visited"]==stats["methods"]==int(ref["declarations"])
        assert stats["order"]==original[key]["method_order"]
        loop = [dict(kind="loop",id=int(r["id"]),production=int(r["production"]))
                for r in marked if r["issue"]==key and r["kind"]=="loop"]
        levels = rules.tiers(rows,marks+loop)
        with np.load(SCRATCH/(key+".npz")) as prior:
            for model in BASES:
                for arm in ("numeric","swapped","combined"):
                    mask = levels[arm]
                    v = rules.promote(prior[model],mask)
                    result.append(dict(wave=wave,issue=key,model=model,arm=arm,promoted=int(mask.sum()),
                        scores=digest(v),ids=" ".join(str(rows[i][1]) for i in np.flatnonzero(mask)),
                        **stats,**{c:counts.get(c,0) for c in rules.FIELDS}))
        print(key,stats["paths"],stats["methods"],len(marks),flush=True)
        for row in result[-6:]:
            row["sites"] = " ".join("/".join(str(m[k]) for k in ("kind","id","line","source_line","detail","flag"))
                                    for m in marks)
    assert not pairs
    if result:
        path = SCRATCH/"shared.json"
        if not path.exists():
            path.write_text(json.dumps(result))
        assert json.loads(path.read_bytes())==result


if __name__=="__main__":
    assert __debug__
    run()
