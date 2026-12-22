"""Wave-only adapters. Keep labels and grouping out of the frozen scoring inputs."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path.cwd()
TEMP=Path(os.environ["ST"])
LOCK="2118187bd73790ea0374a0fc94428b9bb319c8f14f1cc301bc850869bfa73ad4"


def check():
    lock=ROOT/"results/twentysecond-lock.sha256"
    assert __debug__ and hashlib.sha256(lock.read_bytes()).hexdigest()==LOCK
    rows=[s.split("  ",1) for s in lock.read_text().splitlines()]
    assert len(rows)==len({name for _,name in rows})==151
    for digest,name in rows:
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name


def adapt():
    check()
    assert TEMP!=ROOT and TEMP.resolve()==TEMP and (TEMP/"whole/results/twentysecond").is_dir()
    for p in (ROOT/"whole").glob("*22.*"):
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
    install("intake18_check.py","check22.py",[
        ("from .eighteenth_policy import SEPARATE, RELATED, family",'''import csv as project_csv
with open("results/twentysecond-families.csv") as handle:
    coverage={r["prefix"]:r["scope"] for r in project_csv.DictReader(handle)}
SEPARATE={k for k,v in coverage.items() if v=="separate"}
RELATED=set(coverage)-SEPARATE
assert len(SEPARATE)==14 and len(RELATED)==16
def family(k):
    return "related" if k.split("-")[0] in RELATED else "separate"'''),
        ("eighteenth","twentysecond"),("len(streams)==70","len(streams)==20"),
        ("==119416","==5450"),("len(rows)==35","len(rows)==10"),
        ('clean==(k!="TUSCANY-2498") and not within','clean and not within')])
    install("ninth_gate.pl","ninth_gate.pl",[
        ("eighteenth","twentysecond"),("twentysecond=>35","twentysecond=>10"),
        ("twentysecond=>34","twentysecond=>10"),("tuscany-sca-2.x","cxf-xjc-utils")])
    install("verify_remote.py","boundaries22.py",[
        ('== "twentieth"','in ("twentieth", "twentysecond")'),
        ('from .compare import waves','from pathlib import Path\nfrom .ninth import write_csv'),
        ('for p in waves[wave]:','for p in sorted({r["repo"] for r in refs.values()}):'),
        ('from .data import root','from .data import root\nfrom .java_terminators import java_patch'),
        ("""patch = subprocess.check_output(
                    cmd + ["--no-ext-diff", "--unified=0", "--", f],
                    text=True,
                    errors="replace",
                )""",'patch = java_patch(git, r["parent"], r["fix"], f)'),
        ('len(by_key("mechanism-" + wave))','len(refs) == 10'),
        ('save("boundaries-" + wave, out)','write_csv(Path("whole/results/twentysecond/boundaries.csv"),out)')])
    install("body_project.py","body22.py",[
        ('folder / "eligibility.csv"','folder / "root-counts.csv"'),
        ('keys = [r["issue"] for r in cohort if r["primary"] == "1"]','keys = sorted(census)')])
    install("intake18_predict.py","prepare22.py",[
        ('WAVE="eighteenth"','WAVE="twentysecond"'),
        ('results/eighteenth-','results/twentysecond-'),
        ('70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f',LOCK),
        ('==25','==151'),('sha(Path(path).read_bytes())','sha((Path(os.environ["R"])/path).read_bytes())'),
        ('flags=transfer.indexed(FOLDER/"eligibility.csv")','flags=transfer.indexed(Path("results/twentysecond-census.csv"))'),
        ('len(flags)==35','len(flags)==10'),
        ('keys=[k for k,r in flags.items() if r["primary"]=="1"]','keys=sorted(flags)')])
    shutil.copyfile(Path(os.environ["W"])/"reader22/file_graph.pl",TEMP/"atlas/file_graph.pl")
    assert (TEMP/"whole/blind22.py").read_bytes()==subprocess.check_output(["perl","atlas/blind22.pl"])
    code=(ROOT/"atlas/ninth_graph.py").read_text()
    reader=code[code.index("def sources("):code.index("def observations(")]
    (TEMP/"atlas/sources22.py").write_text("""import hashlib, subprocess, sys
from pathlib import Path
from whole.source import filehash
cache=Path(sys.argv[1])/"twentysecond"
"""+reader)
    for name in ("sources22.py","java_terminators.py","symptoms22.py","boundaries22.py","ninth_graph.py","ninth.py","sets.py","edit_owners.py","remote.py","typed.py","ancestry.py","scenarios.py","slice_inputs.py",
                 "variable_census.py","file_graph.pl","ninth_gate.pl","check22.py","body22.py","prepare22.py","fifteenth_blobs.py"):
        print(hashlib.sha256((TEMP/"atlas"/name).read_bytes()).hexdigest(),"atlas/"+name)
    for name in ("ninth_replay.py","constraints42.py","constraints42.json","blind22.py","scope22.py","quality22.py","quality20.py","quality20.pl"):
        print(hashlib.sha256((TEMP/"whole"/name).read_bytes()).hexdigest(),"whole/"+name)


if __name__=="__main__":
    adapt()
