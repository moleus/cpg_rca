"""Reconcile the archived priors, then rank every declaration before revealing the edits."""

import csv
import gzip
import hashlib
import lzma
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np

from atlas import alternative_run as ar
from atlas.alternative_original import cap, receipt, search
from atlas.alternative_primary import BASE, WAVES, primary, tables
from atlas.alternative_sites import RESULT, classify, csvout, read, reconcile, tsvout

sys.path.insert(0, str(Path("whole").resolve()))
from fourteenth_tables import sign
from ninth_replay import audit

names = (
    "initialized",
    "supplied",
    "unchecked",
    "checked",
    "walk24",
    "walk",
    "pair",
    "union",
    "pair_distance",
    "pair_value",
    "pair_noncaller",
)
old = ("initialized", "supplied", "unchecked", "checked")
empty = (-1, 0, 0, "")


def rows(path):
    with gzip.open(path, "rt") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def groups(wave, select):
    with lzma.open(BASE / wave / "methods.tsv.xz", "rb") as f:
        header = f.readline().decode().strip().split("\t")
        indices = {k: i for i, k in enumerate(header)}
        assert header[15:20] == [
            "all_role",
            "all_values",
            "all_receiver",
            "all_deep_values",
            "all_deep_receiver",
        ]
        for query, lines in groupby(f, lambda b: b.split(b"\t", 1)[0].decode()):
            if query not in select:
                continue
            yield (
                query,
                indices,
                [line.decode().rstrip("\n").split("\t") for line in lines],
            )


def original(work, wave, k, indices, batch, targets, ref):
    work = (
        work / ("prospective" if wave == "ninth" else "prospective-" + wave) / "prior"
    )
    initial = rows(work / (k + "-features.tsv.gz"))
    raw = {x["method"]: x["initialized"] for x in initial}
    assert len(raw) == len(initial) == int(ref["prior"])
    assert targets == {x["method"] for x in rows(work / (k + "-targets.tsv.gz"))}
    assert len(targets) == int(ref["gold"])
    assert int(ref["pool"]) == len(batch)
    assert set(raw) <= {r[2] for r in batch}
    digest = hashlib.sha256()
    for i, r in enumerate(batch, 1):
        assert r[4] == raw.get(r[2], "")
        if i <= int(ref["declarations"]):
            assert int(r[1]) == i
            digest.update(f"R\t{i}\t{r[2]}\t{r[15]}\t{r[3]}\n".encode())
        else:
            assert r[1].startswith("u") and r[2] in raw
    audit(batch, indices, targets, ref, "all")
    return digest.hexdigest()


def validate(work, folder):
    result = []
    for w in WAVES:
        ids = set(primary(w))
        refs = {r["issue"]: r for r in tables(w)}
        labels = defaultdict(set)
        for t in rows(BASE / w / "targets.tsv.gz"):
            labels[t["issue"]].add(t["method"])
        for k, indices, batch in groups(w, ids):
            r = refs[k]
            h = original(work, w, k, indices, batch, labels[k], r)
            result.append(
                {
                    "wave": w,
                    "issue": k,
                    **{
                        v: r[v]
                        for v in (
                            "repo",
                            "gold",
                            "mapped",
                            "prior",
                            "declarations",
                            "pool",
                            "initialized",
                            "supplied",
                        )
                    },
                    "inventory_sha": h,
                }
            )
            ids.remove(k)
        assert not ids
        print(
            "verified priors, edits and historical ranks",
            w,
            len(primary(w)),
            flush=True,
        )
    assert len(result) == 232
    csvout(folder / "baseline.csv", result)


def applicable(v, limit, check):
    d, f, _, _ = v
    return d > 0 and (not limit or d <= 24) and (not check or not f & 4)


def formula(v, r, limit=False, check=False):
    if applicable(v, limit, check):
        if v[1] & 2:
            return 0.25
        if v[1] & 1:
            return 0.10
    return 0.32 / (3 + r[0]) if applicable(r, limit, check) else 0.0


