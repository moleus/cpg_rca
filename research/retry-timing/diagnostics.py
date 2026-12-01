"""One fixed input across two exporter versions and two choices of input path."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


def execute(command,cwd):
    t=time.perf_counter()
    subprocess.run(command,cwd=cwd,check=True)
    return time.perf_counter()-t


def metadata(dot):
    text=dot.read_text()
    meta=next(line for line in text.splitlines() if '[label="META_DATA"' in line)
    return {"meta":dict(re.findall(r'(VERSION|ROOT|LANGUAGE|OVERLAYS)="([^"]*)"',meta)),
            "files":[m[1] for l in text.splitlines() if '[label="FILE"' in l
                     and (m:=re.search(r'\bNAME="([^"]*)"',l))],
            "bytes":dot.stat().st_size,"sha256":sha256(dot.read_bytes()).hexdigest()}


def prefix(model, seq, index):
    current=set(model.start_states)
    for event in seq[:index]:
        current={t["target_segment_id"] for t in model.transitions if t["source_segment_id"] in current
                 and model.matches(t["template"],model.norm(event))}
    outgoing=[t for t in model.transitions if t["source_segment_id"] in current]
    return {"active":sorted(current),"terminal":bool(current & model.terminal_states),
            "available":sorted({t["template"] for t in outgoing}),
            "matching_call_ids":sorted({str(t["log_call_node_id"]) for t in outgoing
                  if index<len(seq) and model.matches(t["template"],model.norm(seq[index]))})}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream",type=Path)
    parser.add_argument("cli",type=Path)
    parser.add_argument("version")
    parser.add_argument("kind",choices=["file","directory"])
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    up=args.upstream.resolve()
    comp=up/"eval/comparison"
    sys.path.append(str(up))
    from eval.comparison.run import CpgRcaModel,build_cpg_rca,canon,load_fixture
    from src.online.trie_matcher import normalize_text
    exe,traces,oracle,invalid,_=load_fixture(comp/"data/fixture_data")
    qs={c:[canon(v["message"]) for v in rows] for c,rows in traces.items()}
    split={c:e["split"] for c,e in exe.items()}
    qs.update({r["case_id"]:[canon(v) for v in r["events"]] for r in invalid})
    split.update({r["case_id"]:"invalid" for r in invalid})
    old=CpgRcaModel(json.loads((comp/"reports/full/cpg_rca/fsm.json").read_text()),normalize_text)
    with (comp/"reports/full/per_execution.csv").open() as f:
        saved={r["case_id"]:r["decision"]=="accepted" for r in csv.DictReader(f) if r["method"]=="cpg_rca"}
    assert set(saved)==set(qs) and all(old.check(q)[0]==saved[c] for c,q in qs.items())
    args.out.mkdir(exist_ok=True)
    source_file=up/"services/retryservice/retry_service.py"
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        src=work/"source"
        src.mkdir()
        target=src/"retry_service.py"
        target.write_bytes(source_file.read_bytes())
        cli=args.cli.resolve()
        parse=execute([str(cli/"joern-parse"),str(target if args.kind=="file" else src),"--language","PYTHONSRC","--output",str(work/"cpg.bin")],work)
        export=execute([str(cli/"joern-export"),str(work/"cpg.bin"),"--repr","all","--format","dot","--out",str(work/"export")],work)
        dot,=(work/"export").rglob("*.dot")
        build_dir=work/"fsm"
        build_dir.mkdir()
        model,payload,extract,graph=build_cpg_rca(dot,build_dir)
        (args.out/"fresh-fsm.json").write_text(json.dumps(payload,indent=2))
        rows=[]
        for c,q in qs.items():
            accepted,i,reason=model.check(q)
            rows.append({"case":c,"split":split[c],"scenario":exe.get(c,{}).get("scenario"),
                         "old":saved[c],"fresh":accepted,"matched_events":i,"reason":reason})
        (args.out/"decisions.json").write_text(json.dumps(rows,indent=2))
        cell=dict(version=args.version,kind=args.kind,metadata=metadata(dot),nodes=len(graph),edges=graph.number_of_edges(),
                  source_sha256=sha256(target.read_bytes()).hexdigest(),stage_s=[parse,export,extract])
        cell["splits"]={g:{s:sum(r[s] for r in rows if r["split"]==g) for s in ["old","fresh"]} |
                           {"n":sum(r["split"]==g for r in rows)} for g in ["train","test","invalid"]}
        cell["scenarios"]={g:sum(r["fresh"] for r in rows if r["scenario"]==g)
                           for g in sorted({r["scenario"] for r in rows if r["scenario"]})}
        cell["agreed"]=sum(r["old"]==r["fresh"] for r in rows)
        misses=sorted((r for r in rows if r["old"] and not r["fresh"] and r["split"]!="invalid"),
                      key=lambda r:(r["reason"]=="not_terminal_state",r["matched_events"],r["case"]))
        if misses:
            r=misses[0]
            c,i=r["case"],r["matched_events"]
            q=qs[c]
            oracle_row=oracle.get((c,min(i+1,len(q))))
            site=dict(oracle_row or {})
            if "line" in site:
                site["source"]=target.read_text().splitlines()[int(site["line"])-1].strip()
            cell["first_difference"]={"case":c,"events":q,"matched_prefix":q[:i],"first_failed":q[i] if i<len(q) else None,
                                      "reason":r["reason"],"source_site":site,"old_frontier":prefix(old,q,i),
                                      "new_frontier":prefix(model,q,i),"fresh_templates":sorted(model.templates)}
        (args.out/"cell.json").write_text(json.dumps(cell,indent=2))
        print("DIAGNOSTIC_CELL",json.dumps(cell),flush=True)
        print("DECISIONS_MASK",json.dumps({r["case"]:r["fresh"] for r in rows}),flush=True)


if __name__=="__main__":
    main()
