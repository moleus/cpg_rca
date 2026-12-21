"""Historical ablations only. Keep roots, priors, graph, weights and pools fixed."""

import hashlib
import sys
from collections import Counter
from pathlib import Path

import body_rank
import choice
import numpy as np
import transfer
from body_signal import row_hash
from fourteenth_tables import sign
from threadpoolctl import threadpool_limits
from verify_transfer_lab import archive, index, read

WAVE = "fourteenth"
# Check the cache layout independently of the source projection.
VIEWS = (
    "available",
    "first_log",
    "first_frame",
    "no_frames",
    "no_headers",
    "logs_only",
    "one_log_only",
    "no_logs",
    "empty",
)
MODELS = ("body_mass", "body_boundary", "fusion")
ROOT = choice.ROOT
DEST = ROOT / "body-clipping"


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def summarize(rows):
    for model in MODELS:
        for view in VIEWS:
            group = [r for r in rows if r["model"] == model and r["view"] == view]
            assert len(group) == len({r["issue"] for r in group}) == 79
            blocks = Counter()
            for r in group:
                blocks[r["repo"]] += r["hit_delta"]
            assert len(blocks) == 8
            yield {
                "model": model,
                "view": view,
                "n": len(group),
                "input_changed": sum(r["input_changed"] for r in group),
                "features_changed": sum(r["features_changed"] for r in group),
                "rank_up": sum(r["rank"] < r["available"] for r in group),
                "rank_down": sum(r["rank"] > r["available"] for r in group),
                "top1": sum(r["rank"] == 1 for r in group),
                "top10": sum(r["rank"] <= 10 for r in group),
                "gains": sum(r["hit_delta"] > 0 for r in group),
                "losses": sum(r["hit_delta"] < 0 for r in group),
                "mrr30": sum(1 / r["rank"] for r in group if r["rank"] <= 30)
                / len(group),
                "p_project": sign(blocks),
            }


def run(cache):
    weights = transfer.models(WAVE)
    baseline = index(ROOT / "transfer" / "development.csv")
    stats = index(ROOT / "body" / WAVE / "source.csv")
    assert set(baseline) == set(stats) == {p.stem for p in cache.glob("*.npz")}
    cuts = {
        (r["issue"], r["model"]): r for r in read(ROOT / "transfer" / "cutoffs.csv")
    }
    assert len(cuts) == 79 * 8
    results = []
    for ref, rows, prior, _, y, _, _ in choice.stream(WAVE, choice.catalog(WAVE), True):
        k = ref["issue"]
        base = baseline.pop(k)
        assert base["repo"] == ref["repo"] and y.sum() == int(base["gold"]) > 0
        order = row_hash(rows)
        with np.load(cache / (k + ".npz"), allow_pickle=False) as data:
            assert tuple(data["names"]) == VIEWS
            assert str(data["order"]) == stats[k]["order"] == order
            values = data["scores"]
            counts = data["counts"]
        assert values.shape == (len(VIEWS), len(rows), 5)
        assert counts.shape == (len(VIEWS), 4) and np.all(counts <= counts[0])
        assert (
            values.dtype == np.dtype("<f4")
            and np.all(values >= 0)
            and np.all(values <= values[0])
        )
        assert digest(values[0]) == stats[k]["signals"] and not values[-1].any()
        original = transfer.predict(rows, values[0].astype(float), weights)
        for arm, vec in original.items():
            saved = cuts.pop((k, arm))
            assert saved["order"] == order and saved["scores"] == digest(
                vec.astype("<f8")
            )
            assert int(saved["rank"]) == int(base[arm]) == choice.place(vec, y)
        fixed = sum(1 / (10 + choice.worst(original[m])) for m in ("supplied", "mass"))
        for view, terms, obs in zip(VIEWS, values, counts, strict=True):
            fields, x = body_rank.features(rows, prior, terms.astype(float))
            scores = {}
            for arm in MODELS[:2]:
                keys, beta = weights[arm]
                assert keys == fields
                scores[arm] = x @ beta
            scores["fusion"] = fixed + 1 / (10 + choice.worst(scores["body_boundary"]))
            for arm, vec in scores.items():
                if view == "available" or np.array_equal(terms, values[0]):
                    assert np.array_equal(original[arm], vec)
                best = int((vec >= vec[y].max()).sum())
                previous = int(base[arm])
                assert 0 < best <= len(rows) and best == choice.place(vec, y)
                threshold = np.partition(vec, -10)[-10]
                results.append(
                    {
                        "issue": k,
                        "repo": ref["repo"],
                        "model": arm,
                        "view": view,
                        "logs": obs[0],
                        "headers": obs[1],
                        "frames": obs[2],
                        "points": obs[3],
                        "input_changed": int(any(obs != counts[0])),
                        "features_changed": int(not np.array_equal(terms, values[0])),
                        "features": digest(terms),
                        "scores": digest(vec.astype("<f8")),
                        "first": 1 + int((vec > threshold).sum()),
                        "last": int((vec >= threshold).sum()),
                        "available": previous,
                        "rank": best,
                        "hit_delta": int(best <= 10) - int(previous <= 10),
                    }
                )
        print(k, len(baseline), flush=True)
    assert not baseline and not cuts and len(results) == 79 * len(VIEWS) * len(MODELS)
    DEST.mkdir(parents=True, exist_ok=True)
    archive(DEST / "cases.csv", results)
    archive(DEST / "summary.csv", list(summarize(results)))
    archive(DEST / "changes.csv", [r for r in results if r["hit_delta"]])


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(1):
        run(Path(sys.argv[1]))
