"""Run from the AS folder. Only --ao uses a preverified private source cache."""
import argparse
from collections import Counter, defaultdict
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from sources import ROOT, HERE, BASE, digest, frame, read, stage, verify

PY = [sys.executable, "-B"]
POLICIES = ("direct", "direct-subset", "anchored")


def seal(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def install(work, public):
    stage(work, public)
    sys.path.insert(0, str(work))
    import inputs, bridge
    inputs.ROOT, inputs.read, inputs.rows = ROOT, read, frame
    bridge.ROOT, bridge.read = ROOT, read
    os.chdir(work)
    installed = bridge.install(work)
    assert inputs.BASE == BASE
    shutil.copy("projection.py", "control.py")
    subprocess.run(["git", "apply", HERE / "subset.patch"], check=True)
    # Pass a policy to the pinned bridge, leaving its default call intact.
    path = Path("bridge.py")
    code = path.read_text()
    patches = (("def direct(archive, diff, universe):",
                "def direct(archive, diff, universe, policy='direct'):"),
               ("project(mapping, 'direct')", "project(mapping, policy)"))
    for old, new in patches:
        assert code.count(old) == 1
        code = code.replace(old, new)
    path.write_text(code)
    import importlib
    from functools import partial
    importlib.reload(bridge)
    bridge.subset = partial(bridge.direct, policy="direct-subset")
    return dict(pre=installed, projection=digest(Path("projection.py").read_bytes()),
                bridge=digest(path.read_bytes()))


def suite():
    # The original integration test uses git show relative to its own directory.
    with TemporaryDirectory(dir=ROOT) as folder:
        for name in ("java_labels.py", "projection.py", "corpus.py", "test_labels.py",
                     "synthetic.json", "integration.patch"):
            shutil.copy(name, folder)
        subprocess.run(PY + [str(Path(folder) / "test_labels.py")], check=True)


def synthetic(examples):
    import javalang
    for family, old, new, direct, gaps, uncertain in examples():
        with TemporaryDirectory() as tmp:
            dirs = [Path(tmp) / s for s in ("before", "after")]
            for root, mapping in zip(dirs, (old, new)):
                root.mkdir()
                for path, src in mapping.items():
                    javalang.parse.parse(src)
                    (root / path).write_text(src)
            report = json.loads(subprocess.check_output(PY + ["java_labels.py", *dirs]))
        truth = {key: status for ids, status in (
            (direct, "direct"), (gaps, "insertion"), (uncertain, "ambiguous")) for key in ids}
        assert len(truth) == len(direct + gaps + uncertain)
        yield family, report, truth, None


def cli(rows):
    bundle = {str(i): dict(mapping=row[1], prediction=[]) for i, row in enumerate(rows)}
    Path("batch.json").write_text(json.dumps(bundle))
    views = {}
    for mode in ("control", *POLICIES):
        script, policy = ("control", "direct") if mode == "control" else ("projection", mode)
        raw = subprocess.check_output(PY + [script+".py", "batch.json", "--policy", policy])
        views[mode] = json.loads(raw)["incidents"]
        if mode in POLICIES[:2]:
            # Empty predictions test transport and acceptance only.
            Path("view.json").write_bytes(raw)
            result = json.loads(subprocess.check_output(
                PY + ["eval/metrics.py", "--java-labels", "view.json", "--ks", "1"]))
            assert result["submitted"] == len(rows)
            assert set(result["per_bug"]) == {k for k, v in views[mode].items() if v["sets"]}
            assert result["status"] == {k: v["status"] for k, v in views[mode].items()}
    assert views.pop("control") == views["direct"]
    return views


def totals(counter):
    r = dict(counter)
    for k in ("cases", "covered", "tp", "fp", "fn", "insertions", "uncertain"):
        r.setdefault(k, 0)
    n = r["tp"] + r["fp"] + r["insertions"] + r["uncertain"]
    direct = r["tp"] + r["fn"]
    return dict(r, emitted=n, abstained=r["cases"]-r["covered"],
                coverage=round(r["covered"]/r["cases"], 6),
                precision=round(r["tp"]/n, 6) if n else None,
                recall=round(r["tp"]/direct, 6) if direct else None)


def measure(rows, historical=False):
    import bridge
    views = cli(rows)
    counts = {p: Counter() for p in POLICIES}
    families = defaultdict(lambda: {p: Counter() for p in POLICIES})
    misses, refs, states = Counter(), Counter(), Counter()
    audit = []
    for i, (family, mapping, truth, expected) in enumerate(rows):
        before = mapping["declarations"]["before"]
        state = mapping["state"]
        states[state] += 1
        assert mapping["causal_evidence"] is None
        if historical:
            keys = {d["id"]: bridge.key(d) for d in before}
        else:
            keys = {d["id"]: d["id"].split("|")[1].rsplit("@", 1)[0] for d in before}
            assert len(keys) == len(set(keys.values())) and truth.keys() <= set(keys.values())
            for key in keys.values():
                truth.setdefault(key, "unchanged")
        refs.update(truth.values())
        target = {k for k, v in truth.items() if v == "direct"}
        predictions = {}
        for policy in POLICIES:
            view = views[policy][str(i)]
            groups = view["sets"]
            assert len(groups) <= 1
            ids = groups[0] if groups else []
            pred = {keys[x] for x in ids}
            predictions[policy] = pred
            assert len(pred) == len(ids) and pred <= truth.keys()
            if historical and policy != "anchored":
                assert pred == expected[POLICIES.index(policy)]
            chosen = Counter(truth[x] for x in pred)
            n = Counter(cases=1, covered=int(bool(pred)), tp=len(pred & target),
                        fp=chosen["unchanged"], fn=len(target - pred), insertions=chosen["insertion"],
                        uncertain=len(pred)-chosen["direct"]-chosen["unchanged"]-chosen["insertion"])
            if policy != "anchored":
                assert not (pred - target), (i, policy, n)
                if state in ("unknown", "partial", "parse_error") or not target:
                    assert not pred
            counts[policy].update(n)
            families[family][policy].update(n)
        old, new = (predictions[p] for p in POLICIES[:2])
        assert old <= new
        if new != old:
            assert state == "needs_gap_review" and new == target and not old
            assert views["direct-subset"][str(i)]["status"] == "candidate_direct_subset"
        for k in target-old:
            reasons = {e["reason"] for e in mapping["errors"]}
            reasons.update(r for d in before if keys[d["id"]] == k for r in d["uncertainties"])
            misses[(state, ",".join(sorted(reasons)) or "projection", k in new)] += 1
        audit.append([family, mapping["snapshot"], sorted(truth.items()),
                      [sorted(predictions[p]) for p in POLICIES]])
    scores = {p: totals(c) for p, c in counts.items()}
    a, b = (scores[p] for p in POLICIES[:2])
    if not historical:
        assert b["tp"] > a["tp"]
    else:
        assert (len(rows), refs["direct"], refs["insertion"], a["tp"], a["fp"], a["fn"]) == (
            31, 23, 14, 11, 0, 12)
    return dict(scores=scores, reference=refs, states=states, audit_sha256=seal(audit),
                views_sha256=seal(views), delta_recall=(b["tp"]-a["tp"])/refs["direct"],
                misses=[dict(state=s, reason=r, recovered=h, count=n)
                        for (s, r, h), n in sorted(misses.items())],
                by_family={f: {p: dict(v) for p, v in data.items()} for f, data in families.items()})


def once(cache):
    import train, holdout
    result = dict(python=platform.python_version(), git=subprocess.check_output(
        ["git", "--version"], text=True).strip(), packages={p: version(p) for p in
        ("tree-sitter", "tree-sitter-java", "javalang", "six")})
    if cache:
        result["sources"] = verify(cache)
    with TemporaryDirectory() as name:
        work = Path(name) / "isolated" / "AO"
        work.mkdir(parents=True)
        try:
            result["installed"] = install(work, bool(cache))
            suite()
            result["train"] = measure(list(synthetic(train.examples)))
            result["holdout"] = measure(list(synthetic(holdout.examples)))
            if cache:
                import public
                result["AO"] = measure(list(public.examples(cache)), True)
        finally:
            os.chdir(HERE)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ao", type=Path)
    parser.add_argument("--once", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not __debug__:
        raise ValueError("assertions required")
    sys.setrecursionlimit(30000)
    if args.once:
        print(json.dumps(once(args.ao.resolve() if args.ao else None), sort_keys=True))
    else:
        subprocess.run(["sha256sum", "--check", "--status", "FROZEN.sha256"], check=True, cwd=HERE)
        cmd = PY + [__file__, "--once"] + sys.argv[1:]
        outputs = [subprocess.check_output(cmd, env=dict(os.environ, PYTHONHASHSEED=str(seed)))
                   for seed in range(3)]
        assert len(set(outputs)) == 1
        print(json.dumps(dict(json.loads(outputs[0]), repeat_sha256=list(map(digest, outputs))),
                         sort_keys=True, indent=2))
