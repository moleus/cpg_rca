"""Generate, measure and score synthetic graphs. Python 3.11+, Linux x86-64."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import os
import platform
import random
import resource
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = (100_000, 1_000_000)
SHAPES = ("sparse", "dense", "islands")
SEEDS = (17, 41, 97)
VIEWS = ("calls", "full")
LAYOUTS = ("adj", "csr")
POLICIES = ("bfs", "beam")
BUILD = ["c++", "-std=c++20", "-O3", "-mpopcnt", "-Wall", "-Wextra", "-Wpedantic"]
KEY = ["n", "shape", "seed"]
CASE = KEY + ["view", "layout", "policy"]
Q, K, REPS = 160, 10, 5
CAP = 4 << 30


def check(value, message="invariant failed"):
    if not value:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def cap_process():
    resource.setrlimit(resource.RLIMIT_AS, (CAP, CAP))


def worker(temp, *args):
    return subprocess.check_output(
        [temp / "graph", *map(str, args)], cwd=temp, preexec_fn=cap_process,
        text=True, timeout=180).splitlines()


def save(out, name, columns, rows):
    with (out / name).open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def read_limit(name):
    file = Path("/sys/fs/cgroup") / name
    return file.read_text().strip() if file.exists() else "unknown"


def environment(temp, sizes, seeds, shapes):
    cpu = Path("/proc/cpuinfo").read_text().split("model name", 1)[1].splitlines()[0]
    return dict(dataset="synthetic", actual_cases=0, sizes=sizes, seeds=seeds,
                shapes=shapes, workers=1, fixed_cpu=min(os.sched_getaffinity(0)),
                cpu=cpu.partition(":")[2].strip(), arch=platform.machine(),
                kernel=platform.release(), libc=platform.libc_ver(), cpu_max=read_limit("cpu.max"),
                memory_max=read_limit("memory.max"), worker_address_space_cap=CAP,
                compiler=subprocess.check_output(["c++", "--version"], text=True).splitlines()[0],
                python=platform.python_version(), flags=BUILD[1:],
                source_sha256=sha(HERE / "graph.cpp"), binary_sha256=sha(temp / "graph"),
                driver_sha256=sha(HERE / "run.py"), queries=Q, k=K, depth=8,
                max_candidates=1024, max_scans=4096, beam_width=8, warm_passes=REPS)


def generate(temp, key, inputs):
    n, shape, seed = key
    stats = worker(temp, "prepare", *key)[0].split(",")[1:]
    check(len(stats) == 12)
    public = [sha(temp / name) for name in ("features", "queries")]
    for j, view in enumerate(VIEWS):
        file = temp / view
        count = file.stat().st_size // 8
        inputs.append([*key, view, count, 32 if shape == "islands" else 1,
                       *stats[j*6:j*6+6], *public, sha(file)])
    queries = list(struct.iter_unpack("=QII", (temp / "queries").read_bytes()))
    check(len(queries) == Q)
    return queries


def measure(temp, key, builds, queries):
    # Worker receives only a view, a layout and a traversal. No labels or kNN.
    order = list(itertools.product(VIEWS, LAYOUTS, POLICIES))
    random.Random(sum((key[0], key[2], SHAPES.index(key[1])))).shuffle(order)
    results, digests = {}, {}
    for seq, variant in enumerate(order):
        view, layout, policy = variant
        rows = worker(temp, "bench", *variant)
        check(len(rows) == Q + 1)
        fields = rows[0].split(",")
        check(len(fields) == 7)
        digest = hashlib.sha256()
        for i, line in enumerate(rows[1:]):
            qid, scans, count, cold, *tail = line.split(",")
            times, top, seen = tail[:-2], tail[-2], tail[-1]
            check(int(qid) == i and len(times) == REPS and (int(cold) > 0) == (i == 0))
            check(int(count) <= min(1024, int(scans)) and int(scans) <= 4096)
            check(len(seen.split()) == int(count))
            check(len(top.split()) == min(K, int(count)))
            digest.update(f"{qid},{scans},{count},{top},{seen}\n".encode())
            results[variant, i] = (int(scans), int(count), cold, times, top, seen)
        signature = digest.hexdigest()
        check(digests.setdefault((view, policy), signature) == signature, "layout mismatch")
        builds.append([*key, *variant, seq, *fields, signature])
    return results


def score(temp, key, predictions, queries, truth, samples):
    n, shape, _ = key
    knn = worker(temp, "oracle")
    labels = (temp / "labels").read_text().splitlines()
    check(len(knn) == len(labels) == Q)
    for i, ((_, source, _), label, oracle) in enumerate(zip(queries, labels, knn)):
        idx, depth, negative, target = map(int, label.split(","))
        qid, duration, ids = oracle.split(",")
        exact = set(ids.split())
        check(i == idx == int(qid) and len(exact) == K and str(source) not in exact)
        check(negative == (shape == "islands" and i % 5 == 4))
        truth.append([*key, i, source, depth, negative, target, ids, duration])
        for variant in itertools.product(VIEWS, LAYOUTS, POLICIES):
            scans, count, cold, times, top, seen = predictions[variant, i]
            ranked, candidates = top.split(), set(seen.split())
            check(len(candidates) == count and str(source) not in candidates)
            check(set(ranked) <= candidates and len(set(ranked)) == len(ranked))
            check(exact & candidates == exact.intersection(ranked))
            if negative:
                check(str(target) not in candidates, "cross-island leak")
            samples.append([*key, *variant, i, scans, count, cold, *times, top,
                            int(str(target) in candidates)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory for measurements")
    parser.add_argument("--smoke", action="store_true", help="one small disconnected graph")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sizes, seeds, shapes = (SIZES[:1], SEEDS[:1], ("islands",)) if args.smoke else (
        SIZES, SEEDS, SHAPES)
    check(shutil.disk_usage(out).free > (2 << 30), "need 2 GiB free disk")
    limit = read_limit("memory.max")
    if limit.isnumeric():
        check(int(limit) - int(read_limit("memory.current")) > (2 << 30),
              "need 2 GiB available memory")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    inputs, builds, truth, samples = [], [], [], []
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        temp = Path(work)
        subprocess.run(BUILD + ["graph.cpp", "-o", str(temp / "graph")], cwd=HERE, check=True)
        meta = environment(temp, sizes, seeds, shapes)
        (out / "environment.json").write_text(json.dumps(meta, indent=2) + "\n")
        for key in itertools.product(sizes, shapes, seeds):
            print(*key, flush=True)
            queries = generate(temp, key, inputs)
            predictions = measure(temp, key, builds, queries)
            score(temp, key, predictions, queries, truth, samples)
            del predictions
    save(out, "inputs.csv", KEY + ["view", "edges", "components", "out_p50", "out_p99",
         "out_max", "in_p50", "in_p99", "in_max", "features_sha256", "queries_sha256",
         "edges_sha256"], inputs)
    save(out, "builds.csv", CASE + ["sequence", "build_ns", "base_kib", "build_hwm_kib",
         "resident_kib", "after_queries_kib", "index_bytes", "scratch_bytes",
         "answers_sha256"], builds)
    save(out, "truth.csv", KEY + ["qid", "source", "depth", "negative", "target",
         "exact_top10", "exact_ns"], truth)
    file = out / "samples.csv.gz"
    cols = CASE + ["qid", "scans", "candidates", "first_ns"] + [
        f"warm_{i+1}_ns" for i in range(REPS)] + ["top10", "target_in_candidates"]
    with gzip.open(file, "wt", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(cols)
        writer.writerows(samples)
    print(f"PASS {len(builds)} fresh workers, {len(samples)} predictions, "
          f"{REPS * len(samples)} checked warm repeats")


if __name__ == "__main__":
    main()
