"""Portable report built from anonymous result tables, without source or raw messages."""
import json
from pathlib import Path
from whole.fit_audit import ROOT,table,indexed
from whole.repeats39 import METHODS


def records():
    data={"service":[],"new":[],"past":[]}
    counts={r["case"]:r for r in table(ROOT/"service-quality/stack-counts.csv")}
    for r in table(ROOT/"repeats39/ranks.csv"):
        key=r["case"]
        c=counts[key]
        data["service"].append(dict(id=key.removeprefix("re3ob_"),group=r["mode"],repo=r["target"],
             pre=int(c["before_marked"]),post=int(c["after_marked"]),target=int(c["after_target_marked"]),
             **{a:int(r[a]) for a in METHODS}))
    context=indexed(table(ROOT/"twentieth/context/cases.csv"))
    overlaps=indexed([r for r in table(ROOT/"twentieth/context/overlap.csv")
                      if r["view"]=="both" and r["model"]=="registered"])
    accesses=indexed(table(ROOT/"access-origins/summary.csv"))
    for name in ("fit-transfer20","distant-fit"):
        for r in table(ROOT/name/"paired.csv"):
            key=r["issue"]
            values={a:int(r[a]) for a in ("difficult","structure","flow","all_reports","placebo")}
            row=dict(id=key,repo=r["repo"],**values)
            if name=="fit-transfer20":
                c=context[key]
                assert c["repo"]==r["repo"]==overlaps[key]["repo"]==accesses[key]["repo"]
                row.update({a:int(r[a]) for a in ("registered","distant","type_registered","type_distant","type_placebo")})
                row.update({a:int(c[a]) for a in ("lines","errors","log_root","stack_only_root","log_path",
                            "stack_only_path","both_path","gold")})
                row.update(group=r["scope"],separate=int(r["separate"]),primary=int(r["primary_difficult"]),same=int(overlaps[key]["same"]),
                           extra=int(accesses[key]["receiver_additional"]))
                data["new"].append(row)
            else:
                row.update(registered=int(r["base"]),distant=int(r["remote"]),group=r["group"],
                           family=r["family"],overlap=r["overlap"])
                data["past"].append(row)
    for k,n in (("service",60),("new",39),("past",228)):
        assert len(data[k])==n
    assert sum(r["both_path"] for r in data["new"])==16
    assert sum(r["same"] for r in data["new"])==4
    return data


def main():
    raw=json.dumps(records(),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    template=Path("whole/series39.html.in").read_text()
    assert template.count("@ROWS@")==1
    out=ROOT/"series39.html"
    text=template.replace("@ROWS@",raw)
    if out.exists():
        assert out.read_text()==text
    else:
        out.write_text(text)
    print("verified report",out,len(text))


if __name__=="__main__":
    assert __debug__
    main()
