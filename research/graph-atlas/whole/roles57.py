"""Publish only thirteen directly edited method coordinates from the opened panels."""
import argparse
import csv
from hashlib import file_digest, sha256
from itertools import groupby
import lzma
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from whole.fit_audit import ROOT, indexed, save, table

EXPECTED = {
    "twentieth": {"GUACAMOLE-942": 1, "HAWQ-1215": 3},
    "twentyfirst": {"SENTRY-169": 2, "SENTRY-1265": 3, "STRATOS-362": 1,
                    "STRATOS-849": 1, "STRATOS-956": 2},
}


def recover(wave, path):
    folder = ROOT / wave
    files = (folder / "export.sha256").read_text().splitlines()
    expected, = [r.split()[0] for r in files if r.endswith("/methods.tsv.xz")]
    with path.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == expected
    cases = EXPECTED[wave]
    methods = {k: {} for k in cases}
    for r in table(folder / "evaluation/edits.csv"):
        k, i = r["issue"], r["id"]
        if k in cases:
            assert i.isdecimal() and i not in methods[k]
            methods[k][i] = r
    assert {k: len(v) for k, v in methods.items()} == cases
    body = indexed(table(folder / "body.csv"))
    scores = table(folder / "receipts.csv")
    orders = indexed([r for r in scores if r["model"] == "registered"])
    assert orders.keys() == body.keys()
    for r in scores:
        assert r["candidate_order"] == body[r["issue"]]["order"]
    seen = set()
    targets, proof = [], []
    with lzma.open(path, "rt", encoding="utf-8", newline="") as src:
        reader = csv.reader(src, delimiter="\t")
        assert next(reader)[:4] == ["issue", "id", "method", "production"]
        for k, rows in groupby(reader, lambda r: r[0]):
            assert k not in seen
            seen.add(k)
            h = sha256()
            selected = []
            for n, r in enumerate(rows, 1):
                h.update(("\t".join(r[:3]) + "\n").encode())
                if k not in cases or r[1] not in methods[k]:
                    continue
                edit = methods[k].pop(r[1])
                assert n == int(r[1]) <= int(orders[k]["methods"])
                assert (edit["production"], edit["role"]) == (r[3], r[15])
                span = re.fullmatch(r"(.+\.java):(\d+)-(\d+) (.+)", r[2])
                assert span and 0 < int(span[2]) <= int(span[3])
                selected.append(dict(wave=wave, issue=k, id=r[1], method=r[2]))
            assert h.hexdigest() == orders[k]["candidate_order"] == body[k]["order"]
            assert n == int(orders[k]["pool"]) == int(body[k]["rows"])
            if k in cases:
                assert not methods[k] and len(selected) == cases[k]
                targets.extend(selected)
                proof.append(dict(wave=wave, issue=k, parent=body[k]["parent"], pool=n,
                                  export=expected, order=h.hexdigest(), edits=len(selected),
                                  selected=sha256("".join(
                                      f"{k}\t{r['id']}\t{r['method']}\n" for r in selected
                                  ).encode()).hexdigest()))
    assert seen == body.keys() and len(proof) == len(cases)
    return targets, proof


def public(out):
    rows = table(out / "methods.csv")
    proof = table(out / "proofs.csv")
    assert len(rows) == 13 and len(proof) == 7
    for wave, wanted in EXPECTED.items():
        src = ROOT / wave
        body = indexed(table(src / "body.csv"))
        direct = {(e["issue"], e["id"]) for e in table(src / "evaluation/edits.csv")
                  if e["issue"] in wanted}
        data = [r for r in rows if r["wave"] == wave]
        assert len(data) == len(direct) == sum(wanted.values())
        assert {(r["issue"], r["id"]) for r in data} == direct
        refs = indexed([r for r in proof if r["wave"] == wave])
        assert wanted.keys() == refs.keys()
        checks = (src / "export.sha256").read_text().splitlines()
        for k, n in wanted.items():
            ref = refs[k]
            assert ref["export"] + f"  whole/results/{wave}/methods.tsv.xz" in checks
            assert ref["order"] == body[k]["order"] and ref["parent"] == body[k]["parent"]
            assert ref["pool"] == body[k]["rows"] and int(ref["edits"]) == n
            selected = "".join(f"{k}\t{r['id']}\t{r['method']}\n" for r in data if r["issue"] == k)
            assert sha256(selected.encode()).hexdigest() == ref["selected"]
        print(wave, len(wanted), "reports", len(direct), "direct IDs")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exports", type=Path, nargs="*")
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    out = ROOT / "roles57"
    assert __debug__
    if args.public:
        assert not args.exports and not args.verify
        public(out)
        return
    assert len(args.exports) == 2 and args.verify == out.is_dir()
    results = [recover(w, path) for w, path in zip(EXPECTED, args.exports, strict=True)]
    assert [len(x[0]) for x in results] == [4, 9]
    out.mkdir(exist_ok=True)
    for name, parts in zip(("methods", "proofs"), zip(*results, strict=True), strict=True):
        dest = out / (name + ".csv")
        assert dest.is_file() == args.verify
        rows = [r for part in parts for r in part]
        save(dest, rows)
        with TemporaryDirectory() as work:
            fresh = Path(work) / dest.name
            save(fresh, rows)
            assert fresh.read_bytes() == dest.read_bytes()
        print(name, len(rows), sha256(dest.read_bytes()).hexdigest())

    public(out)


if __name__ == "__main__":
    main()
