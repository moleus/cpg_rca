"""One job: all instances of one repository of one dataset. Writes per-instance JSON lines."""
import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time

import numpy as np

from .gold import gold_functions, parse_patch
from .index import RepoIndex
from .methods import frame_files
from .metrics import groups
from .parse import Vocab, is_candidate, summarize
from .pipeline import Ranker
from .methods import oracle_hops

DATASETS = {
    "lite": ("princeton-nlp/SWE-bench_Lite", "6ec7bb89b9342f664a54a6e0a6ea6501d3437cc2", "data/test-00000-of-00001.parquet"),
    "verified": ("princeton-nlp/SWE-bench_Verified", "c104f840cc67f8b6eec6f759ebc8b2693d585d4a", "data/test-00000-of-00001.parquet"),
}
COLS = ["instance_id", "repo", "base_commit", "problem_statement", "patch", "created_at"]


def load_dataset(name):
    from huggingface_hub import hf_hub_download
    import pyarrow.parquet as pq
    repo_id, rev, fn = DATASETS[name]
    path = hf_hub_download(repo_id, fn, repo_type="dataset", revision=rev)
    return pq.read_table(path, columns=COLS).to_pylist()


def git(path, *args, check=True):
    r = subprocess.run(["git", "-C", path, *args], capture_output=True)
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr.decode()[:300])
    return r