def evaluate_candidates(batch, paths, pair, owners):
    # No target, edit or previous rank argument enters scoring.
    a = np.empty((len(batch), len(names)))
    exposed = Counter()
    for idx, row in enumerate(batch):
        i = int(row[1]) if row[1].isdecimal() else 0
        value, receiver, cv, cr, pv, pr, uv, ur = [
            paths.get((j, i), empty) for j in range(8)
        ]
        role, d, e, deep_v, deep_r = map(int, row[15:20])
        assert (value[0], receiver[0]) == (deep_v, deep_r)
        assert (cap(deep_v), cap(deep_r)) == (d, e)
        if d > 0:
            assert (int(row[22]), int(row[23])) == (value[1] & 1, (value[1] >> 1) & 1)
        if not pair:
            assert pv == pr == uv == ur == empty
        score = float(row[4] or 0)
        a[idx] = score
        if role or row[3] != "1":
            continue
        for label, raw, walk in (("v", value, cv), ("r", receiver, cr)):
            assert walk[0] < 0 or 0 < raw[0] <= walk[0]
            if raw[0] > 0 and not raw[1] & 4:
                assert raw[0] == walk[0]
            exposed[label + "_first"] += applicable(raw, True, True)
            exposed[label + "_walk24"] += applicable(walk, True, False)
            exposed[label + "_walk"] += walk[0] > 0
            exposed[label + "_repeat"] += bool(walk[1] & 8)
        first = formula(value, receiver, True, True)
        walk = formula(cv, cr)
        paired = formula(pv, pr) if pair else walk
        union = formula(uv, ur) if pair else walk
        distance = 0.32 / (3 + pr[0]) if pr[0] > 0 else 0.0
        pure = 0.32 / (3 + pv[0]) if pv[0] > 0 else 0.0
        a[idx, 1:] += (
            0.25 * int(row[23]),
            formula(value, receiver, True),
            first,
            formula(cv, cr, True),
            walk,
            paired,
            union,
            distance,
            pure,
            distance if i not in owners else 0.0,
        )
    assert np.isfinite(a).all()
    return a, exposed


def rank(w, k, ref, batch, targets, scores, roots, exposed, registered):
    freq = Counter(r[2] for r in batch)
    match = np.array([r[2] in targets and freq[r[2]] == 1 for r in batch])
    assert len(batch) == int(ref["pool"]) and match.sum() == int(ref["mapped"])
    frozen = {
        "wave": w,
        "issue": k,
        "repo": ref["repo"],
        "pool": len(batch),
        "gold": len(targets),
        "mapped": int(match.sum()),
        "pair_roots": len(roots),
    }
    scores_out = []
    detail = []
    status = dict(frozen)
    ranks = np.empty_like(scores, dtype=np.int64)
    for j, name in enumerate(names):
        s = scores[:, j]
        y = np.sort(s)
        ranks[:, j] = len(s) - np.searchsorted(y, s)
        threshold = y[-10]
        above = len(s) - np.searchsorted(y, threshold, "right")
        through = len(s) - np.searchsorted(y, threshold)
        assert 0 <= above < 10 <= through
        best = float(s[match].max()) if match.any() else None
        index = np.flatnonzero(match & (s == best))[0] if best is not None else -1
        worst = int(ranks[index, j]) if index >= 0 else 0
        optimistic = int((s > best).sum()) + 1 if index >= 0 else 0
        status[name] = worst
        if name in ("initialized", "supplied"):
            assert int(ref[name]) == worst
        if w == "fourteenth" and name in old:
            assert int(registered[k][name]) == worst, (
                k,
                name,
                worst,
                registered[k][name],
            )
        scores_out.append(
            {
                "wave": w,
                "issue": k,
                "model": name,
                "best_id": batch[index][1] if index >= 0 else "",
                "rank": worst,
                "best_tie_rank": optimistic,
                "best_score": best if best is not None else "",
                "tenth_score": threshold,
                "tenth_first": above + 1,
                "tenth_last": through,
                "tenth_tie": through - above,
                "bonuses": int((s > scores[:, 0]).sum()),
                "edit_bonuses": int((s[match] > scores[match, 0]).sum()),
                "up_vs_checked": int((s > scores[:, 3]).sum()),
                "down_vs_checked": int((s < scores[:, 3]).sum()),
            }
        )
    for i in np.flatnonzero(match | (ranks <= 10).any(axis=1)):
        detail.append(
            {
                "issue": k,
                "id": batch[i][1],
                "method": batch[i][2],
                "edit": int(match[i]),
                "production": batch[i][3],
                "role": batch[i][15],
                **{name + "_score": scores[i, j] for j, name in enumerate(names)},
                **{name: int(ranks[i, j]) for j, name in enumerate(names)},
            }
        )
    return status | dict(exposed), scores_out, detail


def populations(rows):
    for name, waves in (
        ("historical", WAVES[:-1]),
        ("fourteenth", WAVES[-1:]),
        ("combined", WAVES),
    ):
        yield name, [r for r in rows if r["wave"] in waves]
    for w in WAVES:
        wave = [r for r in rows if r["wave"] == w]
        if w != "fourteenth":
            yield w, wave
        for repo in sorted({r["repo"] for r in wave}):
            yield w + "/" + repo, [r for r in wave if r["repo"] == repo]
    for group, waves in (("historical", WAVES[:-1]), ("fourteenth", WAVES[-1:])):
        for indicator in (False, True):
            yield (
                group + ("/exact" if indicator else "/no_exact"),
                [
                    r
                    for r in rows
                    if r["wave"] in waves and bool(r["pair_roots"]) == indicator
                ],
            )


