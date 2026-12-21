"""Reproduce the existing graph using Whole's dump flag. Save only to private scratch."""
import gzip
import hashlib

from .line_inputs import ROOT, SCRATCH, choice, keys, wave
from .ninth_graph import Worker, by_key, observations, prod, production_for, sources


def run():
    assert __debug__ and wave == "seventeenth"
    folder = SCRATCH / "dumps"
    folder.mkdir(exist_ok=True)
    pins = by_key(wave + "-census")
    graphs = {r["issue"]: r for r in choice.read(ROOT / wave / "graphs.csv") if r["view"] == "all"}
    worker = Worker(heap=3072, cpus=2, extra=True, log_info=True)
    try:
        for k in sorted(keys()):
            path = folder / (k + ".gz")
            if path.exists():
                continue
            pending = path.with_suffix(".writing")
            digest = hashlib.sha256()
            with gzip.open(pending, "wb", compresslevel=1) as stream:
                def save(line):
                    if line[:2] in (b"M\t", b"N\t", b"E\t", b"C\t"):
                        digest.update(line)
                    if line[:2] in (b"M\t", b"N\t", b"E\t", b"C\t", b"R\t", b"Z\t", b"D\t"):
                        stream.write(line)
                stats = worker.run(sources(pins[k]), observations(k, "all"),
                                   production_for(wave, prod), save, dump=True)
            assert digest.hexdigest() == stats["digest"] == graphs[k]["digest"]
            for field in ("nodes", "edges", "parsed", "methods", "frameCalls", "extra_rawLines"):
                assert stats.get(field, 0) == int(graphs[k][field] or 0)
            pending.replace(path)
            print(k, stats["nodes"], stats["edges"], flush=True)
    finally:
        worker.close()


if __name__ == "__main__":
    run()
