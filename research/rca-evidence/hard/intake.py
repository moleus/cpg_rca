"""Line-level method retrieval sensitivity. Only numerical ranks are exported."""

from common_h import TMP, TEMP, table, by, jsondata, indexed, write, read
from prepare import source, signals, build, TEXT, THROW
import re, gzip, sys, json
import numpy as np
from model import flags, positive

VIEWS = "logs diag throw error_only first uncapped expanded_format add_frames add_types add_headers add_jvm strict_jvm".split()


def prepare():
    wanted = set(indexed(table("sample.csv"), "key"))
    out = {}
    meta = []
    for item, link, desc in source(TMP):
        k = item["issue"]
        if k not in wanted:
            continue
        inv, data = signals(desc)
        logs = data["selected"]
        assert logs
        excs = data["plus_throw"][len(logs) :]
        headers = []
        for line in excs:
            start = line.lstrip(" \t>]*#|[{")
            if re.match(
                r'(?:Caused by:|Suppressed:|Exception in thread\s+["\x27])', start
            ) or (
                THROW.match(start) and not re.match(r"Exception\s+(?!in thread)", start)
            ):
                headers.append(line)
        types = [match.group() for line in excs for match in THROW.finditer(line)]
        alerts = [
            x for x in logs if build.LEVEL.search(x[:180])[0] in ("ERROR", "FATAL")
        ]
        stack = data["frame_only"]
        views = [
            logs,
            data["diagnostic"],
            data["plus_throw"],
            alerts,
            logs[:1],
            data["uncapped"],
            data["expanded"],
            logs + stack,
            logs + types,
            logs + headers,
            logs + headers + stack,
            headers + stack,
        ]
        assert len(views) == len(VIEWS)
        out[k] = [" ".join(TEXT.findall(" ".join(xs))) for xs in views]
        meta.append(
            dict(
                issue=k,
                alert_lines=len(alerts),
                exception_extra=len(excs),
                headers=len(headers),
                header_rejected=len(excs) - len(headers),
                extra_format=inv["extra"],
            )
        )
    assert set(out) == wanted
    (TEMP / "intake.json").write_text(json.dumps(out))
    write("intake_counts.csv", sorted(meta, key=lambda r: r["issue"]))


def evaluate():
    truth = indexed(jsondata("answers"))
    original = indexed(read("ledger.csv"))
    rows = []
    for repo in by(table("sample.csv"), "repo"):
        with gzip.open(TEMP / (repo + ".intake.gz"), "rb") as f:
            for h in f:
                tag, k, n, *stuff = h.decode().split()
                assert int(original[k]["bodies"]) == int(n)
                total = int(stuff[-1])
                a = np.fromstring(
                    b"".join(next(f) for _ in range(total)), dtype=np.int32, sep=" "
                ).reshape(total, 2 + 2 * len(VIEWS) + 15)
                gold = flags(a, positive(truth[k]))
                r = dict(issue=k)
                for j, name in enumerate(VIEWS):
                    x = a[gold, 2 + j]
                    pos = x[x > 0]
                    r[name] = int(pos.min()) if len(pos) else 0
                    if j <= 2:
                        assert int(original[k][name]) == r[name], (k, name)
                rows.append(r)
    assert set(indexed(rows)) == set(truth)
    write("intake.csv", rows)


if __name__ == "__main__":
    prepare() if "--prepare" in sys.argv else evaluate()