class CatFile:
    def __init__(self, path):
        self.p = subprocess.Popen(["git", "-C", path, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(self, shas):
        out = {}
        for i in range(0, len(shas), 100):
            chunk = shas[i:i + 100]
            self.p.stdin.write(("\n".join(chunk) + "\n").encode())
            self.p.stdin.flush()
            for s in chunk:
                head = self.p.stdout.readline().split()
                if len(head) < 3 or head[1] != b"blob":
                    out[s] = None
                    continue
                size = int(head[2])
                data = self.p.stdout.read(size + 1)[:-1]
                out[s] = data
        return out


def list_tree(path, commit):
    r = git(path, "ls-tree", "-r", "-z", commit)
    res = []
    for ent in r.stdout.split(b"\0"):
        if not ent:
            continue
        meta, p = ent.split(b"\t", 1)
        mode, typ, sha = meta.split()
        if typ != b"blob":
            continue
        p = p.decode("utf-8", "replace")
        if is_candidate(p):
            res.append((p, sha.decode()))
    return sorted(res)


def sample_ids(ids, n):
    return sorted(ids, key=lambda s: hashlib.sha1(s.encode()).hexdigest())[:n]


def stratum_fields(idx, ps, fsc, gold_files, gold_fn_nodes, tupf, feat, tb_files):
    """Labels used only for scoring."""
    words = feat["words"]
    text_paths = feat["paths"]
    named = []
    basenames = {tp.rsplit("/", 1)[-1] for tp in text_paths}
    for f in gold_files:
        p = idx.paths[f]
        base = p.rsplit("/", 1)[-1]
        nm = False
        if base != "__init__.py" and base in basenames:
            nm = True
        if any("/" in tp and p.endswith(tp) for tp in text_paths):
            nm = True
        if idx.mod[f] and any(d == idx.mod[f] or d.startswith(idx.mod[f] + ".") for d in feat["dotted"]):
            nm = True
        names = {n["name"] for n in idx.S[f]["nodes"] if n["parent"] < 0 and len(n["name"]) >= 3}
        if names & words:
            nm = True
        named.append(nm)
    hidden = not any(named)
    # loud: a gold file is unambiguously (pessimistic tie rank) in top 3 of path or symbol ranking
    loud = False
    for sc in (ps, fsc):
        pos = np.asarray(gold_files)
        for f in pos:
            if sc[f] > 0 and (sc > sc[f]).sum() + (sc == sc[f]).sum() <= 3:
                loud = True
    stratum = "loud" if loud else ("hidden" if hidden else "middle")
    deepest = tb_files[-1] if tb_files else None
    if not feat["has_tb"]:
        rel = "na"
    elif deepest is not None and deepest in gold_files:
        rel = "deepest"
    elif any(f in gold_files for f in tb_files):
        rel = "frame"
    else:
        rel = "none"
    out = {"stratum": stratum, "gold_named": bool(any(named)), "has_tb": bool(feat["has_tb"]), "tb_rel": rel,
           "n_tb_files": len(set(tb_files))}
    return out


def process(inst, repo_path, cat, vocab, summ_cache, shallow):
    commit = inst["base_commit"]
    if git(repo_path, "cat-file", "-e", commit + "^{commit}", check=False).returncode != 0:
        if shallow:
            git(repo_path, "fetch", "-q", "--depth", "1", "origin", commit)
        else:
            r = git(repo_path, "fetch", "-q", "origin", commit, check=False)
            if r.returncode != 0:
                return None, "commit_missing"
    tree = list_tree(repo_path, commit)
    need = [s for _, s in tree if s not in summ_cache]
    need = list(dict.fromkeys(need))
    if need:
        blobs = cat.read(need)
        for s in need:
            b = blobs[s]
            summ_cache[s] = summarize(b.decode("utf-8", "replace") if b is not None else "", vocab)
    paths = [p for p, _ in tree]
    summs = [summ_cache[s] for _, s in tree]
    idx = RepoIndex(paths, summs)
    path2i = {p: i for i, p in enumerate(paths)}
    # ---- ranking: only the issue text and the tree are visible here
    ranker = Ranker(idx, vocab, inst["problem_statement"])
    gen = ranker.run()
    # ---- scoring: gold labels enter below
    hunks = parse_patch(inst["patch"])
    gold_files = sorted(path2i[p] for p in hunks if p in path2i)
    if not gold_files:
        return None, "no_gold_file"
    gold_fn = []
    for p in hunks:
        if p in path2i:
            f = path2i[p]
            for li in gold_functions(summs[f]["nodes"], hunks[p]):
                gold_fn.append(int(idx.off[f]) + li)
    cand_fn = np.nonzero(idx.is_fn)[0]
    pos_fn = {int(g): k for k, g in enumerate(cand_fn)}
    gold_fn_pos = sorted(pos_fn[g] for g in gold_fn if g in pos_fn)
    ranks = {"file": {}, "fn": {}}
    ps = fsc = None
    t0 = time.time()
    for level, name, keys in gen:
        if level == "file":
            ranks["file"][name] = groups(keys, gold_files)
            if name == "path_mention":
                ps = keys[0]
            elif name == "symbol_mention":
                fsc = keys[0]
        elif gold_fn_pos:
            ranks["fn"][name] = groups(keys, gold_fn_pos)
    feat = ranker.feat
    tb_files = [f for f, _ in frame_files(idx, feat["frames"])]
    rec = {"id": inst["instance_id"], "repo": inst["repo"], "base_commit": commit,
           "n_files": idx.F, "n_fns": int(idx.is_fn.sum()), "n_gold_files": len(gold_files), "n_gold_fns": len(gold_fn_pos),
           "gold_files": [paths[f] for f in gold_files]}
    rec.update(stratum_fields(idx, ps, fsc, gold_files, gold_fn, None, feat, tb_files))
    # function-level labels: gold function names named in the issue
    if gold_fn_pos:
        gnames = {idx.nname[int(cand_fn[k])] for k in gold_fn_pos}
        rec["fn_named"] = bool(gnames & feat["words"])
    rec["seedE_files"] = len(ranker.aux["seedE_files"])
    rec["seedE_fns"] = ranker.aux.get("seedE_fns", 0)
    # oracle: gold files within hops of mentioned files, real graph and rewired controls
    seeds = ranker.aux["seedE_files"]
    orc = {}
    if seeds:
        orc["real"] = oracle_hops(idx.F, ranker.aux["file_graph"], seeds, gold_files)
        for s in (1, 2, 3):
            orc[f"rew{s}"] = oracle_hops(idx.F, ranker.aux["file_ctl_graphs"][f"ctl_rewired_s{s}"], seeds, gold_files)
            orc[f"rel{s}"] = oracle_hops(idx.F, ranker.aux["file_ctl_graphs"][f"ctl_relabel_s{s}"], seeds, gold_files)
    rec["oracle"] = orc
    rec["gstats"] = {k: int(v) for k, v in idx.stats.items()}
    rec["ranks"] = ranks
    return rec, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="lite")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--only", default="", help="comma separated instance ids")
    ap.add_argument("--shallow", action="store_true")
    ap.add_argument("--budget-min", type=float, default=33.0)
    a = ap.parse_args()
    t0 = time.time()
    rows = [r for r in load_dataset(a.dataset) if r["repo"] == a.repo]
    if a.only:
        keep = set(a.only.split(","))
        rows = [r for r in rows if r["instance_id"] in keep]
    total = len(rows)
    if a.max and len(rows) > a.max:
        keep = set(sample_ids([r["instance_id"] for r in rows], a.max))
        rows = [r for r in rows if r["instance_id"] in keep]
    rows.sort(key=lambda r: (r["created_at"], r["instance_id"]))
    repo_path = os.path.join(a.workdir, a.repo.replace("/", "__"))
    if not os.path.isdir(repo_path):
        url = f"https://github.com/{a.repo}.git"
        if a.shallow:
            os.makedirs(repo_path)
            git(repo_path, "init", "-q")
            git(repo_path, "remote", "add", "origin", url)
        else:
            subprocess.run(["git", "clone", "-q", "--no-checkout", url, repo_path], check=True)
    cat = CatFile(repo_path)
    vocab = Vocab()
    cache = {}
    os.makedirs(a.out, exist_ok=True)
    stem = f"{a.dataset}__{a.repo.replace('/', '__')}"
    meta = {"dataset": a.dataset, "dataset_revision": DATASETS[a.dataset][1], "repo": a.repo, "n_in_dataset": total,
            "n_selected": len(rows), "dropped": {}, "done": 0, "truncated": False}
    with gzip.open(os.path.join(a.out, stem + ".jsonl.gz"), "wt") as fh:
        for k, inst in enumerate(rows):
            if (time.time() - t0) / 60 > a.budget_min:
                meta["truncated"] = True
                break
            t1 = time.time()
            try:
                rec, status = process(inst, repo_path, cat, vocab, cache, a.shallow)
            except Exception as e:  # keep the job going; the reason is logged
                rec, status = None, "error:" + type(e).__name__ + ":" + str(e)[:120]
            if rec is None:
                meta["dropped"][status] = meta["dropped"].get(status, 0) + 1
                print(f"[{k + 1}/{len(rows)}] {inst['instance_id']} dropped {status}", flush=True)
                continue
            rec["dataset"] = a.dataset
            rec["seconds"] = round(time.time() - t1, 2)
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            meta["done"] += 1
            print(f"[{k + 1}/{len(rows)}] {inst['instance_id']} {rec['stratum']} {rec['seconds']}s blobs={len(cache)}", flush=True)
    meta["seconds"] = round(time.time() - t0, 1)
    json.dump(meta, open(os.path.join(a.out, stem + ".meta.json"), "w"))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
