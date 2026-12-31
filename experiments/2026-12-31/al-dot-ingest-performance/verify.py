"""Validate all inputs and outputs, then emit only aggregates and digests."""
import hashlib
import json
from pathlib import Path
from statistics import median

if not __debug__:
    raise SystemExit("Run without -O")


def read(name):
    return json.loads(Path(name).read_text())


def sha(name):
    return hashlib.sha256(Path(name).read_bytes()).hexdigest()


def summarize(fixture, dot, nodes, edges, calls):
    shared = dict(fixture=dot, nodes=nodes, edges=edges, call_edges=calls, bytes=Path(dot).stat().st_size,
                  dot_sha256=sha(dot))
    graph = read(f"runs/{fixture}-base-1.json")["graph_sha256"]
    costs = ("wall_sec", "cpu_sec", "peak_rss_KiB")
    result = dict(**shared, graph_sha256=graph)
    for variant in ["base", "patched"]:
        rows = []
        for n in (1, 2, 3):
            row = read(f"runs/{fixture}-{variant}-{n}.json")
            assert shared.items() <= row.items() and row["graph_sha256"] == graph, (fixture, variant, n)
            assert row["trial"] == n and row["variant"] == variant
            assert row["builder_sha256"] == sha(variant+"/builder.py")
            assert row["affinity"] == read(f"runs/{fixture}-base-{n}.json")["affinity"]
            assert all(row[k] > 0 for k in costs)
            rows.append({k: row[k] for k in ("trial", "affinity", *costs)})
        result[variant] = dict(trials=rows, median={k: median(r[k] for r in rows) for k in costs})
    b, p = (result[v]["median"] for v in ("base", "patched"))
    result["wall_speedup"] = round(b["wall_sec"]/p["wall_sec"], 4)
    result["delta_percent"] = {k: round(100*(p[k]/b[k]-1), 3) for k in costs}
    return result


def cli_wall(variant):
    # Independent coarse simultaneous control from upstream log stamps, in seconds.
    lines = Path(f"cli-{variant}.log").read_text().splitlines()
    def timestamp(marker):
        line, = [line for line in lines if marker in line]
        h, m, s = map(int, line.split()[0].split(":"))
        return h*3600 + m*60 + s
    return (timestamp("CPG загружен:") - timestamp("=== Сервис:")) % 86400


def cli(variant):
    root = Path("cli-"+variant)
    service = read(root/"dot/summary.json")
    assert read(root/"services_index.json") == [service]
    assert service["nodes"] == 11666 and service["edges"] == 78254
    assert service["entrypoints_total"] == service["entrypoints_ok"] > 0
    assert service["entrypoints_error"] == 0
    index = read(root/"dot/index.json")
    assert len(index) == service["entrypoints_total"] and all(item["status"] == "ok" for item in index)
    for item in index:
        for key in ("flow_file", "fsm_file"):
            read(root/"dot"/item[key])
    files = {str(f.relative_to(root)): sha(f) for f in sorted(root.rglob("*")) if f.is_file()}
    return files, service


def main():
    variants = ["base", "patched"]
    builders = {v: sha(v+"/builder.py") for v in variants}
    assert builders["base"] == "2108760b9fa246796014c720e8dac3f9f6b420a581e366dbc347dd4625a0a0f3"
    assert builders["patched"] == "e11e0b1823903aeae08dd1fd1dfbc5bb068d602eb78d7a2a49cafb629a9bb248"
    data = {"commons": summarize("commons", "dot/export.dot", 11666, 78254, 2423),
            "chain": summarize("chain", "chain.dot", 10000, 9999, 0),
            "grid": summarize("grid", "grid.dot", 4096, 16896, 0)}
    assert len(list(Path("runs").glob("*.json"))) == 18
    files, service = cli("base")
    assert (files, service) == cli("patched")
    cli_result = dict(summary=service, equal_files=len(files),
                      log_span_sec={v: cli_wall(v) for v in variants},
                      manifest_sha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())
    ad = read("loader.json")
    assert (ad["native_edges"], ad["native_unique"], ad["nodes"], ad["edges"]) == (2423, 2423, 11666, 78254)
    assert ad["dot_bytes"] == data["commons"]["bytes"]
    ad["staged_graph_sha256"] = sha("graph.json")
    assert read("checks.json")["equal"] == 99
    assert read("cli_error.json")["equal"]
    micro = {v: read("micro/"+v+".json") for v in variants}
    assert all(micro["base"][k] == micro["patched"][k] for k in ("graph_sha256", "dot_sha256"))
    profiles = [read(f) for f in ("profile.json", "profile-patched.json")]
    assert all((p["nodes"], p["edges"]) == (11666, 78254) for p in profiles)
    print(json.dumps(dict(builders=builders, inputs=data, cli=cli_result, patched_ad=ad,
                          checks=read("checks.json"), malformed_cli=read("cli_error.json"), micro_pilot=micro,
                          parse=read("parse.json"), export=read("export.json")), indent=2))


if __name__ == "__main__":
    main()
