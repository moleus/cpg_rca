"""One intact Java snapshot per fresh process with a configurable heap."""
import hashlib
import os
from pathlib import Path
import sys
from atlas import ninth_graph as engine


def run(key, view):
    assert __debug__ and engine.wave=="twentieth" and view in ("prior","all")
    assert not os.getenv("WHOLE_PLACEBO")
    pins=engine.by_key("twentieth-census")
    assert len(pins)==39 and pins[key]["repo"]=="netbeans"
    classes=Path(os.environ["WHOLE_CLASSES"])
    assert b"VariableCoverage" in (classes/"Whole.class").read_bytes()
    fingerprint=hashlib.sha256()
    for path in [Path(engine.__file__), Path("whole/worker.py"),Path("whole/source.py"),
                 Path("atlas/target_paths.py"),Path("atlas/legacy-production.txt"),*sorted(classes.glob("*.class"))]:
        fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
    # Hold a useful young generation for the many short-lived javac objects.
    if key!="NETBEANS-6401" or view!="prior":
        os.environ["JAVA_TOOL_OPTIONS"]=os.environ.get("JAVA_TOOL_OPTIONS","")+" -XX:NewSize=512m -XX:MaxNewSize=512m"
    worker=engine.Worker(heap=int(os.environ.get("BIG_HEAP","9200")),cpus=3,extra=True,log_info=True)
    try:
        engine.build(worker,pins[key],view,fingerprint.hexdigest())
    finally:
        worker.close()


if __name__=="__main__":
    run(*sys.argv[2:])
