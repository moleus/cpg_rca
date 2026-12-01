"""Fresh model generation subprocesses on the pinned RetryService fixture."""
import argparse
import csv
import json
from pathlib import Path
import pickle
import platform
import subprocess
import sys
import tempfile
import time


def timed(command, cwd):
    start=time.perf_counter()
    p=subprocess.run(command,cwd=cwd,check=True)
    return time.perf_counter()-start


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method",choices=["prins","cpg","joern"])
    parser.add_argument("upstream",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--joern",type=Path)
    args=parser.parse_args()
    up=args.upstream.resolve()
    comp=up/"eval/comparison"
    if args.method=="prins":
        sys.path.insert(0,str(comp/"baselines/PRINS/PRINS"))
    sys.path.append(str(up))
    from eval.comparison.run import PrinsModel, load_fixture, canon
    _,traces,_,invalid,_=load_fixture(comp/"data/fixture_data")
    qs={c:[canon(v["message"]) for v in rows] for c,rows in traces.items()}
    qs.update({r["case_id"]:[canon(v) for v in r["events"]] for r in invalid})
    name="PRINS" if args.method=="prins" else "cpg_rca"
    with (comp/"reports/full/per_execution.csv").open() as f:
        truth={r["case_id"]:r["decision"]=="accepted" for r in csv.DictReader(f) if r["method"]==name}
    assert qs.keys()==truth.keys() and len(qs)==86
    if args.method in {"cpg","joern"}:
        from eval.comparison.run import build_cpg_rca
    rows=[]
    for i in range(3 if args.method=="prins" else 2):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            if args.method=="prins":
                model_file=work/"trained.pkl"
                elapsed=timed([sys.executable,str(comp/"prins_train.py"),str(comp/"data/fixture_data"),
                               str(work/"work"),str(model_file),"2","1","300"],up)
                # Only this just-created process output is opened; original published pickle is never read.
                with model_file.open("rb") as f:
                    produced=pickle.load(f)
                m=PrinsModel(produced["dfa"],produced["vocab"])
                stage=json.loads(Path(str(model_file)+".meta.json").read_text())["build_time_s"]
                sample={"full_subprocess_s":elapsed,"native_training_s":stage}
            elif args.method=="cpg":
                m,payload,elapsed,g=build_cpg_rca(up/"services/retryservice/export.dot",work)
                sample={"shipped_dot_to_fsm_s":elapsed,"nodes":len(g),"edges":g.number_of_edges()}
            else:
                source=work/"source"
                source.mkdir()
                (source/"retry_service.py").write_bytes((up/"services/retryservice/retry_service.py").read_bytes())
                binary=work/"cpg.bin"
                parse=timed([str(args.joern.resolve()/"joern-parse"),str(source),"--language","PYTHONSRC","--output",str(binary)],work)
                dest=work/"export"
                export=timed([str(args.joern.resolve()/"joern-export"),str(binary),"--repr","all","--format","dot","--out",str(dest)],work)
                dots=list(dest.rglob("*.dot"))
                assert len(dots)==1
                sample={"source_to_cpg_s":parse,"cpg_to_dot_s":export,"cpg_bytes":binary.stat().st_size,"dot_bytes":dots[0].stat().st_size}
                extracted=work/"fsm"
                extracted.mkdir()
                try:
                    m,payload,elapsed,g=build_cpg_rca(dots[0],extracted)
                    decisions={c:m.check(v)[0] for c,v in qs.items()}
                    sample.update(fresh_dot_to_fsm_s=elapsed,nodes=len(g),edges=g.number_of_edges(),
                                  agreed=sum(decisions[c]==truth[c] for c in qs),accepted=sum(decisions.values()))
                except (ValueError,RuntimeError,KeyError,IndexError,StopIteration) as error:
                    sample["extraction_error"]=f"{type(error).__name__}: {error}"
                rows.append(sample)
                print("STAGE_SAMPLE",json.dumps(sample),flush=True)
                continue
            decisions={c:m.check(v)[0] for c,v in qs.items()}
            sample["agreed"]=sum(decisions[c]==truth[c] for c in qs)
            assert sample["agreed"]==86,(sample,decisions)
            rows.append(sample)
            print("STAGE_SAMPLE",json.dumps(sample),flush=True)
    results=dict(method=args.method,python=platform.python_version(),platform=platform.platform(),samples=rows)
    args.out.write_text(json.dumps(results,indent=2))
    print("STAGE_RESULT",json.dumps(results),flush=True)


if __name__=="__main__":
    main()
