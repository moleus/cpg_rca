"""Recompute graph candidates without knowing the logging class, severity or header."""

import json, sys
from scope import TMP, ROOTS, cases, tree, read, write, groups, load, labels, targets
from views import parse, severe
from routing import route_case, Resolver
from study import choose, combine
from compare import first, display

STORE = TMP / "neutral"
TAGS = [
    "anchor",
    "caller",
    "flow",
    "nearest",
    "value",
    "guard",
    "extended",
    "all",
    "argument",
    "param_caller",
]


def extract():
    STORE.mkdir(exist_ok=True)
    for repo in ROOTS:
        matches = json.loads((TMP / (repo + ".matches")).read_text())
        engine = Resolver(repo)
        for c in cases(repo):
            k = c["key"]
            dest = STORE / (k + ".json")
            if not dest.exists():
                result = route_case(engine, c, matches[k], None, neutral=True)
                dest.write_text(json.dumps(result, separators=(",", ":")))
        print(repo, "done", file=sys.stderr, flush=True)
        for func in [engine.blob, engine.hits, engine.local]:
            func.cache_clear()
        engine.con.close()
        engine.index.close()


def evaluate():
    data = labels()
    lex = load()
    weak = load("payload")
    logs = json.loads((TMP / "logs.json").read_text())
    sections = {}
    for r in read("parts.csv"):
        sections.setdefault(r["issue"], set()).add(int(r["event"]))
    output = []
    for c in cases():
        k = c["key"]
        paths = {p: i for i, p in enumerate(tree(c))}
        truth = targets(data[k], paths)
        rows = json.loads((STORE / (k + ".json")).read_text())
        pick = severe([parse(s) for s in logs[k]])
        matched = [r for r in rows if r["event"] in sections.get(k, set())]
        for name, base, records in [
            ("body", lex[k]["body"], rows),
            ("single", lex[k]["single_body"], [r for r in rows if r["event"] == pick]),
            ("aligned", weak[k]["aligned"], matched),
            ("literal", weak[k]["literal"], matched),
        ]:
            # For 'literal', the template was identified using the original body. This
            # probes a known-template scenario rather than a parser of redacted text.
            _, signals = choose(records)
            output.append(
                dict(
                    issue=k,
                    repo=c["repo"],
                    split=c["split"],
                    view=name,
                    sites=len(records),
                    bm25=first(base, truth),
                    **{m: first(combine(base, signals[m]), truth) for m in TAGS},
                )
            )
    write("blind.csv", output)


def report():
    for split, data in groups(read("blind.csv")):
        for name in ["body", "single", "aligned", "literal"]:
            sub = [r for r in data if r["view"] == name]
            print(split, name, "covered", sum(int(r["sites"]) > 0 for r in sub))
            display(sub, ["bm25", *TAGS], "anchor")


if __name__ == "__main__":
    if "--extract" in sys.argv:
        extract()
    if "--evaluate" in sys.argv:
        evaluate()
    if "--extract" not in sys.argv:
        report()
