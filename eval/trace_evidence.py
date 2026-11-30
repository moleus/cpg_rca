"""Measure runtime span evidence on the RCAEval Parquet distribution."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys

import pyarrow.parquet as pq

BASE = "https://huggingface.co/datasets/phamquiluan/RCAEval"
COLUMNS = ["traceID", "spanID", "parentSpanID", "serviceName", "methodName", "operationName",
           "startTime", "duration", "statusCode"]
WINDOW = 300


def fetch(url, dest):
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(".part")
        subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                        "--retry", "5", "--retry-all-errors", "--max-time", "300",
                        "-o", str(part), url], check=True)
        part.replace(dest)
    return dest


def union_duration(intervals, start, end):
    """Covered time inside one parent interval; overlapping children count once."""
    covered = 0
    right = start
    for a, b in sorted(intervals):
        left = max(a, right, start)
        right = max(right, min(end, b))
        covered += max(0, right - left)
    return covered


def extract_window(data, start, end):
    # Both ends must lie within the window; avoid cross-boundary observations.
    spans = {}
    duplicates = 0
    missing_method = 0
    missing_parent = 0
    for trace, span, parent, service, method, operation, ts, duration, status in data:
        if not service or ts is None or duration is None or duration < 0:
            continue
        if not start <= ts <= ts + duration < end or not trace or not span:
            continue
        key = (trace, span)
        if key in spans:
            duplicates += 1
            continue
        spans[key] = (parent, service, method or operation or "unknown", ts, duration, status)
        missing_method += not bool(method)
        missing_parent += not bool(parent)
    children = defaultdict(list)
    for (trace, _), (parent, service, _, ts, duration, status) in spans.items():
        if (trace, parent) in spans:
            children[trace, parent].append((ts, ts + duration, status))
    observations = defaultdict(lambda: {"duration": [], "self_duration": [], "errors": 0,
                                         "leaf_errors": 0, "observed_status": 0,
                                         "status_hist": Counter()})
    for key, (_, service, op, ts, duration, status) in spans.items():
        obs = observations[service, op]
        obs["duration"].append(duration)
        child_spans = children.get(key, [])
        covered = union_duration([(a,b) for a,b,_ in child_spans], ts, ts + duration)
        obs["self_duration"].append(duration - covered)
        obs["status_hist"]["null" if status is None else str(status)] += 1
        if status is not None:
            obs["observed_status"] += 1
            if int(status) != 0:
                obs["errors"] += 1
                if not any(code is not None and int(code) != 0 for _, _, code in child_spans):
                    obs["leaf_errors"] += 1
    service_spans = Counter()
    statuses = Counter()
    for (svc, _), obs in observations.items():
        service_spans[svc] += len(obs["duration"])
        statuses.update(obs["status_hist"])
    return observations, {"spans":len(spans), "duplicates":duplicates,
                          "linked":sum(map(len,children.values())),
                          "services":dict(service_spans),"status_hist":dict(statuses),
                          "missing_method":missing_method,"missing_parent":missing_parent}


def p90(values):
    return sorted(values)[math.ceil(len(values)*.9)-1]


def signal_scores(before, after):
    scores = defaultdict(dict)
    for (svc, op), post in sorted(after.items()):
        pre = before.get((svc, op))
        if not pre:
            continue
        m,n = pre["observed_status"], post["observed_status"]
        if min(m,n) >= 5:
            keys = (pre["status_hist"].keys() | post["status_hist"].keys()) - {"null"}
            tv = sum(abs(pre["status_hist"][v]/m-post["status_hist"][v]/n) for v in keys)/2
            if tv > scores["status_shift"].get(svc,0):
                scores["status_shift"][svc] = tv
        for key in ("errors", "leaf_errors"):
            m, n = pre["observed_status"], post["observed_status"]
            if min(m,n) < 5:
                continue
            # Smoothed pre/post rate difference, weighted by effective support.
            rate = max(0, (post[key]+.5)/(n+1) - (pre[key]+.5)/(m+1))
            strength = rate * math.sqrt(m*n/(m+n)) if post[key] else 0
            if strength > scores[key].get(svc, 0):
                scores[key][svc] = strength
        for key in ("duration", "self_duration"):
            if min(len(pre[key]),len(post[key])) >= 10:
                delta = max(0, math.log((p90(post[key])+1)/(p90(pre[key])+1)))
                if delta > scores[key].get(svc,0):
                    scores[key][svc] = delta
    return scores


def fuse(channels):
    combined = Counter()
    for channel in channels:
        ordered = sorted((v for v in channel.values() if v>0), reverse=True)
        first = {}
        for i,v in enumerate(ordered,1):
            first.setdefault(v,i)
        for service,v in channel.items():
            if v>0:
                combined[service] += 1/(60+first[v])
    return dict(combined)


def rank(scores, label):
    value = scores.get(label,0)
    return sum(v>=value for v in scores.values()) if value>0 else None


def analyze(case, path, offset, profile):
    split = (case["inject_time"] + offset) * 1_000_000
    width = WINDOW * 1_000_000
    table = pq.read_table(path, columns=COLUMNS, filters=[("startTime",">=",split-width),
                                                          ("startTime","<",split+width)])
    columns = [table.column(c).to_pylist() for c in COLUMNS]
    before, pre = extract_window(zip(*columns),split-width,split)
    after, post = extract_window(zip(*columns),split,split+width)
    scores = signal_scores(before,after)
    for k in ("errors","leaf_errors","status_shift","duration","self_duration"):
        scores.setdefault(k,{})
    scores["trace_fused"] = fuse([scores["leaf_errors"],scores["self_duration"]])
    if profile:
        logs = [profile["logs"][k] for k in ("error_change","stack_change","volume_change")]
        if profile["dataset"] == "RE3-OB":
            logs.append(profile["scoped_rpc"])
        scores["original"] = fuse(logs)
        scores["original_plus_trace"] = fuse([*logs,scores["leaf_errors"],scores["self_duration"]])
    return {"case":case["case"],"label":case["root_cause_service"],"offset":offset,
            "ranks":{k:rank(s,case["root_cause_service"]) for k,s in scores.items()},
            "scores":scores,"before":pre,"after":post}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, choices=["RE3-OB","RE3-TT","RE2-OB","RE2-TT"])
    parser.add_argument("--revision", required=True, help="Hugging Face dataset SHA")
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--profiles",type=Path,help="RCA ranking snapshot used for offset 0")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if len(args.revision)!=40 or any(c not in "0123456789abcdef" for c in args.revision):
        parser.error("--revision must be a full lowercase commit SHA")
    base = f"{BASE}/resolve/{args.revision}"
    root = args.cache/args.revision
    index = pq.read_table(fetch(f"{base}/cases.parquet",root/"cases.parquet")).to_pylist()
    cases = [c for c in index if c["dataset"]==args.dataset and c["has_traces"]]
    if len(cases) != (30 if args.dataset.startswith("RE3") else 90):
        raise ValueError(f"Unexpected number of trace cases: {len(cases)}")
    def download(c):
        rel = c["case"]+"/traces.parquet"
        return fetch(f"{base}/{rel}",root/rel)
    features = {}
    if args.profiles:
        features = {r["case"]:r for r in map(json.loads,args.profiles.read_text().splitlines())}
    rows = []
    with ThreadPoolExecutor(4) as pool:
        for c, path in zip(cases,pool.map(download,cases)):
            digest = sha256(path.read_bytes()).hexdigest()
            for offset in (-300,0,60):
                r = analyze(c,path,offset,features.get(c["case"]) if offset==0 else None)
                r["sha256"] = digest
                rows.append(r)
            print(c["case"],file=sys.stderr,flush=True)
    summary = {}
    for offset in (-300,0,60):
        subset = [r for r in rows if r["offset"]==offset]
        for name in subset[0]["ranks"]:
            ranks = [r["ranks"][name] for r in subset]
            summary[f"{offset}/{name}"] = {"cases":len(ranks),"top1":ranks.count(1),
                                           "top3":sum(0<(x or 0)<=3 for x in ranks),
                                           "found":sum(x is not None for x in ranks)}
    audit = {}
    for offset in (-300,0,60):
        subset = [r for r in rows if r["offset"]==offset]
        services, status = Counter(), Counter()
        totals = Counter()
        names_matching_logs = Counter()
        for row in subset:
            label = row["label"]
            totals["label_both_windows"] += all(label in row[side]["services"] for side in ("before","after"))
            for side in ("before","after"):
                w = row[side]
                services.update(w["services"])
                status.update(w["status_hist"])
                for key in ("spans","duplicates","linked","missing_method","missing_parent"):
                    totals[key] += w[key]
                if row["case"] in features:
                    log_services = set().union(*features[row["case"]]["logs"].values())
                    for service,spans in w["services"].items():
                        names_matching_logs["exact" if service in log_services else "different"] += spans
        audit[offset] = {"coverage":dict(totals),"services":dict(services),
                         "status":dict(status),"names_match_log_evidence":dict(names_matching_logs)}
    print("COVERAGE",json.dumps(audit,sort_keys=True))
    result = {"dataset":args.dataset,"revision":args.revision,"cases":rows,"summary":summary,"audit":audit}
    args.output.write_text(json.dumps(result,sort_keys=True,indent=2))
    print(json.dumps(summary,sort_keys=True))


if __name__ == "__main__":
    main()
