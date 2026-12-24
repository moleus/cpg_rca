"""Combine calibrated rankers: every development project is predicted by weights fitted on the other projects.

python stack.py --scores DIR... --labels DIR --pairs text,graph --out FILE
Input: scores-PROJECT.parquet, one column per model. Output: one CSV row per bug and rule with the worst tied rank of the best placed true method.

sum(a,b)  one weight per model, softmax over all candidates.
two(a,b)  near candidates (one call from an observed method) and far ones have their own weights; the share of near causes comes from what is known before the fix.
turn(b,a) the two lists are read in turn.
"""

import argparse
import csv
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from train import labels, projects, rank_of


class Bugs:
    """Candidates of many bugs in one long table; bugs are the ranges at[i]:at[i + 1]."""

    def __init__(self, folders, truth):
        parts = {}
        for folder in folders:
            for f in sorted(Path(folder).rglob("scores-*.parquet")):
                t = pq.read_table(f)
                case = t.column("case").combine_chunks()
                code, names = case.indices.to_numpy(), np.array(case.dictionary.to_pylist())
                cols = {c: t.column(c).to_numpy() for c in t.column_names if c != "case"}
                key = names[code]
                order = np.lexsort((cols["method"], key))
                parts.setdefault(f.name, []).append((key[order], {c: v[order] for c, v in cols.items()}))
        merged = []
        for name, tables in parts.items():
            key, cols = tables[0]
            for k, c in tables[1:]:
                assert np.array_equal(key, k) and np.array_equal(cols["method"], c["method"]), name
                cols |= c
            merged.append((key, cols))
        self.cols = {c: np.concatenate([m[1][c] for m in merged]) for c in merged[0][1]}
        key = np.concatenate([m[0] for m in merged])
        cut = np.flatnonzero(key[1:] != key[:-1]) + 1
        self.at = np.r_[0, cut, len(key)]
        self.keys = [str(k) for k in key[self.at[:-1]]]
        self.project = np.array([truth[k]["project"] for k in self.keys])
        self.state = np.array([state(truth[k]) for k in self.keys])
        self.hit = self.cols["hit"].astype(float)
        self.near = self.cols["calls"] <= 1

    def rows(self, bugs):
        return np.concatenate([np.arange(self.at[i], self.at[i + 1]) for i in bugs])


def state(r):
    """Known before the fix: stack methods, logging places, size of the one-call neighbourhood, size of the project."""
    i, z = r["info"], r["info"]["sizes"]
    return [1.0, float(i["frame_methods"] > 0), float(i["emitters"] > 0), np.log1p(z["g_any<=1"]) / 6, np.log(i["methods"]) / 10]


def logit(s, hit, size, prior, decay):
    """Newton steps for a softmax choice model: maximise sum over true methods of ln p. s: rows x models; size: rows per bug."""
    at = np.r_[0, np.cumsum(size)[:-1]]
    m = np.add.reduceat(hit, at)
    keep = np.repeat(m > 0, size)
    s, hit, size, m = s[keep], hit[keep], size[m > 0], m[m > 0]
    at = np.r_[0, np.cumsum(size)[:-1]]
    b = np.array(prior, float)
    for _ in range(25):
        x = s @ b
        x = np.exp(x - np.repeat(np.maximum.reduceat(x, at), size))
        p = x / np.repeat(np.add.reduceat(x, at), size)
        mean = np.add.reduceat(p[:, None] * s, at)
        w = np.repeat(m, size)
        g = (s.T @ hit) - (m[:, None] * mean).sum(0) - 2 * decay * (b - prior)
        h = (s * (w * p)[:, None]).T @ s - (mean * m[:, None]).T @ mean + 2 * decay * np.eye(len(b))
        step = np.linalg.solve(h, g)
        b = b + step * min(1, 2 / max(np.abs(step).max(), 1e-9))
        if np.abs(step).max() < 1e-6:
            break
    return b


def total(x, size):
    """ln of the sum of exp(x) per bug; minus infinity for an empty bug."""
    out = np.full(len(size), -np.inf)
    full = size > 0
    at = np.r_[0, np.cumsum(size)[:-1]][full]
    if len(x):
        top = np.maximum.reduceat(x, at)
        out[full] = top + np.log(np.add.reduceat(np.exp(x - np.repeat(top, size[full])), at))
    return out


