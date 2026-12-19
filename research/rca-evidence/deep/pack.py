"""Portable candidate bundle with labels separated from ranking inputs. Run both scopes."""

import gzip, json
from contextlib import contextmanager
from scope import TMP, ROOTS, cases, tree, load, labels, targets
from method_test import order
from methods import table
from study import raw


@contextmanager
def output(name):
    with (
        open(name + ".jsonl.gz", "wb") as f,
        gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0, compresslevel=7) as z,
    ):

        def add(value):
            z.write(
                (
                    json.dumps(value, separators=(",", ":"), ensure_ascii=False) + "\n"
                ).encode()
            )

        yield add


def generate():
    data = labels()
    lexical = load()
    gold = json.loads((TMP / "changed.json").read_bytes())
    # No gold-only paths or file counts in the feature sparse map.
    with output("features") as inputs, output("answers") as answers:
        for repo in ROOTS:
            ranks = table(TMP / ("methods-" + repo + ".tsv"))
            writers = json.loads((TMP / (repo + ".fields")).read_bytes())
            for c in cases(repo):
                k = c["key"]
                files = tree(c)
                names = list(files)
                indexes = {p: i for i, p in enumerate(names)}
                available = set()
                sites = raw(k)
                for r in sites:
                    available.add(r["anchor"][0])
                    for values in r["routes"].values():
                        available.update(f for f, b, v in values)
                methods = {}
                for mode in (
                    "named",
                    "plain",
                    "within",
                    "body",
                    "masked",
                    "severe",
                    "literal",
                    "residue",
                ):
                    d = order(ranks[k][mode])
                    available.update(i for i, b in d)
                    methods[mode] = [[f, b, n] for (f, b), n in sorted(d.items())]
                text = {}
                for mode in (
                    "full",
                    "body",
                    "header",
                    "masked",
                    "error_only",
                    "first",
                    "last",
                    "severe",
                ):
                    d = lexical[k][mode]
                    available.update(d)
                    text[mode] = sorted(d.items())
                evidence = writers[k][1]
                for vals in evidence.values():
                    available.update(f for f, b, v in vals)
                inputs(
                    dict(
                        issue=k,
                        repo=repo,
                        split=c["split"],
                        parent=c["parent"],
                        file_count=len(files),
                        method_count=int(ranks[k]["n"]),
                        paths={i: names[i] for i in sorted(available)},
                        files=text,
                        methods=methods,
                        sites=sites,
                        fields=evidence,
                    )
                )
                correct = sorted(targets(data[k], indexes))
                answers(
                    dict(
                        issue=k,
                        fix=data[k]["fix"],
                        files=[[i, names[i]] for i in correct],
                        methods=[
                            [indexes[p], b, lo, hi, name, code]
                            for p, b, lo, hi, name, code in gold[k]
                        ],
                    )
                )
            print(repo, flush=True)


if __name__ == "__main__":
    generate()
