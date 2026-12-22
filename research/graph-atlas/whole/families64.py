"""Offline name/alias check after the full revision screen. Outputs no prior keys."""
import json, re
from collections import defaultdict
from pathlib import Path
from whole.fit_audit import table, save

OUT=Path("results")
def names(s):
    s=re.sub(r"^(apache-|incubator-)","",s.lower())
    return re.sub("[^a-z0-9]","",s)


def rows():
    pins=table(OUT/"github59.csv")
    full={r["repo"]:r for r in table(OUT/"twentythird-screen-full.csv")}
    assert len(full)==len(pins)==len(set(r["repo_id"] for r in pins))==18
    assert {r["prefix"] for r in full.values()}==set(json.loads(Path("twentythird.json").read_text()))
    roots=table(OUT/"twentysecond-roots.csv")
    previous={names(r["repo"]) for r in roots}
    keys={names(r["prefix"]) for r in roots}
    for w in ("nineteenth","twentieth","twentyfirst"):
        for r in table(OUT/f"{w}-keys.csv"):
            keys.update(names(s) for s in r["keys"].split())
    families=defaultdict(set)
    for p in pins:
        for alias in (p["alias"],p["repo"]):
            families[names(alias)].add(p["repo"])
    for p in pins:
        repo=p["repo"]
        ident={names(repo),names(p["alias"])}
        others=set.union(*(families[n] for n in ident))-{repo}
        old=sum(x in previous for x in ident)
        historical=sum(x in keys for x in ident)
        passed=int(full[repo]["eligible"])
        yield dict(repo=repo,archived=p["archived"],alias_changed=int(p["alias"]!=repo),
                   history_pass=passed,other_project_names=len(others),
                   prior_names=old,prior_keys=historical,
                   sample=int(passed and not (others or old or historical)))


if __name__=="__main__":
    assert __debug__
    data=list(rows())
    save(OUT/"twentythird-families64.csv",data)
    print("history",sum(r["history_pass"] for r in data),"sample",sum(r["sample"] for r in data))
