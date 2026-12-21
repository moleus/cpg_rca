"""Measure whether repeated method names crowd out stronger explanations."""

import sys
from collections import Counter
from pathlib import Path

import choice
import numpy as np

units = ("file", "pair", "name", "directory")


def groups(keys):
    ids = [{} for _ in units]
    table = []
    for key in keys:
        path, tail = key.rsplit(":", 1)
        name = tail.split(" ", 1)[1]
        parts = (path, (path, name), name, path.rpartition("/")[0])
        table.append(
            [
                index.setdefault(x, len(index))
                for index, x in zip(ids, parts, strict=True)
            ]
        )
    return np.array(table).T


def contrast(scores, ranks, ids):
    best = np.full(ids.max() + 1, -np.inf)
    np.maximum.at(best, ids, scores)
    follower = scores < best[ids]
    order = np.argsort(ranks)
    seq = ranks[order]
    for keep in (0, 5):
        behind = follower & (ranks > keep)
        n = len(scores)
        vector = ranks + n * behind
        right = np.argsort(vector)
        starts = np.searchsorted(vector[right], vector)
        worst = np.searchsorted(vector[right], vector, side="right")
        lower = behind[order].cumsum()[seq - 1]
        assert np.array_equal(
            worst[order], np.where(behind[order], n - behind.sum() + lower, seq - lower)
        )
        assert np.all(worst[ranks <= keep] == ranks[ranks <= keep])
        assert (starts < worst).all() and worst.max() == n
        yield keep, worst


def measure(keys, scores, target):
    assert (
        len(keys) == len(scores) == len(target)
        and np.isfinite(scores).all()
        and target.any()
    )
    ranks = choice.worst(scores)
    base = int(ranks[target].min())
    assert base == choice.place(scores, target)
    top = ranks <= 10
    for u, ids in zip(units, groups(keys), strict=True):
        counts = Counter(ids[top])
        for keep, worst in contrast(scores, ranks, ids):
            selected = worst <= 10
            rank = int(worst[target].min())
            assert selected.sum() <= 10
            if len(counts) == 10:
                assert np.array_equal(selected, top)
            yield {
                "unit": u,
                "keep": keep,
                "base": base,
                "rank": rank,
                "before": int(top.sum()),
                "after": int(selected.sum()),
                "distinct": len(counts),
                "largest": max(counts.values(), default=0),
                "touched": int(bool(set(ids[target]) & counts.keys())),
                "retained": int((selected & top).sum()),
                "rescued": int((selected & ~top & target).sum()),
                "displaced": int((top & ~selected & target).sum()),
            }


def replay():
    datasets = {w: choice.catalog(w) for w in choice.WAVES}
    choice.separate(datasets.values())
    records = []
    for wave, data in datasets.items():
        for ref, rows, prior, _, y, _, _ in choice.stream(wave, data, True):
            assert y.sum() == int(ref["gold"])
            supplier = np.array(
                [r[15] == "0" and r[3] == "1" and r[23] == "1" for r in rows]
            )
            for model, v in [
                ("initialized", prior),
                ("supplied", prior + 0.25 * supplier),
            ]:
                for record in measure([r[2] for r in rows], v, y):
                    assert record["base"] == int(ref[model])
                    records.append(
                        dict(
                            wave=wave,
                            issue=ref["issue"],
                            repo=ref["repo"],
                            outside=ref["outside"],
                            unique=ref["unique"],
                            pool=len(rows),
                            model=model,
                            **record,
                        )
                    )
    assert len(records) == 232 * 2 * len(units) * 2
    return records


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    choice.save(Path(sys.argv[1]), replay())
