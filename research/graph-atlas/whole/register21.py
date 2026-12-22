"""Wave-only adapters. Keep labels and grouping out of the frozen scoring inputs."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT=Path.cwd()
TEMP=Path(os.environ["ST"])
LOCK="f357051330fd5d4231fcfe5c9aa258c4e9085b119595f8d535e15cbc9f03854a"


def check():
    lock=ROOT/"results/twentyfirst-lock.sha256"
    assert __debug__ and hashlib.sha256(lock.read_bytes()).hexdigest()==LOCK
    rows=[s.split("  ",1) for s in lock.read_text().splitlines()]
    assert len(rows)==len({name for _,name in rows})==126
    for digest,name in rows:
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name


def adapt():
    check()
    assert TEMP!=ROOT and TEMP.resolve()==TEMP and (TEMP/"whole/results/twentyfirst").is_dir()
    for p in (ROOT/"whole").glob("*21.*"):
        if p.suffix in (".py",".pl",".sh"):
            shutil.copyfile(p,TEMP/"whole"/p.name)
    body=TEMP/"whole/results/body"
    body.mkdir(exist_ok=True)
    ref=ROOT/"whole/results/body/future"
    if not (body/"future").exists():
        (body/"future").symlink_to(ref)
    assert (body/"future").samefile(ref)

    def install(original,new,changes):
        t=(ROOT/"atlas"/original).read_text()
        for a,b in changes:
            assert a in t,a
            t=t.replace(a,b)
        (TEMP/"atlas"/new).write_text(t)
    install("intake18_check.py","check21.py",[
        ("from .eighteenth_policy import SEPARATE, RELATED, family",'''import csv as project_csv
with open("results/twentyfirst-families.csv") as handle:
    coverage={r["prefix"]:r["scope"] for r in project_csv.DictReader(handle)}
SEPARATE={k for k,v in coverage.items() if v=="separate"}
RELATED=set(coverage)-SEPARATE
assert len(SEPARATE)==23 and len(RELATED)==37
def family(k):
    return "related" if k.split("-")[0] in RELATED else "separate"'''),
        ("eighteenth","twentyfirst"),("len(streams)==70","len(streams)==356"),
        ("==119416","==184900"),("len(rows)==35","len(rows)==178"),
        ('clean==(k!="TUSCANY-2498") and not within','clean==(k not in ["DOXIA-407","MEJB-50","MINIFI-513","MINVOKER-51","NIFIREG-323"]) and within==(k in ["MRRESOURCES-35","MRRESOURCES-15","NPANDAY-379","NPANDAY-378"])')])
    install("ninth_gate.pl","ninth_gate.pl",[
        ("eighteenth","twentyfirst"),("twentyfirst=>35","twentyfirst=>178"),
        ("twentyfirst=>34","twentyfirst=>173"),("tuscany-sca-2.x","stratos")])
    install("verify_remote.py","boundaries21.py",[
        ('== "twentieth"','in ("twentieth", "twentyfirst")'),
        ('from .compare import waves','from pathlib import Path\nfrom .ninth import write_csv'),
        ('for p in waves[wave]:','for p in sorted({r["repo"] for r in refs.values()}):'),
        ('len(by_key("mechanism-" + wave))','len(refs) == 178'),
        ('save("boundaries-" + wave, out)','write_csv(Path("whole/results/twentyfirst/boundaries.csv"),out)')])
    install("body_project.py","body21.py",[
        ('folder / "eligibility.csv"','folder / "root-counts.csv"'),
        ('keys = [r["issue"] for r in cohort if r["primary"] == "1"]','keys = sorted(census)')])
    install("intake18_predict.py","prepare21.py",[
        ('WAVE="eighteenth"','WAVE="twentyfirst"'),
        ('results/eighteenth-','results/twentyfirst-'),
        ('70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f',LOCK),
        ('==25','==126'),('sha(Path(path).read_bytes())','sha((Path(os.environ["R"])/path).read_bytes())'),
        ('flags=transfer.indexed(FOLDER/"eligibility.csv")','flags=transfer.indexed(Path("results/twentyfirst-census.csv"))'),
        ('len(flags)==35','len(flags)==178'),
        ('keys=[k for k,r in flags.items() if r["primary"]=="1"]','keys=sorted(flags)')])
    with tempfile.TemporaryDirectory(dir=TEMP) as location:
        folder=Path(location)/"reader"
        subprocess.run(["perl","atlas/reader21_cases.pl",str(folder)], check=True)
        shutil.copyfile(folder/"file_graph.pl",TEMP/"atlas/file_graph.pl")
    code=(ROOT/"atlas/ninth_graph.py").read_text()
    reader=code[code.index("def sources("):code.index("def observations(")]
    (TEMP/"atlas/sources21.py").write_text("""import hashlib, subprocess, sys
from pathlib import Path
from whole.source import filehash
cache=Path(sys.argv[1])/"twentyfirst"
"""+reader)
    for name in ("sources21.py","boundaries21.py","ninth_graph.py","ninth.py","sets.py","edit_owners.py","remote.py","typed.py","ancestry.py","scenarios.py","slice_inputs.py",
                 "variable_census.py","file_graph.pl","ninth_gate.pl","check21.py","body21.py","prepare21.py","fifteenth_blobs.py"):
        print(hashlib.sha256((TEMP/"atlas"/name).read_bytes()).hexdigest(),"atlas/"+name)
    print(hashlib.sha256((TEMP/"whole/ninth_replay.py").read_bytes()).hexdigest(),"whole/ninth_replay.py")


if __name__=="__main__":
    adapt()
