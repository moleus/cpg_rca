"""Insert exclusive wall/CPU timers into a disposable copy of the real CLI."""
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time

# Each prefix must match exactly one line. The first matching instruction
# starts the new stage. Constructors and per-entry calls use the same bucket.
MARKS = [
    ("summaries = process_services_dir(", "other"),
    ("dot_text = dot_path.read_text(", "read"),
    ("graphs = parse_graphs(", "parse"),
    ("if not graphs:", "networkx"),
    ("templates, _root = build_log_trie(", "trie"),
    ("trie_json_path =", "trie_json"),
    ("index = build_entrypoint_artifacts(", "other"),
    ("detector = EntrypointDetector(", "detect"),
    ("flow_analyzer = EntrypointFlow(", "flow"),
    ("fsm_extractor = LogFlowExtractor(", "fsm"),
    ("index: list[dict] =", "other"),
    ("flow_result = flow_analyzer.build(", "flow"),
    ("fsm = fsm_extractor.extract(", "fsm"),
    ("flow_path = output_dir /", "flow_json"),
    ("fsm_path.write_text(", "fsm_json"),
    ("semantic_image_path = None", "other"),
    ('(output_dir / "index.json").write_text(', "index_json"),
    ("return index", "other"),
    ('(output_dir / "summary.json").write_text(', "summary_json"),
    ('logger.info(\n        "Сервис %s готов', "other"),
    ('(output_root / "services_index.json").write_text(', "services_json"),
    ("return summaries", "other"),
]


def instrument(src):
    dest = Path(src + "-probe")
    shutil.copytree(src, dest)
    shutil.copy(__file__, dest / "probe.py")
    path = dest / "builder.py"
    source = path.read_text()
    for prefix, stage in MARKS:
        assert source.count(prefix) == 1, prefix
        idx = source.index(prefix)
        indent = source[source.rindex("\n", 0, idx) + 1:idx]
        assert not indent.strip()
        source = source[:idx] + f'probe.mark("{stage}")\n' + indent + source[idx:]
    assert source.count("sys.exit(main())") == 1
    source = source.replace("sys.exit(main())",
                            "import probe\n    probe.install()\n    status = main()\n    probe.finish()\n    sys.exit(status)")
    path.write_text(source)
    compile(source, str(path), "exec")


stats = {"stages": {}, "nested": {}}
previous = None
seen = {}


def mark(name):
    global previous
    now = time.perf_counter_ns()
    cpu = time.process_time_ns()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if previous is None:
        stats.update(ready=now, startup_cpu_ns=cpu, startup_peak_kib=peak)
    else:
        stage, start, cpu_start = previous
        bucket = stats["stages"].setdefault(stage, dict(wall_ns=0, cpu_ns=0, hwm_kib=0, calls=0))
        bucket["wall_ns"] += now - start
        bucket["cpu_ns"] += cpu - cpu_start
        bucket["hwm_kib"] = peak
        bucket["calls"] += 1
    previous = (name, now, cpu)


def timed(func):
    bucket = stats["nested"][func.__name__] = dict(wall_ns=0, cpu_ns=0, calls=0)

    def call(self, arg):
        t = time.perf_counter_ns()
        c = time.process_time_ns()
        result = func(self, arg)
        bucket["wall_ns"] += time.perf_counter_ns() - t
        bucket["cpu_ns"] += time.process_time_ns() - c
        bucket["calls"] += 1
        if func.__name__ == "build":
            if arg not in seen:
                # Infer candidate source-edge counts outside both inner timers.
                seen[arg] = [0, sum(d for _, d in self._G.out_degree(result.ast_node_ids))]
            seen[arg][0] += 1
        return result

    return call


def install():
    from src.offline.method import MethodConstructor
    for name in ("build", "_build_cfg_subgraph", "_collect_pdg_edges"):
        setattr(MethodConstructor, name, timed(getattr(MethodConstructor, name)))


def finish():
    mark("done")
    stats.update(done=previous[1], unique_methods=len(seen),
                 outgoing_per_pass=sum(count * edges for count, edges in seen.values()))
    Path(os.environ["PROFILE_OUT"]).write_text(json.dumps(stats))


if __name__ == "__main__":
    instrument(sys.argv[1])
