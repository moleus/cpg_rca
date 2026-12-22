"""Audit observation loss on the report side only. Never read project targets."""
import json
import subprocess
from pathlib import Path
from atlas.ninth import descriptions, wave, write_csv
from atlas.report import by_key
from whole.body_signal import observe


def counts(text):
    raw=b"".join(json.dumps(s).encode()+b"\n" for s in text)
    lines=subprocess.check_output(["perl","whole/quality20.pl"],input=raw).splitlines()
    out=[json.loads(line) for line in lines]
    for q,(logs,headers,frames) in zip(out,observe(text),strict=True):
        assert [q[s] for s in ("accepted","exception_headers","frame_records")]==list(map(len,(logs,headers,frames)))
    return out


if __name__=="__main__":
    assert __debug__ and wave=="twentieth"
    fields=descriptions()
    obs=by_key(wave+"-observations")
    assert fields.keys()==obs.keys() and len(obs)==39
    rows=[]
    for k,q in zip(fields,counts(list(fields.values())),strict=True):
        r=obs[k]
        assert q["accepted"]==int(r["lines"])
        rows.append(dict(issue=k,repo=r["repo"],**dict(sorted(q.items()))))
    write_csv(Path("whole/results/twentieth/quality.csv"),rows)
    for c in sorted(q):
        print(c,sum(r[c] for r in rows),sum(r[c]>0 for r in rows))
