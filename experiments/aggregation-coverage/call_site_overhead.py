"""Measure probe cost on one runner with the same suspect server JAR."""

import argparse
import http.client
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import time

from coverage_replay import ROUNDS, command, digest, load_probe

IMAGE = "opensearchproject/opensearch@sha256:466a49f379bb8889af29d615475e69b7b990898c6987d28470cd7105df9046ff"
MODES = ("none", "method-entry", "call-sites")
MODE_ORDERS = (MODES, MODES[1:] + MODES[:1], MODES[2:] + MODES[:2])
AGENTS = {
    "method-entry": ("method-agent.jar", "rca.MethodEntryAgent", "methods"),
    "call-sites": ("callsite-agent.jar", "rca.CallSiteAgent", "callsites"),
}


def percentile(values, fraction):
    """Use the nearest-rank definition. Keep all raw samples in the report."""
    return sorted(values)[max(0, math.ceil(len(values) * fraction) - 1)]


def process_sample(pid):
    """Read the Java process, without launching a process inside the container."""
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    status = {}
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith(("VmRSS:", "VmHWM:")):
            key, value, unit = line.split()
            if unit != "kB":
                raise ValueError(f"Unknown memory unit: {line}")
            status[key.rstrip(":")] = int(value) * 1024
    return {
        "cpu_seconds": (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK"),
        "rss_bytes": status["VmRSS"], "peak_rss_bytes": status["VmHWM"],
    }


def java_pid():
    rows = command(["docker", "top", "rca-os", "-eo", "pid,args"]).splitlines()[1:]
    pids = [int(row.split()[0]) for row in rows if "org.opensearch.bootstrap.OpenSearch" in row.split()[1:]]
    if len(pids) != 1:
        raise ValueError(f"Expected one server JVM, found {pids}")
    return pids[0]


def snapshot(mode, destination=None):
    jar, main, header = AGENTS[mode]
    started = time.perf_counter()
    raw = command(["docker", "exec", "rca-os", "java", "-cp", f"/measure/{jar}", main])
    elapsed = time.perf_counter() - started
    lines = raw.splitlines()
    if len(lines) < 2 or not lines[0].startswith(header + "\t") or lines[-1] != "end":
        raise ValueError("Incomplete probe snapshot")
    registered = int(lines[0].split("\t")[1])
    counts = []
    seen = set()
    for line in lines[1:-1]:
        count, key = line.split("\t", 1)
        if count == "error" or key in seen or int(count) <= 0:
            raise ValueError(f"Invalid probe snapshot: {line}")
        counts.append(int(count))
        seen.add(key)
    if registered < 100:
        raise ValueError(f"Probe scope is incomplete: {registered}")
    if destination is not None:
        destination.write_text(raw)
    return {"seconds": elapsed, "bytes": len(raw.encode()), "registered": registered,
            "observed": len(counts), "events": sum(counts)}


class Client:
    def __init__(self, port):
        self.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)

    def request(self, method, path, body=None):
        self.connection.request(method, path, body=body,
                                headers={"Content-Type": "application/json"})
        response = self.connection.getresponse()
        data = response.read()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}: {data[:500]!r}")
        return json.loads(data)

    def close(self):
        self.connection.close()


def query(client, body, expected):
    started = time.perf_counter_ns()
    raw = client.request("POST", "/counts/_search?request_cache=false", body)
    elapsed = (time.perf_counter_ns() - started) / 1e6
    actual = {b["key"]: [b["doc_count"], b["all"]["buckets"][0]["doc_count"]]
              for b in raw["aggregations"]["verbs"]["buckets"]}
    if raw["timed_out"] or raw["_shards"]["failed"] or actual != expected:
        raise ValueError(f"The benchmark changed the query result: {actual}")
    return elapsed


