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
OUT=ST/"whole/results/twentysecond"


def link(src,dst):
    if not dst.exists():
        dst.symlink_to(src,target_is_directory=src.is_dir())
    assert dst.samefile(src)


def stage():
    assert ST.is_absolute() and ST!=ROOT and not ST.exists()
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
        if p.name not in ("twentysecond","body"):
            link(p,ST/"whole/results"/p.name)
    for p in (ROOT/"results").iterdir():
        allowed = ("pairs","census","inventory","cohort","families","link","overlap","observations")
        if (not p.name.startswith("twentysecond-") or p.name=="twentysecond-lock.sha256"
                or p.name in {f"twentysecond-{n}.csv" for n in allowed}):
            link(p,ST/"results"/p.name)
    for name in ("research","graph-atlas","previous"):
        link(Path(os.environ["OLDW"])/name,W/name)
    pins=json.loads((ROOT/"twentysecond.json").read_text())
    repos={r["repo"] for r in csv.DictReader((ST/"results/twentysecond-pairs.csv").open())}
    assert len(repos)==7 and repos<={v[0] for v in pins.values()}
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
        p.write_text(p.read_text().replace("eighteenth","twentysecond"))
    replace("atlas/sets.py",'twentysecond = json.loads(Path("twentysecond.json").read_text())',
            'twentysecond = {k:v for k,v in json.loads(Path("twentysecond.json").read_text()).items() if v[0] in '+repr(tuple(sorted(repos)))+'}')
    replace("atlas/ninth.py","(35, 9)","(10, 7)")
    for name in ("typed.py", "remote.py", "edit_owners.py"):
        source=W/"reader22"/name
        shutil.copyfile(source,ST/"atlas"/name)
    typed=(ST/"atlas/typed.py").read_text()
    assert "install(sg.Blobs)" in typed and 'in ("100644", "100755")' in typed
    assert "java_patch(git," in (ST/"atlas/remote.py").read_text()
    assert '"twentysecond"' in (ST/"atlas/edit_owners.py").read_text()
    replace("atlas/ancestry.py",'git("ls-tree", "--name-only", "-rz", row["parent"])','git("ls-tree", "-rz", row["parent"])')
    replace("atlas/ancestry.py",'        if name.endswith(".java") and prod(name):','''        if not name.startswith(("100644 blob ", "100755 blob ")):continue
        name=name.split("\\t",1)[1]
        if name.endswith(".java") and prod(name):''')
    replace("atlas/scenarios.py",'if " blob " in h and test_file.search(p)','if h.split()[0] in ("100644","100755") and " blob " in h and test_file.search(p)')
    # Extend the previously tested ancestry retry only on this exact JDK failure.
    replace("atlas/slice_inputs.py",'and group == "eleventh"','and group in ("eleventh","twentysecond")')
    p=ST/"whole/ninth_replay.py"
    p.write_text(p.read_text().replace("eighteenth","twentysecond").replace('"twentysecond": 35','"twentysecond": 10'))
    print("STAGED",ST)


if __name__=="__main__":
    assert __debug__
    stage()
