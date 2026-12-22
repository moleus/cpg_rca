"""Verify the intake 23 history screen. No issue requests, tree walks or source blobs."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess as sp


def read(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src))


def by_key(path):
    rows = read(path)
    out = {r["prefix"]:r for r in rows}
    assert len(rows)==len(out)==18
    return out


def verify_history(directory, pin, stats, roots, links, expected):
    def git(*args):
        return sp.check_output(["git","-C",directory,*args], stderr=sp.PIPE)
    assert not (directory/"info/grafts").exists()
    assert git("rev-parse","--is-bare-repository","--is-shallow-repository")==b"true\nfalse\n"
    assert git("config","remote.origin.partialclonefilter")==b"tree:0\n"
    assert not git("replace","-l").strip()
    assert git("rev-parse","refs/atlas/pins/"+pin).decode().strip()==pin
    total = int(stats["commits"])
    objects = git("cat-file","--batch-all-objects","--unordered","--batch-check=%(objecttype)").splitlines()
    assert Counter(objects)=={b"commit":total}
    history = {}
    for line in git("rev-list","--timestamp","--parents",pin).decode().splitlines():
        t,commit,*parents = line.split()
        assert commit not in history
        history[commit]=(t,parents)
    assert len(history)==total and pin in history
    assert {k for k,(_,p) in history.items() if not p}==roots
    assert all(v in history for _,parents in history.values() for v in parents)
    assert sum(len(p)==1 for _,p in history.values())==int(stats["single"])
    h = sha256()
    previous = 0
    revisions = set()
    for row in links:
        pre,number = row["issue"].rsplit("-",1)
        assert pre==stats["prefix"] and int(number)>previous and row["repo"]==stats["repo"]
        previous = int(number)
        commit = row["fix"]
        assert commit not in revisions
        revisions.add(commit)
        assert history.get(commit)==(row["committed"],[row["parent"]])
        h.update((",".join(row[x] for x in ("issue","repo","parent","fix","committed"))+"\n").encode())
    assert len(revisions)==int(stats["unique"]) and h.hexdigest()==expected
    return set(history)


def emit(path,rows):
    with path.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def limited(source,out):
    # Preserve the measured subset separately. The complete decision stays missing.
    out.mkdir(parents=True,exist_ok=False)
    for name in ("counts","roots"):
        (out/("twentythird-"+name+".csv")).write_bytes((source/(name+".csv")).read_bytes())
    for name,filename in (("membership","members21.csv"),("screen","screen21.csv")):
        data=read(source/filename)
        for r in data:
            for field in (("earlier",) if name=="membership" else ("earlier","knownName","knownRoots","eligible")):
                r[field+"_through21"]=r[field]
                r[field]=""
            r.update(checked_pairs=5249,pending_pairs=10,status="pending_prior_metadata")
        emit(out/("twentythird-"+name+".csv"),data)


def verify(folder,private=None):
    pins=by_key(Path("results/github59.csv"))
    heads=json.loads(Path("twentythird.json").read_text())
    stats,members,screen=(by_key(folder/("twentythird-"+a+".csv"))
                          for a in ("counts","membership","screen"))
    assert pins.keys()==heads.keys()==stats.keys()==members.keys()==screen.keys()
    roots=defaultdict(set)
    for r in read(folder/"twentythird-roots.csv"):
        k=r["prefix"]
        assert r["wave"]=="twentythird" and [r["repo"],r["pin"]]==heads[k]
        assert r["root"] not in roots[k]
        roots[k].add(r["root"])
    assert roots.keys()==pins.keys()
    seen=Counter(x for group in roots.values() for x in group)
    partial="checked_pairs" in next(iter(screen.values()))
    if partial:
        prior=read(Path("results/twentyfirst-roots.csv"))
        old={r["root"] for r in prior}
        known={r["repo"].lower() for r in prior}
    links=defaultdict(list)
    if private:
        assert os.environ["GIT_NO_LAZY_FETCH"]==os.environ["GIT_NO_REPLACE_OBJECTS"]=="1"
        for row in read(private[0]):
            links[row["repo"]].append(row)
        assert links.keys()<={v[0] for v in heads.values()}
    totals=Counter()
    commits=set()
    for k,p in pins.items():
        repo,head=heads[k]
        c,m,s=stats[k],members[k],screen[k]
        assert p["revision"]==head and all(row["repo"]==repo for row in (p,c,m,s))
        assert m["commits"]==s["commits"]==c["commits"] and s["unique"]==c["unique"]
        assert int(s["roots"])==len(roots[k]) and int(s["sharedRoots"])==sum(seen[v]>1 for v in roots[k])
        assert all(m[x]==s[x] for x in ("earlier","peer","archive"))
        assert int(c["commits"])>=int(c["single"])+len(roots[k])
        assert int(c["single"])>=int(c["mentions"])>=sum(int(c[f]) for f in ("ambiguous","excluded","unique"))
        if partial:
            assert all(r["checked_pairs"]=="5249" and r["pending_pairs"]=="10" and
                       r["status"]=="pending_prior_metadata" for r in (m,s))
            assert m["earlier_through21"]==s["earlier_through21"]
            assert all(not s[f] for f in ("earlier","knownName","knownRoots","eligible"))
            assert int(s["knownRoots_through21"])==len(old & roots[k])
            assert int(s["knownName_through21"])==int(bool({repo,p["alias"]} & known))
        suffix="_through21" if partial else ""
        overlaps=[int(s[f+suffix]) for f in ("earlier","knownName","knownRoots")]
        overlaps.extend(int(s[f]) for f in ("sharedRoots","peer","archive"))
        assert int(s["eligible"+suffix])==int(not any(overlaps))
        assert len(bytes.fromhex(s["sha256"]))==32
        if private:
            ids=verify_history(private[1]/(repo+".git"),head,c,roots[k],links[repo],s["sha256"])
            if int(s["sharedRoots"])==0:
                assert not ids.intersection(commits)
            commits.update(ids)
        totals.update({x:int(v) for x,v in c.items() if x not in ("prefix","repo")})
    print("repositories",len(heads),"roots",sum(seen.values()),"prior",5249 if partial else 5259)
    print(dict(totals))
    if private:
        print("verified unique commits",len(commits),"verified links",sum(map(len,links.values())))


if __name__=="__main__":
    assert __debug__
    ap=argparse.ArgumentParser()
    ap.add_argument("--folder",type=Path,default=Path("results"))
    ap.add_argument("--limited",type=Path,help="write an explicitly incomplete report using the through-21 check")
    ap.add_argument("--private",type=Path,nargs=2,metavar=("LINKS","MIRRORS"))
    args=ap.parse_args()
    if args.limited:
        limited(args.limited,args.folder)
    verify(args.folder,args.private)
