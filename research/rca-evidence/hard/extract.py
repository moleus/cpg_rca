"""Feed old Java blobs to the method index. No patch data or Jira summaries."""

from common_h import TEMP, dbroot, tree, by, HERE, table, jsondata
import sys, json, zlib, sqlite3, subprocess
from concurrent.futures import ProcessPoolExecutor


def decode(blob):
    return json.loads(zlib.decompress(blob))


BROAD = "--broad" in sys.argv
INTAKE = "--intake" in sys.argv
assert not (INTAKE and BROAD)
BINARY = TEMP / ("intake" if INTAKE else "walk" if BROAD else "resolve")


def run(repo, focus=None):
    group = by(table("sample.csv"), "repo")[repo]
    if focus is not None:
        group = [r for r in group if r["key"] in focus]
    wanted = {r["key"] for r in group}
    data = json.loads((TEMP / "input.json").read_bytes())
    views = json.loads((TEMP / "intake.json").read_bytes()) if INTAKE else {}
    seeds = {
        d["issue"]: d["sites"] for d in jsondata("features") if d["issue"] in wanted
    }
    text = TEMP / (repo + (".intake_queries" if INTAKE else ".queries"))
    with text.open("w") as f:
        print(
            "key",
            "logs",
            "diagnostic",
            "exceptions",
            "frames",
            "priority",
            sep="\t",
            file=f,
        )
        for k in sorted(wanted):
            print(k, *views.get(k, data[k]["terms"]), sep="\t", file=f)
    con = sqlite3.connect(
        "file:" + str(dbroot(repo) / (repo + ".sqlite")) + "?mode=ro", uri=True
    )
    sql = "select sha,source,defs,calls from blobs order by rowid"
    if focus is not None:
        con.execute("create temp table active(sha text primary key)")
        con.executemany(
            "insert into active values (?)",
            [(s,) for s in sorted({s for r in group for s, p in tree(r)})],
        )
        sql = "select sha,source,defs,calls from blobs where sha in (select sha from active) order by rowid"
    target = TEMP / (
        repo + (".intake.gz" if INTAKE else ".wide.gz" if BROAD else ".pool.gz")
    )
    if BROAD:
        diagnostics = json.loads((TEMP / "file.json").read_bytes())
    tmp = target.with_suffix(".stage")
    with (
        tmp.open("wb") as out,
        subprocess.Popen(["gzip", "-1c"], stdin=subprocess.PIPE, stdout=out) as zipjob,
        subprocess.Popen(
            [str(BINARY), str(text)],
            stdin=subprocess.PIPE,
            stdout=zipjob.stdin,
        ) as job,
    ):
        send = job.stdin.write
        for sha, packed, definitions, calls in con.execute(sql):
            body = zlib.decompress(packed)
            defs = decode(definitions)
            cs = decode(calls)
            send(f"{sha} {len(body)} {len(defs)} {len(cs)}\n".encode())
            send(body)
            send(b"\n")

            def token(s):
                return s if s and not any(x.isspace() for x in s) else "-"

            send(
                "".join(
                    f"{token(owner)} {token(name)} {arity} {a} {b} {lo} {hi}\n"
                    for owner, name, arity, a, b, lo, hi in defs
                ).encode()
            )
            send(
                "".join(
                    f"{mid} {line} {token(owner)} {token(name)} {arity}\n"
                    for mid, line, pos, owner, name, arity in cs
                ).encode()
            )
        send(b"#\n")
        for r in group:
            k = r["key"]
            obs = data[k]
            files = tree(r)
            send(f"{k} {len(files)} {len(obs['frames'])} {len(seeds[k])}\n".encode())
            send(
                "".join(
                    f"{sha} {''.join(p.rsplit('/', 1)[-1].split())}\n"
                    for sha, p in files
                ).encode()
            )
            send(
                "".join(
                    f"{''.join(f.split())} {m} {line}\n" for f, m, line in obs["frames"]
                ).encode()
            )
            send(
                "".join(
                    f"{x['anchor'][0]} {x['anchor'][1]} {x['line']}\n" for x in seeds[k]
                ).encode()
            )
            if BROAD:
                w = [
                    item.replace(":", " ") for item in diagnostics[k].split(",") if item
                ]
                send((str(len(w)) + " " + " ".join(w) + "\n").encode())
        job.stdin.close()
        zipjob.stdin.close()
        if job.wait() or zipjob.wait():
            raise RuntimeError(repo)
    con.close()
    tmp.rename(target)
    print("Done", repo, flush=True)


if __name__ == "__main__":
    subprocess.run(
        [
            "g++",
            "-O3",
            "-std=c++17",
            *(["-DBROAD"] if BROAD else ["-DINTAKE"] if INTAKE else []),
            str(HERE / "probe.cpp"),
            "-o",
            str(BINARY),
        ],
        check=True,
    )
    with ProcessPoolExecutor(2) as pool:
        list(
            pool.map(
                run,
                [a for a in sys.argv[1:] if a not in ["--broad", "--intake"]]
                or "storm cassandra hadoop hive hbase ignite nifi ozone accumulo activemq".split(),
            )
        )
