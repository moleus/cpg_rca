"""Descriptive audit after all outcomes. Never modify eligibility or rankings."""
from collections import Counter
import json
from pathlib import Path
import re
import numpy as np
from inputs import PINS, TMP, sha, git, encode
from freeze import opening_events, files_at, batch_read
from outcome import links, eligible, IGNORE, production


def normalize(s):
    return "".join(s.split())


def main():
    raw = (TMP / "seal.json").read_bytes()
    receipt = json.loads(Path("seal.json").read_bytes())
    assert sha(raw) == receipt["seal"]
    events = opening_events()
    assert sha(encode(events)) == receipt["events"]
    archive = {(e["repo_name"], e["number"]): e for e in events}
    refs = {p: links(p) for p in PINS}
    lags, gaps = [], []
    out = dict(reports=0, question_mentions_fix_or_patch=0, exact_added_line=0,
               matching_lines_already_present_in_production=0, matching_lines=0,
               explicit_closing_reference=0, days_to_earliest_fix=[], hours_since_latest_ancestor=[])
    paired = json.loads((TMP/"paired.json").read_bytes())["5"]
    flags = []
    for r in json.loads(raw)["rows"]:
        p = r["name"]
        truth = eligible(r, refs, Counter(), Counter())
        if not truth:
            continue
        with np.load(TMP / r["file"], allow_pickle=False) as a:
            if truth.intersection(a["anchors"]):
                continue
        event = archive[p, r["num"]]
        assert sha(encode(event)) == r["evidence"]
        fix, parent, earliest = refs[p][r["num"]][0]
        msg = git(p, "log", "-1", "--format=%B", fix).decode("utf8", "replace")
        question = event["title"] + "\n" + event["body"]
        out["reports"] += 1
        out["question_mentions_fix_or_patch"] += int(bool(re.search(r"(?i)\b(?:fix\w*|patch\w*|solution)\b", question)))
        out["explicit_closing_reference"] += int(bool(re.search(
            rf"(?i)\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s+#(?:{r['num']})\b", msg)))
        added = set()
        for pth in git(p, "diff", "--name-only", "--no-ext-diff", parent, fix).decode().splitlines():
            if not production(pth):
                continue
            patch = git(p, "diff", "-U0", "--no-ext-diff", "--no-textconv", parent, fix, "--", pth)
            for x in patch.splitlines():
                if x.startswith(b"+") and not x.startswith(b"+++") and not IGNORE.match(x[1:]):
                    code = normalize(x[1:].decode("utf8", "replace"))
                    if len(code) >= 20:
                        added.add(code)
        text = normalize(question)
        common = [code for code in added if code in text]
        if common:
            src, _ = files_at(p, r["snap"])
            old = set()
            for _, blob in batch_read(p, {h for _, h in src}):
                old.update(normalize(x) for x in blob.decode("utf8", "replace").splitlines())
            flags.append((p, r["graph"]))
            out["exact_added_line"] += 1
            out["matching_lines_already_present_in_production"] += sum(x in old for x in common)
            out["matching_lines"] += len(common)
        lags.append((earliest-r["t"])/86400)
        gaps.append((r["t"]-r["latest"])/3600)
    assert out["reports"] == len(paired) == len({r["graph"] for r in paired})
    kept = [r for r in paired if (r["project"], r["graph"]) not in flags]
    hits = (np.array([r["best"] for r in kept]) <= 10).sum(0)
    out["descriptive_M5_without_overlap"] = dict(n=len(kept), T_D_G=hits[:3].tolist(),
                                                 null_mean=float(hits[3:].mean()))
    for key, vals in [("days_to_earliest_fix", lags), ("hours_since_latest_ancestor", gaps)]:
        out[key] = [round(x, 3) for x in (min(vals), float(np.median(vals)), max(vals))]
    Path("results/audit.json").write_text(json.dumps(out, indent=2)+"\n")


if __name__ == "__main__":
    main()