def start_server(work, mode):
    options = ("-Xms768m -Xmx768m "
               "--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED "
               "-Djava.security.policy=/measure/agent.policy")
    if mode != "none":
        options += f" -javaagent:/measure/{AGENTS[mode][0]}"
    started = time.perf_counter()
    command(["docker", "run", "-d", "--name", "rca-os", "-p", "127.0.0.1::9200",
             "-e", "discovery.type=single-node", "-e", "DISABLE_SECURITY_PLUGIN=true",
             "-e", "DISABLE_INSTALL_DEMO_CONFIG=true", "-e", f"OPENSEARCH_JAVA_OPTS={options}",
             "-v", f"{work}:/measure:ro",
             "-v", f"{work / 'server.jar'}:/usr/share/opensearch/lib/opensearch-2.14.0.jar:ro", IMAGE])
    port = int(command(["docker", "port", "rca-os", "9200/tcp"]).strip().rsplit(":", 1)[1])
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline:
        client = Client(port)
        try:
            health = client.request("GET", "/_cluster/health?wait_for_status=yellow&timeout=1s")
            if health["status"] in ("yellow", "green") and not health["timed_out"]:
                return port, time.perf_counter() - started
        except (OSError, ValueError, http.client.HTTPException):
            pass
        finally:
            client.close()
        time.sleep(1)
    raise TimeoutError("OpenSearch did not start")


