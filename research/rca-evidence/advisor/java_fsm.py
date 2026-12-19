"""Finite-word cross-check on *projected* intraprocedural Java.
The archive contains only symbol IDs, control operators and source locations.
"""

from common_a import AD, tree, batches, dbroot, jsondata, by, write
from fsm_lab import seq, either, loop, reference, Machine, build, mutate
from collections import defaultdict, Counter
import json, gzip, hashlib, sqlite3, zlib, sys


def project(doc, sites):
    emitted = set()

    def parse(n):
        if not n:
            return seq()
        field = n.child_by_field_name
        t = n.type
        if t in ["block", "constructor_body"]:
            return seq(*(parse(c) for c in n.named_children))
        if t == "if_statement":
            return either(parse(field("consequence")), parse(field("alternative")))
        if t in ["while_statement", "for_statement", "enhanced_for_statement"]:
            return loop(parse(field("body")))
        if t == "do_statement":
            a = parse(field("body"))
            return seq(a, loop(a))
        if t in ["return_statement", "throw_statement"]:
            return ["r"]
        if t in ["synchronized_statement"]:
            return parse(field("body"))
        if t in ["expression_statement"]:
            sub = n.named_children[0]
            if sub.start_byte in sites and sub.type == "method_invocation":
                emitted.add(sub.start_byte)
                return sites[sub.start_byte]
            return seq()
        if t in [
            "block_comment",
            "line_comment",
            "local_variable_declaration",
            "assert_statement",
            "explicit_constructor_invocation",
        ]:
            return seq()
        raise ValueError(t)

    program = parse(doc)
    if emitted != set(sites):
        raise ValueError("unplaced")
    return program


def source():
    import tree_sitter as ts
    import tree_sitter_java

    parser = ts.Parser(ts.Language(tree_sitter_java.language()))
    samples = batches()
    skip = []
    saved = []
    for repo, keys in sorted(by(list(jsondata("features")), "repo").items()):
        path = dbroot(repo) / (repo + ".sqlite")
        db = sqlite3.connect("file:" + str(path) + "?mode=ro", uri=True)
        for k in keys:
            if not k["sites"]:
                continue
            files = tree(samples[k["issue"]])
            anchors = defaultdict(list)
            for s in k["sites"]:
                anchors[tuple(s["anchor"])].append(s)
            for (file, pos), obs in anchors.items():
                sha, path = files[file]
                blob, defs, ss = db.execute(
                    "select source,defs,sites from blobs where sha=?", (sha,)
                ).fetchone()
                mid, info = next(
                    (i, r)
                    for i, r in enumerate(json.loads(zlib.decompress(defs)))
                    if r[5] == pos
                )
                tags = {
                    o: hashlib.sha256(
                        json.dumps(z, separators=(",", ":")).encode()
                    ).hexdigest()[:20]
                    for m, line, o, l, z in json.loads(zlib.decompress(ss))
                    if m == mid
                }
                assert all(tags.get(s["call"]) == s["sig"] for s in obs)
                meta = dict(
                    issue=k["issue"],
                    repo=repo,
                    sha=sha,
                    path=path,
                    lo=info[3],
                    hi=info[4],
                    byte=pos,
                    sites=len(tags),
                    labels=len(set(tags.values())),
                    events=len(set(s["event"] for s in obs)),
                )
                if len(tags) < 2 or len(tags) > 8:
                    skip.append(dict(**meta, reason="outside_2_8"))
                    continue
                doc = parser.parse(zlib.decompress(blob)).root_node
                m = doc.descendant_for_byte_range(pos, info[6])
                if m.has_error or m.type not in [
                    "method_declaration",
                    "constructor_declaration",
                ]:
                    skip.append(dict(**meta, reason="parse"))
                    continue
                try:
                    p = project(m.child_by_field_name("body"), tags)
                except ValueError as exc:
                    skip.append(dict(**meta, reason=str(exc)))
                    continue
                groups = by(obs, "event")
                # An event with multiple best matches is one observation with alternatives.
                observed = [
                    sorted({s["sig"] for s in groups[e]}) for e in sorted(groups)
                ]
                saved.append(dict(**meta, program=p, observed=observed))
        db.close()
        print(repo, len(saved), len(skip), flush=True)
    write("machine_excluded.csv", skip)
    with gzip.GzipFile(str(AD / "programs.jsonl.gz"), "wb", mtime=0) as f:
        for record in saved:
            f.write((json.dumps(record, separators=(",", ":")) + "\n").encode())


def evaluate():
    out = []
    cap = []
    with gzip.open(AD / "programs.jsonl.gz") as f:
        for row in map(json.loads, f):
            p = row.pop("program")
            obs = row.pop("observed")
            fsm = build(p)
            m = Machine(fsm)
            try:
                valid = reference(p, 6)
                found = m.language(6)
            except OverflowError:
                cap.append(dict(**row, reason="over_4096"))
                continue
            mutations = set()
            for u in valid:
                if len(u) > 5:
                    continue
                for xs in mutate(u, m.labels).values():
                    mutations.update(xs)
            # Structural controls: distinguish illegal words from valid alternate paths.
            neg = mutations - valid

            def feasible(mode):
                states = m.start if mode == "full" else m.live
                for choices in obs:
                    states = set().union(*(m.advance(states, x) for x in choices))
                    if mode == "partial":
                        states = m.close(states)
                return int(bool(states & (m.end if mode == "full" else m.accepting)))

            out.append(
                dict(
                    **row,
                    loop=int('"w"' in json.dumps(p)),
                    branch=int('"i"' in json.dumps(p)),
                    states=len(fsm.states),
                    edges=len(fsm.transitions),
                    valid=len(valid),
                    miss=len(valid - found),
                    added=len(found - valid),
                    mutants=len(mutations),
                    valid_again=len(valid & mutations),
                    false_accept=len(neg & found),
                    full=feasible("full"),
                    fragment=feasible("fragment"),
                    partial=feasible("partial"),
                )
            )
    write("machine_apache.csv", out)
    (AD / "machine_cap.json").write_text(json.dumps(cap) + "\n")
    print(
        len(out),
        len(cap),
        len({(r["sha"], r["byte"]) for r in out}),
        len(set(r["issue"] for r in out)),
    )
    print(Counter(r["repo"] for r in out))
    for pop in [out, [r for r in out if r["events"] >= 2]]:
        print(
            len(pop),
            {
                k: sum(r[k] for r in pop)
                for k in "loop branch valid miss added mutants valid_again false_accept full fragment partial".split()
            },
        )


if __name__ == "__main__":
    if "--build" in sys.argv:
        source()
    evaluate()
