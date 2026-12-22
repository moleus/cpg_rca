"""Replay complete orders with a fixed prefix, retaining every unreachable candidate."""
import argparse
import lzma
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np

from whole import order21, reach52
from whole.choice import worst
from whole.constraint_audit42 import BASES, WAVES
from whole.fit_audit import ROOT, indexed, save, table

DEST = ROOT / "prefix56"
SIGNALS = ROOT / "constraints42"
MASKS = ("data", "dataShift", "calls", "farData")


def digest(v):
    return sha256(v.astype("<i4").tobytes()).hexdigest()


def order(base, mask, keep):
    assert 0 <= keep <= 10 and mask.dtype == bool
    preferred = (base <= keep) | mask
    position = worst(preferred.astype("<i8") * len(base) - base)
    locked = base <= keep
    assert np.array_equal(position[locked], base[locked])
    return position


def common(base, marks):
    assert len(base) == len(marks) and marks.min() >= 0 and marks.max() <= 4
    freq = np.where(marks > 0, np.count_nonzero(marks), len(base))
    return worst(-(base.astype("<i8") + 5) * freq * np.right_shift(16, marks.astype("<i8")))


def predict(depths, ranks, evidence=None):
    n, m = len(ranks["registered"]), depths.shape[1]
    assert 0 < m <= n and depths.shape == (2, m)
    assert np.all((depths == -1) | (depths > 0))
    call, data = np.pad(depths, ((0, 0), (0, n - m)), constant_values=-1)
    reached = data > 0
    far = (call < 0) | (call >= 3)
    shifted = np.concatenate((np.roll(reached[:m], m // 2), reached[m:]))
    masks = (reached, shifted, call > 0, far & reached)
    out = {}
    for key in BASES:
        ref = ranks[key].astype("<i8")
        assert ref.shape == (n,) and np.array_equal(worst(-ref), ref)
        out[key] = ref
        for keep in (0, 5, 8):
            out[f"{key}_data{keep}"] = order(ref, reached, keep)
        for label, mask in zip(MASKS[1:], masks[1:], strict=True):
            out[f"{key}_{label}5"] = order(ref, mask, 5)
    if evidence is not None:
        marks, rot = evidence
        r = common(out["distant"], marks)
        out.update(common=r, common5=order(r, reached, 5),
                   commonShift5=order(common(out["distant"], rot), shifted, 5))
    return {k: v.astype("<i4") for k, v in out.items()}


def load_signals(wave):
    path = SIGNALS / f"{wave}-active.xz"
    receipt = table(SIGNALS / f"{wave}-receipts.csv")
    active = [r for r in receipt if r["rules"]]
    result = {}
    if active:
        with lzma.open(path, "rb") as f:
            for r in active:
                n = int(r["pool"])
                key = r["issue"]
                for arm in BASES:
                    assert sha256(f.read(4 * n)).hexdigest() == r[arm]
                raw = [f.read(n) for _ in range(2)]
                for b, a in zip(raw, ("signal", "control"), strict=True):
                    assert len(b) == n and sha256(b).hexdigest() == r[a]
                result[key] = tuple(np.frombuffer(b, "u1") for b in raw)
            assert not f.read(1)
    return indexed(receipt), result


def stream(wave, lab):
    if wave == "twentyfirst":
        yield from order21.arrays()
    elif wave == "twentieth":
        yield from reach52.older()
    else:
        from atlas import state_replay as st
        inv = {r["issue"]: r for r in table(st.SRC / "inventory.csv") if r["wave"] == wave}
        for issue, _, _, depths, ranks in st.history(lab, wave, inv):
            yield issue, depths, ranks


def score(wave, lab):
    has_signal = wave in WAVES
    if has_signal:
        receipt, signals = load_signals(wave)
    checked = {r["issue"]: r for r in table(reach52.OUT / "proofs.csv") if r["wave"] == wave}
    proofs, vectors = [], {}
    for k, depth, ranks in stream(wave, lab):
        assert k not in vectors
        n = len(ranks["registered"])
        pair = None
        if has_signal:
            ref = receipt.pop(k)
            assert int(ref["pool"]) == n and all(ref[b] == digest(ranks[b]) for b in BASES)
            pair = signals.pop(k, None)
            assert (pair is not None) == bool(ref["rules"])
            if pair is None:
                pair = (np.zeros(n, dtype="u1"),) * 2
        orders = predict(depth, ranks, pair)
        if wave in ("twentieth", "twentyfirst"):
            ref = checked.pop(k)
            assert ref["reachable"] == reach52.digest(orders["registered_data0"])
        proofs.append(dict(wave=wave, issue=k, pool=n, methods=depth.shape[1], depths=digest(depth),
                           **{name: digest(v) for name, v in orders.items()}))
        vectors[k] = (orders, depth)
    assert vectors and not checked
    if has_signal:
        assert not receipt and not signals
    return proofs, vectors


def evaluate(wave, vectors):
    recent = wave in ("twentieth", "twentyfirst")
    ref = reach52.OUT if recent else ROOT / "state-replay"
    cases = ([r for r in table(ref / "reports.csv") if r["wave"] == wave] if recent
             else table(ref / f"{wave}-paired.csv"))
    labels = ([e for e in table(ref / "edits.csv") if e["wave"] == wave] if recent
              else table(ref / f"{wave}-edits.csv"))
    common_ref = {r["issue"]: r["common"] for r in table(Path("results/specificity48.csv"))
                  if r["wave"] == wave and r["base"] == "distant"}
    targets = defaultdict(dict)
    for e in labels:
        ids = targets[e["issue"]]
        i = int(e["id"]) - 1
        assert i >= 0 and i not in ids
        ids[i] = e
    result, edits = [], []
    for r in cases:
        k = r["issue"]
        values, depth = vectors.pop(k)
        gold = targets.pop(k, {})
        assert len(gold) == int(r["mapped" if recent else "labels"])
        for i, orig in sorted(gold.items()):
            positions = {a: int(v[i]) for a, v in values.items()}
            assert all(int(orig[a]) == positions[a] for a in BASES)
            data = int(depth[1, i]) if i < depth.shape[1] else -1
            assert data == int(orig["dataDepth" if recent else "receiver"])
            edits.append(dict(wave=wave, issue=k, id=i+1, data=data, **positions))
        best = {a: min((int(v[i]) for i in gold), default=0) for a, v in values.items()}
        assert all(int(r[a]) == best[a] for a in BASES)
        if recent:
            assert best["registered_data0"] == int(r["reachable"])
        if wave in WAVES:
            assert best["common"] == int(common_ref.pop(k))
        separate = r["audited"] if recent else r["separate"]
        difficult = int(r["panel"]) if recent else int(r["group"] in ("distant", "unreached"))
        result.append(dict(wave=wave, issue=k, repo=r["repo"], separate=separate,
                           difficult=difficult, labels=len(gold), **best))
    assert not vectors and not targets and not common_ref
    return result, edits


def summary(legacy):
    waves = WAVES[:-1] if legacy else ("twentieth", "twentyfirst")
    records = [r for w in waves for r in table(DEST / f"{w}-reports.csv")]
    assert len(indexed(records)) == (228 if legacy else 217)
    subset = [r for r in records if int(r["difficult"])]
    assert len(subset) == (145 if legacy else 8)
    for label, rows in (("all", records), ("hard", subset)):
        for separate in (False, True):
            part = [r for r in rows if not separate or int(r["separate"])]
            if not legacy and label == "hard" and separate:
                continue
            if label == "hard" and separate:
                assert len(part) == 101
            for arm in list(part[0])[6:]:
                if not legacy and arm.startswith("common"):
                    continue
                base = "distant" if arm.startswith(("distant", "common")) else "registered"
                first = {r["issue"] for r in part if 0 < int(r[base]) <= 10}
                second = {r["issue"] for r in part if 0 < int(r[arm]) <= 10}
                yield {"panel": "historical" if legacy else "recent", "group": label, "separate": int(separate),
                           "base": base, "arm": arm, "n": len(part), "threshold": (4*len(part)+4)//5,
                           "before": len(first), "hits": len(second), "gained": len(second-first), "lost": len(first-second),
                           "gains": " ".join(sorted(second-first)), "losses": " ".join(sorted(first-second))}


def main():
    assert __debug__
    ap = argparse.ArgumentParser()
    ap.add_argument("wave", choices=(*WAVES, "twentyfirst", "summary"))
    ap.add_argument("lab", type=Path)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)

    def publish(name, values):
        path = DEST / f"{name}.csv"
        if args.verify:
            assert path.is_file()
        assert values
        save(path, values)

    if args.wave == "summary":
        publish("summary", list(summary(True)) + list(summary(False)))
        return
    proofs, vectors = score(args.wave, args.lab)
    publish(args.wave + "-proofs", proofs)
    reports, edits = evaluate(args.wave, vectors)
    publish(args.wave + "-reports", reports)
    publish(args.wave + "-edits", edits)


if __name__ == "__main__":
    main()
