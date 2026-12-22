"""Join the two Maven source graphs to their host through their pinned Git links."""
import csv
import hashlib
import os
from pathlib import Path
from atlas import ninth_graph as engine
from atlas.ninth import write_csv
from whole.checkpoint21 import OUT, audit


def main():
    assert __debug__ and engine.wave == "twentyfirst" and os.getenv("WHOLE_PLACEBO") != "1"
    classes = Path(os.getenv("WHOLE_CLASSES", Path(os.environ["RUN"]) / "classes"))
    assert (classes / "VariableCoverage.class").is_file()
    fingerprint = hashlib.sha256()
    for path in [Path(__file__), Path(engine.__file__), Path("whole/worker.py"),
                 Path("whole/source.py"), Path("atlas/target_paths.py"),
                 Path("atlas/legacy-production.txt"), *sorted(classes.glob("*.class"))]:
        fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
    with open("results/twentyfirst-modules.csv") as f:
        links = list(csv.DictReader(f))
    assert {m["path"] for m in links} == {"maven/maven3", "maven/maven4"}
    host = engine.by_key(engine.wave + "-census")
    engine.cache = engine.cache / "nested"
    out = []
    for m in links:
        assert m["repo"] == "maven" and host[m["issue"]]["parent"] == m["host"]
        pin = dict(m, issue=m["parent"])
        worker = engine.Worker(heap=3072, cpus=1, extra=True, log_info=True)
        try:
            stats = engine.build(worker, pin, "source", fingerprint.hexdigest())
        finally:
            worker.close()
        check = audit(pin, "source")
        assert check["complete"] and stats["parsed"] == int(m["regular_java"])
        assert stats["anchors"] == stats["stack"] == stats["lines"] == 0
        row = dict(check, issue=m["issue"], host=m["host"], path=m["path"])
        for field in ("varSyntax", "decl_local", "decl_parameter", "decl_instance", "decl_static"):
            row[field] = stats.get(field, 0)
        out.append(row)
    assert len(out) == 2 and sum(int(r["paths"]) for r in out) == 2029
    write_csv(OUT / "modules.csv", out)


if __name__ == "__main__":
    main()
