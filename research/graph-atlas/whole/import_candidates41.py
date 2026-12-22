"""Static descriptor and generator evidence for the 14 intake-20 access positions.

Inspect locally without compiling the project or resolving any dependencies.
The repository selection and expected positions are from the prior public counts.
"""
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from build_inputs41 import ROOT,load,record,snapshots,category

SCHEME=re.compile(r'(?m)^\s*(?:option\s+java_package\s*=|namespace\s+java|package|namespace)\s*["\']?([\w.]+)')
DECL=re.compile(r'\b(?:class|interface|enum|trait|object|record|struct|message|union|typealias|defrecord|deftype)\s+(\w+)')
NAME=re.compile(r'''(?:java_outer_classname|(?:[\w:.-]+:)?name)\s*(?:=|:)\s*["']([\w.]+)["']''')
GRADLE=re.compile(r'''["']([\w.-]+):([\w.-]+)(?::[^"'\n]+)?["']''')
MAVEN=re.compile(r'<dependency\b[^>]*>(.*?)</dependency>',re.S)
OUT=ROOT/"slots40-member"
PRIVATE=Path(os.environ["SITES41"])


def inputs(g):
    key=g["issue"]
    with (OUT/"first.csv").open() as f:
        previous=Counter({r["id"]:int(r["n"]) for r in csv.DictReader(f) if r["issue"]==key})
    sites=json.loads((PRIVATE/(key+".json")).read_text())
    assert Counter(s["id"] for s in sites)==previous
    assert all(s["parent"]==g["parent"] and s["repo"]==g["repo"] and s["issue"]==key for s in sites)
    return sites


def active(path,site):
    parent=Path(path).parent
    return parent in Path(site["path"]).parents


def dependencies(path,raw):
    text=raw.decode(errors="replace")
    # Keep original line offsets while blanking XML comments.
    clean=re.sub(r'<!--.*?-->',lambda m:"\n"*m.group().count("\n"),text,flags=re.S)
    if path.endswith("pom.xml"):
        for block in MAVEN.finditer(clean):
            group=re.search(r'<groupId>\s*([^<>\s]+)\s*</groupId>',block.group(1))
            artifact=re.search(r'<artifactId>\s*([^<>\s]+)\s*</artifactId>',block.group(1))
            if group and artifact:
                yield group[1],artifact[1],clean.count("\n",0,block.start(1)+artifact.start())+1
    elif path.endswith((".gradle",".gradle.kts")):
        for i,line in enumerate(text.splitlines(),1):
            if line.lstrip().startswith(("//","*","/*")):continue
            for match in GRADLE.finditer(line):yield match[1],match[2],i
    elif path.endswith(".xml"):
        for i,line in enumerate(clean.splitlines(),1):
            for name in re.findall(r'([\w.-]+)\.jar\b',line):
                yield "",name,i


def potential(data,site):
    qualified=site["qualified"]
    leaf=qualified.rsplit(".",1)[-1]
    names={leaf}
    if qualified.startswith("org.apache.mesos.Protos."):
        names.add("Protos")
    result=Counter()
    for path,(oid,raw) in data.items():
        kind=category(path)
        if kind=="build" and active(path,site):
            result["descriptors"]+=1
        if kind not in ("language","schema","config"):continue
        text=raw.decode(errors="replace")
        found={m[1] for m in DECL.finditer(text)} | {m[1].split(".")[-1] for m in NAME.finditer(text)}
        if names.isdisjoint(found|{Path(path).stem}):continue
        result[kind+"_same_name"]+=1
        packages={m[1] for m in SCHEME.finditer(text)}
        if qualified in text or any(p+"."+leaf==qualified for p in packages):
            result[kind+"_possible"]+=1
    return result


def inspect():
    for g in snapshots():
        data=load(g)
        sites=inputs(g)
        for q in sorted({s["qualified"] for s in sites}):
            s=next(row for row in sites if row["qualified"]==q)
            print(g["issue"],q,sum(t["qualified"]==q for t in sites),dict(potential(data,s)))
            for path,(oid,raw) in data.items():
                if category(path)!="build" or not active(path,s):continue
                for group,name,i in dependencies(path,raw):
                    if (group and q.startswith(group+".")) or any(t.lower() in q.lower() for t in name.split("-") if len(t)>=4):
                        print("candidate",path,i,group,name)


if __name__=="__main__":
    assert __debug__ and sys.argv[1:]==["inspect"] and os.environ["ATLAS_INTAKE"]=="twentieth"
    inspect()
