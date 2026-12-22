"""Install count and scope adapters into an already staged scratch reader."""
import os
from pathlib import Path
import shutil
import hashlib

BASE=Path.cwd()
TEMP=Path(os.environ["ST"])


def adapt():
    assert TEMP!=BASE and TEMP.resolve()==TEMP
    for p in (BASE/"whole").glob("*19.py"):
        shutil.copyfile(p,TEMP/"whole"/p.name)
    body=TEMP/"whole/results/body"
    body.mkdir(exist_ok=True)
    ref=BASE/"whole/results/body/future"
    if not (body/"future").exists():
        (body/"future").symlink_to(ref)
    assert (body/"future").samefile(ref)
    def install(original,new,changes):
        t=(BASE/"atlas"/original).read_text()
        for a,b in changes:
            assert a in t,a
            t=t.replace(a,b)
        (TEMP/"atlas"/new).write_text(t)
    install("intake18_check.py","check19.py",[
        ("from .eighteenth_policy import SEPARATE, RELATED, family",'''from .nineteenth_policy import groups
SEPARATE={k for k,v in groups().items() if v=="separate"}
RELATED=set(groups())-SEPARATE
assert len(SEPARATE)==28 and RELATED=={"APEXMALHAR","BATIK","LUCENE","XBEAN"}
def family(k):
    prefix=k.split("-")[0]
    return "legacy" if prefix=="CAUSEWAY" else "related" if prefix in RELATED else "separate"'''),
        ("eighteenth","nineteenth"),("len(streams)==70","len(streams)==140"),
        ("==119416","==280738"),("len(rows)==35","len(rows)==70"),
        ('clean==(k!="TUSCANY-2498") and not within',
         'clean==(k!="XBEAN-190") and within==(k in {"ARROW-401","ARROW-402"})'),
        ('if r["issue"].split("-")[0]==prefix]', 'if r["issue"].split("-")[0]==prefix and r["family"]!="legacy"]'),
        ('    write_csv(dest/"families.csv",projects)', '''    assert sum(int(x["production_change"]) for x in projects)==65
    subset=[r for r in flags if r["family"]=="legacy"]
    assert len(subset)==5
    projects.append(dict(prefix="CAUSEWAY",repo="causeway",issues="",with_logs="",unique_link_with_logs="",
        chronological="",production_change=5,family="legacy",
        **{name:sum(r[name] for r in subset) for name in ("strict","strict6","clean","primary","unique")},
        outside=sum(r["primary"]*r["outside"] for r in subset),
        prior_hits=sum(r["primary"]*(0<r["initialized"]<=10) for r in subset)))
    write_csv(dest/"families.csv",projects)''')])
    install("recent_stages.pl","recent_stages.pl",[("eighteenth","nineteenth")])
    install("body_project.py","body19.py",[('folder / "eligibility.csv"','folder / "root-counts.csv"'),('keys = [r["issue"] for r in cohort if r["primary"] == "1"]',
                                           'keys = sorted(census)')])
    # Full cases and their processing order are defined by the manifest alone.
    install("intake18_predict.py","predict19.py",[
        ('WAVE="eighteenth"','WAVE="nineteenth"'),
        ('results/eighteenth-','results/nineteenth-'),
        ('70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f',
         'a828ab545b96b3d40e78ca1d19d28f7b0d070c48dcaa6604d25b65701ebd93da'),
        ('==25','==66'),('sha(Path(path).read_bytes())','sha((Path(os.environ["BASE19"])/path).read_bytes())'),
        ('flags=transfer.indexed(FOLDER/"eligibility.csv")','flags=transfer.indexed(Path("results/nineteenth-census.csv"))'),
        ('len(flags)==35','len(flags)==70'),
        ('keys=[k for k,r in flags.items() if r["primary"]=="1"]','keys=sorted(flags)')])
    for name in ("ninth_graph.py","ninth.py","sets.py","typed.py","ancestry.py","scenarios.py",
                 "variable_census.py","ninth_gate.pl","check19.py","body19.py","predict19.py","recent_stages.pl"):
        print(hashlib.sha256((TEMP/"atlas"/name).read_bytes()).hexdigest(),"atlas/"+name)


if __name__=="__main__":
    assert __debug__
    adapt()
