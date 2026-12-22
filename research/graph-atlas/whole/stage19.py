"""Install the registered readers in scratch. No writes to the original readers or data."""
from pathlib import Path
import csv
import json
import os
import shutil
import sys

ROOT=Path.cwd()
ST=Path(os.environ["ST"])
W=Path(os.environ["W"])
OUT=ST/"whole/results/nineteenth"


def link(src,dst):
    if not dst.exists():
        dst.symlink_to(src,target_is_directory=src.is_dir())
    assert dst.samefile(src)


def stage():
    assert ST.is_absolute() and ST!=ROOT
    for d in (ST/"atlas",ST/"whole",ST/"results",OUT):
        d.mkdir(exist_ok=True,parents=True)
    for folder in ("whole","atlas"):
        for p in (ROOT/folder).iterdir():
            if p.is_file() and p.suffix in (".py",".pm",".pl",".java",".txt",".json"):
                shutil.copyfile(p,ST/folder/p.name)
    link(ROOT/"runtime",ST/"runtime")
    for p in ROOT.glob("*.json"):
        link(p,ST/p.name)
    for p in (ROOT/"whole/results").iterdir():
        if p.name not in ("nineteenth","body"):
            link(p,ST/"whole/results"/p.name)
    merged=set()
    for name in ("pairs","census","overlap","observations","opaque"):
        fname="nineteenth-"+name+".csv"
        a=(ROOT/"results"/fname).read_bytes()
        b=(ROOT/"results"/("nineteenth-legacy-"+name+".csv")).read_bytes()
        assert a.splitlines()[0]==b.splitlines()[0] and a.endswith(b"\n")
        (ST/"results"/fname).write_bytes(a+b.split(b"\n",1)[1])
        merged.add(fname)
    for p in (ROOT/"results").iterdir():
        if p.name not in merged:
            link(p,ST/"results"/p.name)
    for name in ("research","graph-atlas","previous"):
        link(Path(os.environ["OLDW"])/name,W/name)
    pins=json.loads((ROOT/"nineteenth.json").read_text())
    repos={r["repo"] for r in csv.DictReader((ST/"results/nineteenth-pairs.csv").open())}
    assert len(repos)==16 and {pins[k][0] for k in os.environ["PREF"].split()}==repos
    for sub in "receivers remote slices producer carriers gaps handoff scenarios valueflow".split():
        (W/sub).mkdir(exist_ok=True)
        for src in (Path(os.environ["OLDW"])/sub).iterdir():
            if src.is_dir() and src.name not in repos:
                link(src,W/sub/src.name)
    def replace(name,old,new,n=1):
        p=ST/name
        text=p.read_text()
        assert text.count(old)==n,(name,old,text.count(old))
        p.write_text(text.replace(old,new))
    for filename in ("sets.py","ninth.py","variable_census.py","fifteenth_blobs.py"):
        p=ST/"atlas"/filename
        p.write_text(p.read_text().replace("eighteenth","nineteenth"))
    replace("atlas/sets.py",'nineteenth = json.loads(Path("nineteenth.json").read_text())',
            'nineteenth = {k:v for k,v in json.loads(Path("nineteenth.json").read_text()).items() if v[0] in '+repr(tuple(sorted(repos)))+'}')
    replace("atlas/ninth.py","(35, 9)","(70, 16)")
    replace("atlas/ninth_graph.py","        name = path.decode()",'''        if mode==b"120000":
            assert r["repo"]=="trafodion" and path.endswith(b"/TrafConfiguration.java")
            continue
        name = path.decode()''')
    replace("atlas/fifteenth_blobs.py","                mode, kind, oid = meta.split()",'''                mode, kind, oid = meta.split()
                if mode=="120000":
                    assert repo=="trafodion" and path.endswith("/TrafConfiguration.java")
                    continue''')
    replace("atlas/typed.py",'if prod(p) and h.split()[1] == "blob"','if prod(p) and h.split()[1] == "blob" and h.split()[0] in ("100644","100755")')
    replace("atlas/ancestry.py",'git("ls-tree", "--name-only", "-rz", row["parent"])','git("ls-tree", "-rz", row["parent"])')
    replace("atlas/ancestry.py",'        if name.endswith(".java") and prod(name):','''        if not name.startswith(("100644 blob ", "100755 blob ")):continue
        name=name.split("\\t",1)[1]
        if name.endswith(".java") and prod(name):''')
    replace("atlas/scenarios.py",'if " blob " in h and test_file.search(p)','if h.split()[0] in ("100644","100755") and " blob " in h and test_file.search(p)')
    p=ST/"whole/ninth_replay.py"
    p.write_text(p.read_text().replace("eighteenth","nineteenth").replace('"nineteenth": 35','"nineteenth": 70'))
    p=ST/"atlas/ninth_gate.pl"
    p.write_text(p.read_text().replace("eighteenth","nineteenth").replace("nineteenth=>35","nineteenth=>70").replace("nineteenth=>34","nineteenth=>69").replace("tuscany-sca-2.x","trafodion"))
    print("STAGED",ST)


if __name__=="__main__":
    assert __debug__
    stage()
