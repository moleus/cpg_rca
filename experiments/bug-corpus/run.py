"""Reproduce ordinary historical defects. Keep driver results separate from product logs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parent


def cmd(args,cwd):
    return subprocess.check_output(args,cwd=cwd,text=True).strip()


def site(root,mode):
    root.mkdir()
    (root/"config.toml").write_text('baseURL = "https://example.org/"\ndisableKinds = ["page","section","taxonomy","term","RSS","sitemap","robotsTXT","404"]\n')
    (root/"layouts").mkdir()
    (root/"content").mkdir()
    (root/"content/p1.md").write_text("")
    template='{{ .RenderString "**Hello**" }}' if mode=="incident" else '<strong>Hello</strong>'
    (root/"layouts/index.html").write_text(template)


def observe(name,binary,mode,scratch):
    if name=="hugo":
        work=scratch/mode
        site(work,mode)
        args=[str(binary)]
    else:
        work=scratch
        args=[str(binary),mode]
    proc=subprocess.run(args,cwd=work,capture_output=True,text=True,check=True)
    if name=="hugo":
        # The CLI may route its logger to stdout. Only its explicit log records
        # enter retrieval. Build summaries and timing tables are preserved separately.
        logs=[s for s in (proc.stdout+"\n"+proc.stderr).splitlines() if re.match(r"^(?:WARN|ERROR|INFO|DEBUG)\b",s)]
        outcome=(work/"public/index.html").read_text().strip()
        good="<strong>Hello</strong>" in outcome and not any("WARN" in l for l in logs)
    elif name=="cast":
        logs=proc.stderr.splitlines()
        outcome=json.loads(proc.stdout)
        good=not outcome["error"] and outcome["value"]==(12 if mode=="normal" else 2**64-1)
    else:
        logs=proc.stderr.splitlines()
        outcome=None
        if name=="zap":
            item=json.loads(logs[0])
            good=item.get("optional")==("parcel" if mode=="normal" else "<nil>")
        else:
            good=bool(logs) and "zone=meadow" not in logs[0]
    return dict(correct=good,emitted_logs=logs,public_result=outcome,stdout=proc.stdout,stderr=proc.stderr)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("repo",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.repo=args.repo.resolve()
    case=json.loads((ROOT/"cases.json").read_text())[args.name]
    head=cmd(["git","rev-parse","HEAD"],args.repo)
    assert head==case["after"] and cmd(["git","rev-parse","HEAD^1"],args.repo)==case["before"]
    args.output.mkdir(parents=True,exist_ok=True)
    results={}
    for version in ["before","after"]:
        cmd(["git","checkout","-q","--detach",case[version]],args.repo)
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            binary=work/"probe"
            source="." if args.name=="hugo" else str(ROOT/"probes"/(args.name+".go"))
            start=time.monotonic()
            subprocess.run(["go","build","-mod=mod","-o",str(binary),source],cwd=args.repo,check=True)
            rows={m:observe(args.name,binary,m,work) for m in ["normal","incident"]}
            results[version]=dict(rows=rows,elapsed_s=round(time.monotonic()-start,3))
    record=dict(name=args.name,case=case,versions=results)
    (args.output/"observed.json").write_text(json.dumps(record,indent=2))
    print("OBSERVED_CASE",json.dumps(record),flush=True)
    assert results["before"]["rows"]["normal"]["correct"] and not results["before"]["rows"]["incident"]["correct"]
    assert all(r["correct"] for r in results["after"]["rows"].values())


if __name__=="__main__":
    main()
