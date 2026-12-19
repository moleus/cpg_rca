"""Paired stress tests. No per-incident hand-written name mappings."""

from collections import Counter
import csv, hashlib, json, re, subprocess
from pathlib import Path
import duckdb
from eval.rca_rank import ERROR, FRAME, SIGNALS, fuse, log_scores, profiles, rank_bounds
from eval.rca_flow_projection import graph_scores

PROTO = "https://raw.githubusercontent.com/GoogleCloudPlatform/microservices-demo/ca90f3537ceae02e214de604f26c57e260ed9d44/protos/demo.proto"


def schema():
    data = subprocess.check_output(["curl", "-fsSL", "--retry", "3", PROTO])
    assert (
        hashlib.sha256(data).hexdigest()
        == "b1f2fa42c0a9305211bf51fba7d8b5832cd3defd7b8855c327ebd5b1f0f86884"
    )
    result = {}
    for line in data.decode().splitlines():
        if line.startswith("service "):
            service = line.split()[1].lower()
        match = re.match(r"\s*rpc\s+(\w+)", line)
        if match:
            name = match[1]
            result[name] = (service, set(re.findall("[A-Z][a-z]+", name)))
    return {k: (s, {w.lower() for w in words}) for k, (s, words) in result.items()}


def evidence(before, after, rpc):
    # Index first-line error words against the RPC declarations. No logger or caller graph.
    counts = Counter()
    for sign, obs in [(-1, before), (1, after)]:
        for sender, msg, n in obs:
            if ERROR.search(msg) or FRAME.search(msg):
                counts[
                    sender, tuple(re.findall("[a-z]+", msg.split("\n")[0].lower()))
                ] += sign * n
    scores = Counter()
    for (_, tokens), n in counts.items():
        if n <= 0:
            continue
        overlap = {
            name: len(words.intersection(tokens)) for name, (_, words) in rpc.items()
        }
        best = max(overlap.values())
        if not best:
            continue
        targets = {rpc[k][0] for k, v in overlap.items() if v == best}
        for target in targets:
            scores[target] += n * best / len(targets)
    return scores


def history_key(obs):
    freq = Counter()
    for s, m, n in obs:
        if ERROR.search(m) or FRAME.search(m):
            freq[s, tuple(re.findall("[a-z]+", m.lower())[:4])] += n
    return min(freq, key=lambda k: (-freq[k], k), default=None)


def measure():
    rpc = schema()
    catalog = json.load(open("cat.json"))
    cases = json.load(open("ob.json"))
    times = dict(
        duckdb.sql("""select "case", inject_time from '8*.parquet'""").fetchall()
    )
    history = []
    for x in sorted(cases, key=lambda x: times[x["case"]]):
        c = x["case"]
        target = x["label"]
        t = times[c]
        assert (
            hashlib.sha256(Path(c + ".parquet").read_bytes()).hexdigest()
            == x["input_sha256"]
        )
        data = duckdb.sql(f"""select timestamp >= {t}, container_name, message, count(*)
        from '{c}.parquet' where timestamp >= {t - 300} and timestamp < {t + 300} group by all""").fetchall()
        for setting in ("original", "no_frame", "silent", "silent_no_frame"):
            b, a = [
                [
                    (s, m or "", n)
                    for z, s, m, n in data
                    if z == side
                    and (not setting.startswith("silent") or s != target)
                    and ("no_frame" not in setting or not FRAME.search(m or ""))
                ]
                for side in (False, True)
            ]
            logs = log_scores(profiles(b, a))
            direct = [logs[k] for k in SIGNALS]
            flat, scope, _ = graph_scores(catalog, b, a)
            if setting == "original":
                assert scope == x["scoped_rpc"] and flat == x["all_rpc"]
            words = evidence(b, a, rpc)
            key = history_key(a)
            prior = Counter(
                y for mode, h, k, y in history if mode == setting and k == key and k
            )
            novel = Counter(
                y
                for mode, h, k, y in history
                if mode == setting and k == key and k and h[:-1] != c[:-1]
            )
            history.append((setting, c, key, target))
            methods = {
                "logs": fuse(direct),
                "volume": logs["volume_change"],
                "all+logs": fuse(direct + [flat]),
            }
            for name, votes in [
                ("proto", words),
                ("scoped", scope),
                ("past", prior),
                ("past_new", novel),
            ]:
                methods[name] = votes
                methods[name + "+fallback"] = votes if votes else fuse(direct)
                methods[name + "+logs"] = fuse(direct + [votes])
                methods[name + "+stack"] = (
                    direct[1] if any(direct[1].values()) else votes
                )
            row = {"case": c, "mode": setting}
            for name, votes in methods.items():
                row[name] = (rank_bounds(votes, target) or (0, 0))[1]
            yield row


if __name__ == "__main__":
    rows = list(measure())
    with open("stress.csv", "w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for mode in dict.fromkeys(r["mode"] for r in rows):
        print(mode)
        for k in list(rows[0])[2:]:
            ranks = [r[k] for r in rows if r["mode"] == mode]
            print(
                k,
                ranks.count(1),
                round(sum(1 / i for i in ranks if i) / len(ranks), 4),
                ranks.count(0),
            )
