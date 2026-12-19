import os, sys, json, subprocess, zlib, pickle
from pathlib import Path
from .archive import lab, write
from .data import root, cohort, queries
from build import lines, prod

repo = sys.argv[2]
base = root / "typed"
base.mkdir(exist_ok=True)
(base / "cache").mkdir(exist_ok=True)
link = base / repo
if not link.exists():
    link.symlink_to(root / (repo + ".git"), target_is_directory=True)
os.environ["REPOSITORIES"] = str(base)
sys.path.insert(0, str(lab / "old/scripts"))
sys.modules.pop("build", None)
import slicegraph as sg

# Java recognizes standalone CR as a line terminator. The legacy parser and
# its token index count LF. Apply the same position-preserving conversion to
# the index and its lazy reads. Never change CRLF, Git blobs or javac input.
if repo in {"maven-surefire", "roller"}:
    import re

    _blob_get = sg.Blobs.get

    def _java_lines(reader, oid):
        return re.sub(rb"\r(?!\n)", b"\n", _blob_get(reader, oid))

    sg.Blobs.get = _java_lines


def tree(parent):
    data = subprocess.check_output(["git", "-C", str(link), "ls-tree", "-rz", parent])
    return {
        p: h.split()[2]
        for line in data.decode().split("\0")
        if line.endswith(".java")
        for h, p in [line.split("\t", 1)]
        if prod(p) and h.split()[1] == "blob"
    }


def build():
    os.chdir(base)
    db = sg.store(repo)
    b = sg.Blobs(repo)
    seen = {r[0] for r in db.execute("select h from files")}
    for i, r in enumerate(cohort(repo)):
        files = tree(r["parent"])
        batch = []
        for h in sorted(set(files.values()) - seen):
            parsed = sg.parsefile(b.get(h))
            batch.append((h, zlib.compress(pickle.dumps(parsed), 1)))
        with db:
            db.executemany("insert into files values (?,?)", batch)
        seen.update(files.values())
        if i % 20 == 0:
            print(repo, i, len(seen), flush=True)
    b.close()


if __name__ == "__main__" and sys.argv[3] == "build":
    build()


def method(key):
    path, a, b, n = key
    return f"{path}:{a}-{b} {n}"


def trace(g, anchors, logs):
    weights = {}
    obs = {}
    terms = [set(sg.toks(line)) for line in logs]
    for k in sorted(anchors):
        if k not in g.mm:
            continue
        ranked = []
        for _, bits, line, tag, _ in g.mm[k][4]:
            words = set(sg.toks(" ".join(bits)))
            if not words:
                continue
            score, i = max(
                (len(words & w) / (len(words) + 2), i) for i, w in enumerate(terms)
            )
            if score > 0:
                ranked.append((score, line, i, tag, bits))
        if ranked:
            weights[k] = max(ranked)[0]
            obs[k] = [
                [i, line, tag, score, bits]
                for score, line, i, tag, bits in sorted(ranked, reverse=True)
            ]
    direct = {}
    for k, wt in weights.items():
        for dest, q, tag, line, side in g.adjacent(k):
            direct[dest] = max(direct.get(dest, 0), wt * q)
    engine = sg.Slice(g)
    groups = engine.query({"matches": obs}, weights)
    scores = {}
    for role, links in groups.items():
        for dest, q in links.items():
            scores[dest] = max(scores.get(dest, 0), q)
    return weights, direct, scores, engine.evidence


def evaluate():
    import csv

    results = Path("results").resolve()
    predictions = list(
        map(json.loads, (results / (repo + ".jsonl")).read_text().splitlines())
    )
    learned = {
        r["issue"]: json.loads(r["top"])
        for r in csv.DictReader(open(results / (repo + "-learned.csv")))
    }
    queries_by_key = queries()
    os.chdir(base)
    g = sg.Net(repo)
    rows = []
    proofs = []
    for i, (r, pred) in enumerate(zip(cohort(repo), predictions, strict=True)):
        k = r["issue"]
        assert k == pred["issue"]
        g.update(tree(r["parent"]))
        logs = list(lines(queries_by_key[k]["description"] or ""))
        weights, direct, signals, evidence = trace(
            g, set(map(method, pred["seeds"])), logs
        )
        base_order = list(map(method, learned[k]))
        prior = {x: 1 / (6 + j) for j, x in enumerate(base_order, 1)}
        combined = {
            x: prior.get(x, 0) + 0.10 * direct.get(x, 0) + 0.16 * signals.get(x, 0)
            for x in set(prior) | set(direct) | set(signals)
        }
        ranked = sorted(combined, key=lambda x: (-combined[x], x))
        rotated = sorted(combined)
        control = {
            x: prior.get(x, 0) + combined[y] - prior.get(y, 0)
            for x, y in zip(
                rotated, rotated[len(rotated) // 2 :] + rotated[: len(rotated) // 2]
            )
        }
        shuffled = sorted(control, key=lambda x: (-control[x], x))
        gold = set(map(method, pred["gold"]))

        def rank(seq):
            return next((j for j, x in enumerate(seq, 1) if x in gold), 0)

        rows.append(
            dict(
                issue=k,
                methods=len(g.mm),
                mapped=len(gold & g.mm.keys()),
                anchors=len(weights),
                calls=len(direct),
                slice=len(signals),
                call_hit=int(bool(gold & direct.keys())),
                slice_hit=int(bool(gold & signals.keys())),
                base=rank(base_order),
                typed=rank(ranked),
                control=rank(shuffled),
            )
        )
        proofs.append(
            dict(
                issue=k,
                top=ranked[:10],
                paths=[
                    dict(kind=tag, path=v["path"], line=v["line"])
                    for (tag, dest), v in sorted(evidence.items())
                    if dest in ranked[:10]
                ],
            )
        )
        if i % 20 == 0:
            print(repo, i, flush=True)
    g.bb.close()
    os.chdir(results.parent)
    write(repo + "-typed", rows)
    (results / (repo + "-proofs.jsonl")).write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in proofs)
    )
    print(
        repo,
        {
            k: sum(0 < r[k] <= 10 for r in rows)
            for k in ("base", "typed", "control", "slice_hit", "call_hit")
        },
    )


if __name__ == "__main__" and sys.argv[3] == "score":
    evaluate()
