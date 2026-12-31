"""Verify the paired design and build a public report without application data."""
import json
from pathlib import Path
import re
from statistics import median

from cli import tree
from fixtures import cases, star
from measure import digest


def read(name):
    return json.loads(Path(name).read_text())


def series(key, pairs):
    modes = ("base", "guard")
    ordered = []
    for i in range(1, pairs + 1):
        base_first = (i % 2 == 1) if key == "real" else (i % 2 == 0)
        order = modes if base_first else modes[::-1]
        paths = [Path(f"runs/{key}-{i}-{mode}.json") for mode in order]
        ordered.extend(paths)
    times = [p.stat().st_mtime_ns for p in ordered]
    assert times == sorted(times) and len(set(times)) == len(times)
    data = {mode: [read(f"runs/{key}-{i}-{mode}.json") for i in range(1, pairs + 1)]
            for mode in modes}
    path = Path("dot/export.dot" if key == "real" else f"samples/{key}/export.dot")
    sha = digest(path)
    ref = data["base"][0]
    for v in modes:
        for row in data[v]:
            assert row["mode"] == v and row["sha256"] == sha
            assert row["size"] == path.stat().st_size
            assert row["outcome"] == ref["outcome"]
            if key == "late":
                assert row["outcome"].startswith("ValueError(")
            else:
                assert row["outcome"] == "ok" and row["digests"] == ref["digests"]
                assert row["nodes"] == ref["nodes"] and row["edges"] == ref["edges"]
    output = {"pairs": pairs, "bytes": ref["size"]}
    if key != "late":
        output.update(nodes=ref["nodes"], edges=ref["edges"])
        if key != "real":
            assert ref["nodes"] == int(key) + 1 and ref["edges"] == int(key)
    else:
        output.update(error="ValueError")
    for metric, scale in (("wall_ns", 1e9), ("cpu_ns", 1e9), ("rss_kib", 1024)):
        name = {"wall_ns": "wall_s", "cpu_ns": "cpu_s", "rss_kib": "peak_mib"}[metric]
        a, b = [[row[metric] / scale for row in data[mode]] for mode in modes]
        result = dict(base=round(median(a), 6), guard=round(median(b), 6),
                      ratio_of_medians=round(median(a) / median(b), 4),
                      median_paired_ratio=round(median(x/y for x, y in zip(a, b)), 4),
                      lower_guard=sum(y < x for x, y in zip(a, b)))
        if key == "real":
            result["samples_base_guard"] = [[round(x, 6), round(y, 6)] for x, y in zip(a, b)]
        output[name] = result
    if key == "real":
        output.update(input_sha256=sha, digests=ref["digests"], order=["AB", "BA", "AB"])
        assert len(ref["digests"]) == 6
        for name, value in ref["digests"].items():
            assert digest(Path("reference", name)) == value
    return output


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    pins = {"base/builder.py": "2108760b9fa246796014c720e8dac3f9f6b420a581e366dbc347dd4625a0a0f3",
            "guard/builder.py": "e11e0b1823903aeae08dd1fd1dfbc5bb068d602eb78d7a2a49cafb629a9bb248",
            "al.patch": "7ab51c04691bef3fb00a40fc6ff7df16924e79f560bb4896db60b111481ca8c7"}
    for path, want in pins.items():
        assert digest(Path(path)) == want
    real = series("real", 3)
    for key, text in cases().items():
        assert Path("samples", key, "export.dot").read_bytes() == text.encode()
    sizes = [0, 1, 2, 3, 4, 8, 16, 32, 64, 128]
    crossover = read("crossover.json")
    for size in sizes:
        assert Path("samples", str(size), "export.dot").read_bytes() == star(size).encode()
        assert crossover[str(size)]["pairs"] == 8
    cli = {k: read(f"cli-{k}.json") for k in ("dot", "picnic", "late")}
    assert cli["dot"]["input_sha256"] == real["input_sha256"]
    assert cli["late"]["input_sha256"] == digest(Path("samples/late/export.dot"))
    assert cli["picnic"]["input_sha256"] == digest(Path("samples/picnic/export.dot"))
    assert cli["picnic"]["base"]["fsm_transitions"] > 0
    for name, result in cli.items():
        files = tree(Path(f"cli-base-{name}"))
        assert len(files) == result["files"] and files == tree(Path(f"cli-guard-{name}"))
        assert result["base"] == result["guard"] and result["differing"] == 0
        assert result["stdout_equal"] and result["stderr_equal_clean"]
        for run in result["runs"]:
            assert run["exit"] == 0
    for field in ("nodes", "edges"):
        assert cli["dot"]["base"][field] == real[field]
    checked = read("checks.json")
    for tag, group in checked.items():
        assert group["diagnostic_matches"] == group["cases"] == len(cases())
        assert set(group["differing"]) == set(group["address_only"]) <= {"brace_set"}
        assert group["pydot_matches"] + len(group["errors"]["ValueError"]) == group["cases"]
        assert not group["failed_no_stock"]
        if tag == "alt":
            assert group["stock_calls"] == group["cases"]
        else:
            assert not group["stock_on_success"]
    parallel = {}
    for kind in ("thread", "locked", "process", "repeat", "warm"):
        parallel[kind] = {}
        for mode in ("base", "guard"):
            row = read(f"parallel-{kind}-{mode}.json")
            phase = "after_serial" if kind == "warm" else "cold"
            assert sum(row[phase].values()) == 4 and sum(row["mixed"].values()) == 96
            if kind in ("locked", "process"):
                assert row[phase] == {"match": 4} and row["mixed"] == {"match": 96}
            parallel[kind][mode] = row
    # Only aggregate known callback names from the first exception per worker.
    markers = {}
    for path in sorted(Path(".").glob("*-*.trace")):
        if match := re.search(r"TypeError: (push_\w+)\(\) missing", path.read_text()):
            markers.setdefault(path.stem.rsplit("-", 1)[0], []).append(match.group(1))
    report = dict(pins=pins, real=real, crossover=crossover, cli=cli, cases=checked,
                  readers=parallel, first_error_callbacks=markers, sharing=read("sharing.json"),
                  custom_whitespace=read("custom.json"),
                  small={str(k): series(str(k), 4) for k in [1, 2, 4, 8, 16, 32, 64, 128, "late"]})
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
