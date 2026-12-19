"""Sensitivity based on Atlas 36d2b30 raw_frames.py. Only flags retained."""

from common_h import TMP, read, write, indexed, HERE
from prepare import source
import gzip, json, html, re

EXTRA = re.compile(
    r"(?<![\w$])([\w.$]+)\.([\w$<>]+)\s*\(\s*(?:([\w$]+)\.java(?::\d+)?|Unknown Source|Native Method)\s*\)"
)


def frames(desc):
    for match in EXTRA.finditer(html.unescape(html.unescape(desc))):
        cls, method, stem = match.groups()
        owner = cls.split(".")[-1]
        if method == "<init>":
            method = owner.split("$")[-1]
        elif method.startswith("lambda$"):
            method = method.split("$")[1]
        yield (stem or owner.split("$")[0], method)


def run():
    old = indexed(read("stack_exposure.csv"))
    data = indexed(read("ledger.csv"))
    with gzip.open(HERE / "targets.jsonl.gz") as f:
        targets = indexed(map(json.loads, f))
    assert set(targets) == set(old)
    out = []
    for issue, link, desc in source(TMP):
        k = issue["issue"]
        if k not in old:
            continue
        truth = {
            (f.split("/")[-1][:-5], m)
            for f, b, lo, hi, m, flag in targets[k]["methods"]
            if flag
        }
        found = set(frames(desc))
        method = int(bool(truth & found))
        file = int(bool({f for f, m in found} & {f for f, m in truth}))
        additional = int(method and not int(old[k]["stack_pair_rank"]))
        hard = data[k]["cohort"] == "hard"
        out.append(
            dict(
                issue=k,
                relaxed_method=method,
                relaxed_file=file,
                extra_frame=additional,
                hard_clean=int(hard and not method),
                strict_clean=int(hard and data[k]["strict"] == "1" and not file),
            )
        )
    assert len(out) == len(old)
    write("relaxed.csv", sorted(out, key=lambda r: r["issue"]))
    print(len(out), sum(r["extra_frame"] for r in out))


if __name__ == "__main__":
    run()
