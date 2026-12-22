"""Wave-only adapters. Keep labels and grouping out of the frozen scoring inputs."""
import hashlib
import os
from pathlib import Path
import shutil

ROOT=Path.cwd()
TEMP=Path(os.environ["ST"])
LOCK="e5b99182574a610d54576f635d3d1306e207fe021b003a85b3a4cb679783c070"


def check():
    lock=ROOT/"results/twentieth-lock.sha256"
    assert __debug__ and hashlib.sha256(lock.read_bytes()).hexdigest()==LOCK
    rows=[s.split("  ",1) for s in lock.read_text().splitlines()]
    assert len(rows)==len({name for _,name in rows})==99
    for digest,name in rows:
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name


def adapt():
    check()
    assert TEMP!=ROOT and TEMP.resolve()==TEMP and (TEMP/"whole/results/twentieth").is_dir()
    for p in (ROOT/"whole").glob("*20.*"):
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
    install("intake18_check.py","check20.py",[
        ("from .eighteenth_policy import SEPARATE, RELATED, family",'''from .twentieth_policy import groups
SEPARATE={k for k,v in groups().items() if v=="separate"}
RELATED=set(groups())-SEPARATE
assert len(SEPARATE)==31 and len(RELATED)==12
def family(k):
    return "related" if k.split("-")[0] in RELATED else "separate"'''),
        ("eighteenth","twentieth"),("len(streams)==70","len(streams)==78"),
        ("==119416","==271874"),("len(rows)==35","len(rows)==39"),
        ('clean==(k!="TUSCANY-2498") and not within','clean and not within')])
    install("ninth_gate.pl","ninth_gate.pl",[
        ("eighteenth","twentieth"),("twentieth=>35","twentieth=>39"),
        ("twentieth=>34","twentieth=>39"),("tuscany-sca-2.x","netbeans")])
    install("verify_remote.py","boundaries20.py",[
        ('from .compare import waves','from pathlib import Path\nfrom .ninth import write_csv'),
        ('for p in waves[wave]:','for p in sorted({r["repo"] for r in refs.values()}):'),
        ('len(by_key("mechanism-" + wave))','len(refs) == 39'),
        ('save("boundaries-" + wave, out)','write_csv(Path("whole/results/twentieth/boundaries.csv"),out)')])
    install("body_project.py","body20.py",[
        ('folder / "eligibility.csv"','folder / "root-counts.csv"'),
        ('keys = [r["issue"] for r in cohort if r["primary"] == "1"]','keys = sorted(census)')])
    install("intake18_predict.py","prepare20.py",[
        ('WAVE="eighteenth"','WAVE="twentieth"'),
        ('results/eighteenth-','results/twentieth-'),
        ('70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f',LOCK),
        ('==25','==99'),('sha(Path(path).read_bytes())','sha((Path(os.environ["R"])/path).read_bytes())'),
        ('flags=transfer.indexed(FOLDER/"eligibility.csv")','flags=transfer.indexed(Path("results/twentieth-census.csv"))'),
        ('len(flags)==35','len(flags)==39'),
        ('keys=[k for k,r in flags.items() if r["primary"]=="1"]','keys=sorted(flags)')])
    # Import the exact parent-only source loader without importing atlas.ninth.
    code=(ROOT/"atlas/ninth_graph.py").read_text()
    reader=code[code.index("def sources("):code.index("def observations(")]
    (TEMP/"atlas/sources20.py").write_text("""import hashlib, subprocess, sys
from pathlib import Path
from whole.source import filehash
cache=Path(sys.argv[1])/"twentieth"
"""+reader)
    for name in ("sources20.py","boundaries20.py","ninth_graph.py","ninth.py","sets.py","typed.py","ancestry.py","scenarios.py","slice_inputs.py",
                 "variable_census.py","ninth_gate.pl","check20.py","body20.py","prepare20.py","fifteenth_blobs.py"):
        print(hashlib.sha256((TEMP/"atlas"/name).read_bytes()).hexdigest(),"atlas/"+name)
    print(hashlib.sha256((TEMP/"whole/ninth_replay.py").read_bytes()).hexdigest(),"whole/ninth_replay.py")


if __name__=="__main__":
    adapt()
