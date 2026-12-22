"""Count only observation availability, before any rank, mask or edit join."""
from pathlib import Path
from atlas.ninth import descriptions,wave,write_csv
from atlas.report import by_key
from whole.quality20 import counts


def main():
    assert __debug__ and wave=="twentysecond"
    obs=by_key(wave+"-observations")
    fields=descriptions()
    assert fields.keys()==obs.keys() and len(obs)==10
    rows=[]
    for k,q in zip(fields,counts(list(fields.values())),strict=True):
        r=obs[k]
        assert q["accepted"]==int(r["lines"])
        assert q["format_rejected"]==sum(v for name,v in q.items() if name.startswith("rejected_"))
        rows.append(dict(issue=k,repo=r["repo"],**dict(sorted(q.items()))))
    write_csv(Path("whole/results/twentysecond/quality.csv"),rows)
    for c in sorted(q):
        print(c,sum(r[c] for r in rows),sum(r[c]>0 for r in rows))


if __name__=="__main__":
    main()