def run_one(work, round_id, mode, warmup_cycles, measured_cycles):
    sample_dir = work / f"r{round_id}-{mode}"
    sample_dir.mkdir()
    client = None
    try:
        port, startup = start_server(work, mode)
        os.environ["PORT"] = str(port)
        base = Path(__file__).resolve().parents[1] / "aggregation-count"
        probe = load_probe(base / "probe.py")
        previous = Path.cwd()
        try:
            os.chdir(sample_dir)
            probe.main()
        finally:
            os.chdir(previous)
        fixture = json.loads((sample_dir / "result.json").read_text())
        tests = fixture["tests"]
        if fixture["version"] != "2.14.0" or [t["correct"] for t in tests] != [True, False, True, True]:
            raise ValueError("All overhead modes must use the suspect build")
        if tests[1]["observed"] != {"get": [86, 172], "delete": [52, 104]}:
            raise ValueError("Wrong suspect fixture counts")
        client = Client(port)
        pid = java_pid()
        bodies = [json.dumps(t["query"]) for t in tests]
        order = ROUNDS[round_id - 1]
        for _ in range(warmup_cycles):
            for i in order:
                query(client, bodies[i], tests[i]["observed"])
        # Give all modes the same minimum pause for work after the warmup.
        pause_started = time.perf_counter()
        if mode != "none":
            snapshot(mode)
        time.sleep(max(0, 2 - (time.perf_counter() - pause_started)))
        pre_measure_seconds = time.perf_counter() - pause_started
        before = process_sample(pid)
        times = {i: [] for i in range(4)}
        started = time.perf_counter()
        for _ in range(measured_cycles):
            for i in order:
                times[i].append(query(client, bodies[i], tests[i]["observed"]))
        elapsed = time.perf_counter() - started
        after = process_sample(pid)
        exports = []
        if mode != "none":
            exports.append(snapshot(mode, sample_dir / "timed.snapshot.tsv"))
            exports.extend(snapshot(mode) for _ in range(2))
        all_times = [ms for batch in times.values() for ms in batch]
        requests = len(all_times)
        result = {
            "round": round_id, "mode": mode, "query_order": order,
            "startup_seconds": startup, "requests": requests, "wall_seconds": elapsed,
            "pre_measure_seconds": pre_measure_seconds,
            "requests_per_second": requests / elapsed,
            "client_p50_ms": percentile(all_times, .5), "client_p95_ms": percentile(all_times, .95),
            "server_cpu_seconds": after["cpu_seconds"] - before["cpu_seconds"],
            "server_cpu_us_per_request": (after["cpu_seconds"] - before["cpu_seconds"]) * 1e6 / requests,
            "memory_before": before, "memory_after": after,
            "snapshots": exports,
            "latency_ms_by_variant": times,
            "latency_summary_by_variant": {i: {"p50_ms": percentile(v, .5), "p95_ms": percentile(v, .95)}
                                            for i, v in times.items()},
            "docker_image": fixture["docker_image"],
            "fixture_sha256": digest(sample_dir / "result.json"),
            "java": command(["docker", "exec", "rca-os", "java", "-version"]).strip(),
        }
        (sample_dir / "measurement.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    finally:
        if client is not None:
            client.close()
        with (sample_dir / "server.log").open("w") as log:
            subprocess.run(["docker", "logs", "rca-os"], stdout=log, stderr=subprocess.STDOUT, check=False)
        subprocess.run(["docker", "rm", "-f", "rca-os"], check=False, stdout=subprocess.DEVNULL)


def summarize(results):
    by_key = {(r["round"], r["mode"]): r for r in results}
    out = {}
    for mode in MODES[1:]:
        metrics = {}
        for metric in ("client_p50_ms", "client_p95_ms", "server_cpu_us_per_request", "wall_seconds"):
            ratios = [100 * (by_key[(r, mode)][metric] / by_key[(r, "none")][metric] - 1)
                      if by_key[(r, "none")][metric] > 0 else None for r in range(1, 4)]
            valid = [value for value in ratios if value is not None]
            metrics[metric] = {"paired_percent": ratios, "valid_pairs": len(valid),
                               "median_percent": statistics.median(valid) if valid else None,
                               "min_percent": min(valid) if valid else None,
                               "max_percent": max(valid) if valid else None}
        memory = [by_key[(r, mode)]["memory_after"]["rss_bytes"] -
                  by_key[(r, "none")]["memory_after"]["rss_bytes"] for r in range(1, 4)]
        metrics["rss_delta_bytes"] = {"paired": memory, "median": statistics.median(memory)}
        out[mode] = metrics
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--warmup-cycles", type=int, default=1500)
    parser.add_argument("--measured-cycles", type=int, default=3000)
    args = parser.parse_args()
    if args.warmup_cycles < 1 or args.measured_cycles < 1:
        parser.error("Cycle counts must be positive")
    work = args.work.resolve()
    if (work / "variant.txt").read_text().strip() != "suspect":
        raise ValueError("Use one suspect server.jar for all overhead modes")
    report = {
        "schema": 1, "image": IMAGE, "source_revision": (work / "source-revision.txt").read_text().strip(),
        "git_revision": command(["git", "rev-parse", "HEAD"]).strip(),
        "server_jar_sha256": digest(work / "server.jar"),
        "agent_sha256": {mode: digest(work / AGENTS[mode][0]) for mode in AGENTS},
        "host": {"platform": platform.platform(), "python": platform.python_version(),
                 "logical_cpus": os.cpu_count(), "cpu_tick_hz": os.sysconf("SC_CLK_TCK"),
                 "docker": command(["docker", "version", "--format", "{{json .}}"] ).strip()},
        "mode_orders": MODE_ORDERS, "warmup_cycles": args.warmup_cycles,
        "measured_cycles": args.measured_cycles, "requests_per_cycle": 4,
        "minimum_pause_after_warmup_seconds": 2,
        "measurement": "One sequential HTTP client with a persistent connection. Query cache is disabled.",
        "limits": ["One small fixture and one runner. These data are not a production estimate.",
                   "Three fresh JVMs per mode. Warmup can leave JIT and GC variance.",
                   "CPU includes server background work. It excludes the separate snapshot JVM.",
                   "A zero baseline CPU tick delta gives a null ratio, due to limited clock resolution.",
                   "Snapshot time includes docker exec and the client JVM. It is outside query timing.",
                   "RSS includes JVM heap, JIT code, and other memory. Negative deltas can be noise."],
        "runs": [],
    }
    for round_id, modes in enumerate(MODE_ORDERS, 1):
        for mode in modes:
            report["runs"].append(run_one(work, round_id, mode, args.warmup_cycles, args.measured_cycles))
            (work / "overhead-results.json").write_text(json.dumps(report, indent=2) + "\n")
            print(f"OVERHEAD completed round={round_id} mode={mode}", flush=True)
    report["summary"] = summarize(report["runs"])
    (work / "overhead-results.json").write_text(json.dumps(report, indent=2) + "\n")
    print("OVERHEAD_RESULT " + json.dumps(report["summary"]), flush=True)


if __name__ == "__main__":
    main()