def logistic(x, near, far, prior, decay):
    b = np.array(prior, float)
    for _ in range(50):
        q = 1 / (1 + np.exp(-x @ b))
        g = x.T @ (near - (near + far) * q) - 2 * decay * (b - prior)
        h = (x * ((near + far) * q * (1 - q))[:, None]).T @ x + 2 * decay * np.eye(len(b))
        step = np.linalg.solve(h, g)
        b = b + step
        if np.abs(step).max() < 1e-8:
            break
    return b


class Two:
    """Near and far candidates have their own softmax, joined by the probability that the cause is near."""

    def __init__(self, data, models, decay=1e-3):
        self.d, self.models, self.decay = data, models, decay

    def parts(self, bugs):
        d, r = self.d, self.d.rows(bugs)
        owner = np.repeat(np.arange(len(bugs)), np.diff(d.at)[bugs])
        s = np.column_stack([d.cols[m][r] for m in self.models]).astype(float)
        near = d.near[r]
        size = lambda k: np.bincount(owner[k], minlength=len(bugs))
        return r, owner, s, near, size

    def fit(self, bugs):
        r, owner, s, near, size = self.parts(bugs)
        hit, k = self.d.hit[r], self.decay * len(bugs)
        half = np.full(len(self.models), 1 / len(self.models))
        self.b = [logit(s[x], hit[x], size(x)[size(x) > 0], half, k) for x in (near, ~near)]
        a = [total(s[x] @ b, size(x)) for x, b in zip((near, ~near), self.b)]
        both = np.isfinite(a[0]) & np.isfinite(a[1])
        count = [np.bincount(owner[x], weights=hit[x], minlength=len(bugs))[both] for x in (near, ~near)]
        x = np.column_stack([(a[0] - a[1])[both], self.d.state[bugs][both]])
        self.w = logistic(x, *count, np.r_[1.0, np.zeros(x.shape[1] - 1)], k)
        return self

    def score(self, bugs):
        r, owner, s, near, size = self.parts(bugs)
        a = [total(s[x] @ b, size(x)) for x, b in zip((near, ~near), self.b)]
        with np.errstate(invalid="ignore"):
            z = self.w[0] * (a[0] - a[1]) + self.d.state[bugs] @ self.w[1:]
        q = np.where(np.isfinite(a[0]) & np.isfinite(a[1]), 1 / (1 + np.exp(-np.nan_to_num(z))), np.where(np.isfinite(a[0]), 1 - 1e-12, 1e-12))
        out = np.empty(len(r))
        out[near] = (s[near] @ self.b[0]) + (np.log(q) - a[0])[owner[near]]
        out[~near] = (s[~near] @ self.b[1]) + (np.log1p(-q) - a[1])[owner[~near]]
        return out, size(np.ones(len(r), bool))


def places(s):
    return np.argsort(np.argsort(-s, kind="stable"), kind="stable")


def interleave(first, second):
    return -np.minimum(2 * places(first), 2 * places(second) + 1).astype(float)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scores", nargs="+", required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--pairs", nargs="+", required=True, help="model,model[,model]")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    truth = labels(a.labels, set(projects("dev")))
    d = Bugs(a.scores, truth)
    pairs = [tuple(x.split(",")) for x in a.pairs]
    with a.out.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["project", "case", "variant", "rank"])
        for project in sorted(set(d.project)):
            test, fit = np.flatnonzero(d.project == project), np.flatnonzero(d.project != project)
            r, f = d.rows(test), d.rows(fit)
            out = {c: v[r].astype(float) for c, v in d.cols.items() if c not in ("method", "hit", "calls", "file")}
            for pair in pairs:
                name = ",".join(pair)
                b = logit(np.column_stack([d.cols[m][f] for m in pair]).astype(float), d.hit[f], np.diff(d.at)[fit], np.full(len(pair), 1 / len(pair)), 1e-3 * len(fit))
                out[f"sum({name})"] = np.column_stack([d.cols[m][r] for m in pair]).astype(float) @ b
                two = Two(d, pair).fit(fit)
                out[f"two({name})"] = two.score(test)[0]
                print(project, name, "sum", b.round(2), "near", two.b[0].round(2), "far", two.b[1].round(2), "gate", two.w.round(2), flush=True)
            at = 0
            for i in test:
                n = d.at[i + 1] - d.at[i]
                hit = d.hit[d.at[i]:d.at[i + 1]] > 0
                for v, s in out.items():
                    w.writerow([project, d.keys[i], v, rank_of(s[at:at + n], hit)])
                for pair in pairs:
                    w.writerow([project, d.keys[i], f"turn({pair[1]},{pair[0]})", rank_of(interleave(out[pair[1]][at:at + n], out[pair[0]][at:at + n]), hit)])
                at += n


if __name__ == "__main__":
    main()