def summarize(results, thresholds):
    summary = []
    paired = []
    ties = {(r["issue"], r["model"]): r for r in thresholds}
    for group, rows in populations(results):
        for name in names:
            ranks = [r[name] for r in rows]
            marks = [ties[r["issue"], name] for r in rows]
            rr = sum(1 / x for x in ranks if 1 <= x <= 30)
            summary.append(
                {
                    "group": group,
                    "reports": len(rows),
                    "projects": len({r["repo"] for r in rows}),
                    "model": name,
                    **{
                        f"top{i}": sum(1 <= n <= i for n in ranks)
                        for i in (1, 3, 10, 30)
                    },
                    "mrr30": rr / len(rows) if rows else "",
                    "ties_at_boundary": sum(t["tenth_last"] > 10 for t in marks),
                    "optimistic10": sum(1 <= t["best_tie_rank"] <= 10 for t in marks),
                    "bonuses": sum(t["bonuses"] for t in marks),
                    "edit_bonuses": sum(t["edit_bonuses"] for t in marks),
                }
            )
            for baseline in (
                "initialized",
                "supplied",
                "unchecked",
                "checked",
                "walk24",
                "walk",
            ):
                if baseline == name:
                    continue
                changes = Counter()
                gain = loss = up = down = 0
                for r in rows:
                    x, y = r[baseline], r[name]
                    up += 0 < y < x
                    down += 0 < x < y
                    delta = int(1 <= y <= 10) - int(1 <= x <= 10)
                    gain += delta == 1
                    loss += delta == -1
                    changes[r["repo"]] += delta
                paired.append(
                    {
                        "group": group,
                        "reports": len(rows),
                        "reference": baseline,
                        "model": name,
                        "gain": gain,
                        "loss": loss,
                        "net": gain - loss,
                        "rank_up": up,
                        "rank_down": down,
                        "informative": sum(bool(x) for x in changes.values()),
                        "p_project": sign(changes),
                    }
                )
    return summary, paired


def main():
    with (RESULT / "baseline.csv").open() as f:
        baseline = {r["issue"]: r for r in csv.DictReader(f)}
    registered = {
        r["issue"]: r for r in tables("fourteenth", "site-cases") if r["view"] == "all"
    }
    cases = []
    thresholds = []
    selected = []
    receipts = []
    pairs = ar.pairs(False)
    with lzma.open(RESULT / "walks.tsv.xz", "wt", preset=3) as out:
        out.write("issue\tchannel\tid\tdistance\tflags\tstart\n")
        for w in WAVES:
            refs = {r["issue"]: r for r in tables(w)}
            targets = defaultdict(set)
            for r in rows(BASE / w / "targets.tsv.gz"):
                targets[r["issue"]].add(r["method"])
            chosen = set(primary(w))
            for k, indices, batch in groups(w, chosen):
                ref = refs[k]
                data = read(ar.out / w, k)
                assert data["inventory_sha"] == baseline[k]["inventory_sha"]
                assert (
                    ref["digest"] == data["stats"]["digest"]
                    and data["manifest"] == ref["manifest"]
                )
                reconcile(data, read(ar.out / "syntax" / w, k))
                _, roots = classify(k, pairs[k], data, True)
                owners = {c[1] for c in data["calls"] if c[5] in roots}
                paths = search(data, ar.out / w)
                assert all(1 <= m <= int(ref["declarations"]) for j, m in paths)
                a, exposed = evaluate_candidates(batch, paths, bool(roots), owners)
                status, cutoff, detail = rank(
                    w, k, ref, batch, targets[k], a, roots, exposed, registered
                )
                for (j, m), (d, f, v, _) in sorted(paths.items()):
                    out.write(f"{k}\t{j}\t{m}\t{d}\t{f}\t{v}\n")
                receipts.append(receipt(w, data))
                cases.append(status)
                thresholds.extend(cutoff)
                selected.extend(detail)
                chosen.remove(k)
            assert not chosen
            print("compared", w, len(cases), flush=True)
    assert len(cases) == 232 and len(thresholds) == len(names) * 232
    summary, paired = summarize(cases, thresholds)
    for name, output in (
        ("cases", cases),
        ("thresholds", thresholds),
        ("graphs", receipts),
        ("scores", summary),
        ("paired", paired),
    ):
        csvout(RESULT / (name + ".csv"), output)
    tsvout(RESULT / "top-and-edits.tsv.gz", selected)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        validate(Path(sys.argv[1]), RESULT)
    else:
        main()
