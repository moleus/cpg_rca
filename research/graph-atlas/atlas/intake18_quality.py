"""Secondary paired evidence-loss study for all linked reports in intake 18."""
import csv
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

from .fifteenth_quality import aggregate
from .fourteenth_observations import project as counts
from .fresh import build
from .ninth import descriptions, dest, expected, pairs, repos, save_json, wave, write_csv
from .seventeenth_recognition import LIMITS, compare
from .seventeenth_stress import ENDPOINTS, build as rebuild, calls
from .sixteenth_excerpt import VIEWS
from .sixteenth_loss import index, ledger, summarize

ROOT = Path("whole/results/eighteenth")


def clip(repo):
    from .diagnose import anchors, frame, frames
    from .typed import base, sg, tree
    assert repo in repos
    fields = descriptions()
    os.chdir(base)
    graph = sg.Net(repo)
    records = []
    for key,pair in pairs.items():
        if pair["repo"] != repo:
            continue
        graph.update(tree(pair["parent"]))
        saved = json.loads(gzip.decompress((dest / "roots" / (key+".gz")).read_bytes()))
        text = fields[key]
        logs = list(build.lines(text))
        trace = [m[0] for m in frame.finditer(text)]
        assert logs and anchors(graph,logs,None)==saved["anchors"] and frames(graph,text)==saved["stack"]
        baseline = set(saved["anchors"])
        for n in LIMITS:
            result = compare(logs,n,lambda lines: set(anchors(graph,lines,None)),baseline)
            records.append(dict(issue=key,repo=repo,**result))
        clipped = [x[:128] for x in logs if list(build.lines(x[:128]))]
        for view,lines,count in (("first",logs[:1],1),("short",clipped,5),
                                 ("no_stack",logs,0),("no_log",[],len(trace))):
            starts = dict(anchors=anchors(graph,lines,None),stack=frames(graph,"\n".join(trace[:count])),
                          lines=saved["lines"])
            assert set(starts["stack"])<=set(saved["stack"])
            if view=="no_log":
                assert not starts["anchors"] and starts["stack"]==saved["stack"]
            if view=="no_stack":
                assert not starts["stack"] and starts["anchors"]==saved["anchors"]
            save_json(dest / "excerpt" / view / (key+".gz"),starts)
    write_csv(dest / ("cuts-"+repo+".csv"),records)


def observations():
    rows, cuts = [], []
    for repo in repos:
        for mode,tag,out in (("counts","obs",rows),("clip","cuts",cuts)):
            subprocess.run([sys.executable,"-Bm","atlas.intake18_quality",sys.argv[1],repo,mode],check=True)
            with (dest / (tag+"-"+repo+".csv")).open() as f:
                out.extend(csv.DictReader(f))
    obs = {r["issue"]:r for r in rows}
    starts = index("root-counts.csv",ROOT,expected)
    original = index("eighteenth-observations.csv",Path("results"),expected)
    assert len(rows)==len(obs)==expected and obs.keys()==starts.keys()==original.keys()==pairs.keys()
    for k,r in obs.items():
        assert r["recognized"]==original[k]["lines"]
        assert [r["anchors"],r["stack"],r["raw_positions"]]==[starts[k][c] for c in ("logger","stack","frames")]
    assert len(cuts)==expected*len(LIMITS)
    assert {(r["issue"],int(r["limit"])) for r in cuts}=={(k,n) for k in obs for n in LIMITS}
    for r in cuts:
        x = obs[r["issue"]]
        assert r["lines"]==x["recognized"] and r["baseline"]==x["anchors"]
        for suffix in ("","_lost","_new"):
            assert r["prefix"+suffix]==x["limit"+r["limit"]+suffix]
    write_csv(ROOT/"observations.csv",rows)
    write_csv(ROOT/"recognition.csv",cuts)
    aggregate()


def measure(scratch,out):
    audit = index("all-audit.csv",ROOT,expected)
    rows = []
    for r in ledger(scratch,ROOT,expected):
        k,view = r["issue"],r["projection"]
        if r["view"]=="all":
            cache = {}
            with gzip.open(dest/"prior"/(k+"-targets.tsv.gz"),"rt") as f:
                targets = {v["method"] for v in csv.DictReader(f,delimiter="\t")}
            assert len(targets)==int(audit[k]["gold"])
        if view not in cache:
            folder = dest/"graphs-all" if view=="all" else scratch/view
            cache[view] = calls(folder/(k+".all.tsv.gz"),r["stream"],targets)
        now,base = cache[view],cache["all"]
        assert now.keys()==base.keys() and len(now)==int(audit[k]["declared_targets"])
        positive = {m for m in now if now[m]>0}
        assert len(positive)==r["bothcall_targets"]
        zero = sum(v==0 for v in now.values())
        rows.append(dict(**r,call_zero=zero,call_inclusive=zero+len(positive),
                         from_zero=sum(base[m]==0 for m in positive),
                         from_absent=sum(base[m]<0 for m in positive)))
    assert len(rows)==expected*(1+len(VIEWS))
    projects = sorted({r["repo"] for r in rows})
    assert len(projects)==9
    stats = list(summarize(rows,projects,ENDPOINTS))
    assert len(stats)==(1+len(projects))*len(VIEWS)*len(ENDPOINTS)
    out.mkdir(exist_ok=True,parents=True)
    write_csv(out/"cases.csv",rows)
    write_csv(out/"paired.csv",stats)


if __name__=="__main__":
    assert __debug__ and wave=="eighteenth" and expected==35 and len(repos)==9
    mode = sys.argv[3] if sys.argv[2] in repos else sys.argv[2]
    if mode=="observations":
        observations()
    elif mode in ("clip","counts"):
        assert sys.argv[2] in repos
        (clip if mode=="clip" else counts)(sys.argv[2])
    else:
        scratch = Path(sys.argv[3]).resolve()
        assert not scratch.is_relative_to(dest)
        if mode=="build":
            rebuild(scratch)
        else:
            assert mode=="measure"
            measure(scratch,Path(sys.argv[4]))
