"""Restrict the prediction loop to frozen inputs, pre-fix git reads and the exact compiler."""
import os
import sys
from pathlib import Path

from .ninth_graph import cache
from .seventeenth_predict import FOLDER, LOCK, WAVE, check_lock, collect, receipt_files, transfer


def run():
    check_lock()
    body = Path(os.environ["BODY_CACHE"])
    src = body / WAVE / "source.csv"
    keys = set(transfer.indexed(src))
    census = Path("results/seventeenth-census.csv")
    pins = transfer.indexed(census)
    commands = set()
    for k in keys:
        pin = pins[k]
        git = ("git","-C",str(cache/(pin["repo"]+".git")))
        commands.update({
            git+("rev-parse",pin["parent"]+"^{tree}"),
            git+("ls-tree","-rz","--full-tree",pin["tree"]),
            git+("cat-file","--batch"),
        })
    cp = os.pathsep.join([str(Path(os.environ["DIAGNOSTIC_CLASSES"])),os.environ["WHOLE_CLASSES"]])
    compiler = ("java","-Xmx"+os.environ.get("DIAGNOSTIC_HEAP","6500m"),
                "-Xss4m","-XX:ActiveProcessorCount=3","-XX:+UseParallelGC","-cp",cp,"DiagnosticRules")
    commands.add(compiler)
    allowed = {src,census,FOLDER/"methods.tsv.xz",body/(WAVE+"-observed.gz"),LOCK,
               *(body/WAVE/(k+".npz") for k in keys),
               *(Path(line.split("  ",1)[1]) for line in LOCK.read_text().splitlines())}
    allowed = {p.resolve() for p in allowed}
    opened, calls = set(), []
    collecting = True

    def audit(event, args):
        if not collecting:
            return
        if event == "open" and isinstance(args[0],(str,bytes)):
            p = Path(os.fsdecode(args[0])).resolve()
            if p in allowed:
                opened.add(p)
            elif p.suffix in {".csv",".gz",".xz",".npz",".tsv",".json",".db",".zst",".zip",".sha256"}:
                raise RuntimeError(f"Unregistered data input {p}")
        if event == "subprocess.Popen":
            command = tuple(map(os.fsdecode,args[1]))
            if command not in commands:
                raise RuntimeError("Unexpected subprocess")
            calls.append(command)

    sys.addaudithook(audit)
    data,_ = collect()
    collecting = False
    assert opened == allowed
    assert calls.count(compiler) == sum(r["trigger"] for r in data["compiler"])
    receipt_files(data)
    print("verified",len(opened),"inputs",len(data["predictions"]),"vectors",calls.count(compiler),"compiler passes")


if __name__ == "__main__":
    run()
