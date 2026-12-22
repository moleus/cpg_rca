"""Unranked input diagnostics. The scorer cannot load these results."""
import csv
from collections import Counter
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from atlas.ninth import pairs,descriptions,dest,wave,write_csv
from atlas.ninth_graph import observations

DIRECTORY=Path("whole/results/twentieth")
BRACKET=re.compile(r"^\s*(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b\s+\[[^\]]+\]")


def groups(raw,extract):
    accepted,missed=[],[]
    for s in raw.splitlines():
        if list(extract(s)):
            accepted.append(s)
        elif BRACKET.search(s):
            missed.append(s[:2000])
    assert [s[:2000] for s in accepted]==list(extract(raw))
    return accepted,missed


def project(repo):
    from atlas.typed import base, tree, sg, lines
    from atlas.diagnose import anchors,level
    cases=descriptions()
    assert len(cases)==39 and repo in {p["repo"] for p in pairs.values()}
    rows=[]
    os.chdir(base)
    db=sg.store(repo)
    for k,p in pairs.items():
        if p["repo"]!=repo:
            continue
        original,missed=groups(cases[k],lines)
        clipped=[s[:2000] for s in original]
        # The reader uses m[1] and m[4] only. Visit every production entry in the
        # exact pre-graph index and retain only methods with nonempty templates.
        methods={}
        scanned=0
        manifest=tree(p["parent"])
        for path,oid in manifest.items():
            for m in sg.read(db,oid)[1]:
                scanned+=1
                if m[4]:
                    name=path+":"+m[0]
                    assert name not in methods
                    methods[name]=(None,m[1],None,None,m[4])
        view=SimpleNamespace(mm=methods)
        def match(logs):
            return anchors(view,logs,None) if logs else []
        ref=match(clipped)
        assert ref==observations(k,"all")["anchors"]
        sets=[set(match([s])) for s in clipped]
        assert set().union(*sets)==set(ref)
        errors=[i for i,s in enumerate(clipped) if level.search(s[:180]).group() in ("ERROR","FATAL")]
        error=set().union(*(sets[i] for i in errors))
        assert set(match([clipped[i] for i in errors]))==error
        by_text=dict(zip(clipped,sets,strict=True))
        bracket_sets=[set(match([s])) for s in missed]
        bracket=set(match(missed))
        assert bracket==set().union(*bracket_sets)
        assert set(match(clipped+missed))==set(ref)|bracket
        if len(sys.argv)>3:
            export=Path(sys.argv[3])
            assert export.is_absolute()
            export.mkdir(exist_ok=True)
            selected=[set(ref),error,sets[0],sets[-1],bracket|set(ref)]
            with (export/(k+".txt")).open("w") as f:
                for group in selected:
                    print(len(group),file=f)
                    for key in sorted(group):
                        print(key,file=f)
        uncapped=set(match(original))
        assert set(ref)<=uncapped
        rows.append(dict(issue=k,repo=repo,legacy_paths=len(manifest),scanned=scanned,with_templates=len(methods),
                         lines=len(sets),matched=sum(map(bool,sets)),unique=sum(len(s)==1 for s in sets),
                         distinct=len(by_text),distinct_matched=sum(map(bool,by_text.values())),
                         distinct_unique=sum(len(s)==1 for s in by_text.values()),
                         ambiguous=sum(len(s)>1 for s in sets),unmatched=sum(not s for s in sets),
                         methods=len(ref),first=len(sets[0]),last=len(sets[-1]),errors=len(errors),
                         error_matched=sum(bool(sets[i]) for i in errors),error_methods=len(error),
                         bracket_lines=len(missed),bracket_matched=sum(map(bool,bracket_sets)),
                         bracket_unique=sum(len(s)==1 for s in bracket_sets),bracket_methods=len(bracket),
                         added_bracket=len(bracket-set(ref)),added_no_clip=len(uncapped-set(ref))))
    db.close()
    folder=dest/"line-quality"
    folder.mkdir(exist_ok=True)
    write_csv(folder/(repo+".csv"),rows)


def collect():
    records={r["issue"]:r for r in csv.DictReader((DIRECTORY/"quality.csv").open())}
    observations={r["issue"]:r for r in csv.DictReader(open("results/twentieth-observations.csv"))}
    rows=[]
    for p in sorted((dest/"line-quality").glob("*.csv")):
        rows.extend(csv.DictReader(p.open()))
    assert len(rows)==len(records)==39 and {r["issue"] for r in rows}==records.keys()
    for r in rows:
        rec=records[r["issue"]]
        for x,y in (("accepted","lines"),("rejected_level_bracket","bracket_lines")):
            assert rec[x]==r[y]
        assert r["distinct"]==observations[r["issue"]]["distinct_lines"]
        assert int(r["lines"])==sum(int(r[x]) for x in ("unique","ambiguous","unmatched"))
    write_csv(DIRECTORY/"line-quality.csv",rows)
    summary=[]
    for cohort in ("all","multiple","with_error"):
        group=[r for r in rows if cohort=="all" or (int(r["lines"])>=2 if cohort=="multiple" else int(r["errors"])>0)]
        for col in ("first","last","error_methods"):
            projects=Counter()
            for r in group:
                assert int(r[col])<=int(r["methods"])
                projects[r["repo"]]+=int(int(r["methods"])>0 and not int(r[col]))
            a=sum(int(r["methods"])>0 for r in group)
            b=sum(int(r[col])>0 for r in group)
            assert a-b==sum(projects.values())
            omit=[100*(a-b-d)/sum(r["repo"]!=p for r in group) for p,d in projects.items() if len(projects)>1]
            summary.append(dict(group=cohort,remain=col,n=len(group),projects=len(projects),full=a,cut=b,lost=a-b,
                                lost_projects=sum(x>0 for x in projects.values()),
                                loss_pp=100*(a-b)/len(group) if group else "",
                                omit_min_pp=min(omit,default=""),omit_max_pp=max(omit,default="")))
    write_csv(DIRECTORY/"line-cuts.csv",summary)


if __name__=="__main__":
    assert __debug__ and wave=="twentieth"
    if sys.argv[2]=="collect":
        collect()
    else:
        project(sys.argv[2])
