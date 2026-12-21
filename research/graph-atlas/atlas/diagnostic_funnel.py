"""Exploratory counts only. No added ranking features, keywords or labels."""
import sys
from pathlib import Path
from .diagnostic_tables import DEFAULT, GROUPS, read, write


def observed():
    from .diagnostic_collect import inputs, fingerprint
    from .diagnostic_rules import NULL, CONFLICT, QUALIFIED, DATABASE, FRAME, screen
    from .ninth import wave

    group = "development" if wave == "sixteenth" else "transfer"
    refs = {r["issue"]:r for r in read(DEFAULT / group / "cases.csv") if r["wave"] == wave}
    records = inputs()
    assert refs.keys() == records.keys()
    for k, obs in records.items():
        ref = refs[k]
        assert fingerprint(obs) == ref["observed"]
        lines = obs["logs"]+obs["headers"]+obs["extra"]
        any_in = lambda regex: int(any(regex.search(s) for s in lines))
        field, clause, dispatch = screen(obs)
        null = any_in(NULL)
        numbered = int(any(FRAME.search(s) for s in obs["frames"]))
        assert bool(field) == bool(null and numbered)
        assert bool(dispatch) == any(CONFLICT.search(s) and QUALIFIED.search(s) for s in lines)
        for t, values in (("field", field),("dispatch", dispatch),("clause", clause)):
            assert int(ref[t+"_screen"]) == bool(values)
        yield dict(wave=wave, issue=k, null=null, null_no_frames=int(null and not obs["frames"]),
                   null_frames_without_position=int(null and obs["frames"] != [] and not numbered),
                   field=int(bool(field)), conflict=any_in(CONFLICT), dispatch=int(bool(dispatch)),
                   database=any_in(DATABASE), clause=int(bool(clause)), numbered=numbered,
                   qualified=any_in(QUALIFIED))


def report(folder):
    totals = []
    for group, waves in GROUPS.items():
        rows = [r for w in waves for r in read(folder/(w+"-counts.csv"))]
        cases = read(DEFAULT / group / "cases.csv")
        keys = lambda data: {(r["wave"],r["issue"]) for r in data}
        assert len(rows) == len(keys(rows)) == len(cases) and keys(cases) == keys(rows)
        totals.append(dict(group=group, n=len(rows), **{
            k:sum(int(r[k]) for r in rows) for k in rows[0] if k not in ("wave","issue")}))
    write(folder/"funnel.csv",totals)


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1] == "report":
        report(Path(sys.argv[2]))
    else:
        rows = list(observed())
        write(Path(sys.argv[2])/(rows[0]["wave"]+"-counts.csv"),rows)
