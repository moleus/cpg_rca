"""Generate one self-contained interactive lab notebook from the published CSV and bundles."""

import json
from collections import defaultdict
from replay import records, BASE
from inputs import read


def indexed(path, group="issue", mode=None):
    return {r[group]: r for r in read(path) if not mode or r["mode"] == mode}


def nums(row, names):
    return [int(row[k]) for k in names.split()]


def apache():
    learning = indexed("learning.csv")
    names = indexed("audit/names.csv")
    ablation = indexed("ablation.csv")
    allrows = []
    for base, splits in [(BASE, ["dev", "test"]), (BASE / "fresh", ["fresh"])]:
        labels = {x["issue"]: x for x in records(base, "answers")}
        f = {
            k: v
            for split in splits
            for k, v in indexed(base / ("files_" + split + ".csv")).items()
        }
        m = indexed(base / "exact_methods.csv")
        checked = indexed(
            "audit/" + ("fresh" if base != BASE else "original") + "_methods.csv"
        )
        start = indexed(base / "asof.csv")
        inputs = indexed(base / "observations.csv")
        writer = indexed(base / "fields.csv")
        lines = indexed(base / "local_lines.csv")
        parts = indexed(base / "payload.csv")
        audit = indexed("audit/" + splits[-1] + "_ranks.csv", mode="parent")
        for x in records(base, "features"):
            k = x["issue"]
            label = labels[k]
            src = inputs[k]
            vals = {
                "file": nums(f[k], "bm25 anchor caller flow nearest extended")
                + nums(src, "body masked first error_only"),
                "open": nums(
                    start[k],
                    "today_bm25 open_logs open_code bm25 anchor caller flow nearest",
                ),
                "method": nums(
                    m[k], "plain named anchor caller flow nearest logging_file"
                )
                + [int(writer[k]["writer"])]
                + nums(checked[k], "flow_body nearest_body"),
                "line": nums(
                    lines[k],
                    "previous near prior_if definitions any_syntax flow value guard",
                ),
                "payload": nums(
                    parts[k],
                    "literal aligned residue literal_masked literal_header aligned_header",
                ),
            }
            if k in audit:
                vals["audit"] = nums(
                    audit[k], "bm25 anchor caller pair pair12 arity unique outside stem"
                )
            if k in learning:
                vals["learn"] = (
                    nums(learning[k], "text location calls sources")
                    + nums(names[k], "location8 location32 calls32")
                    + nums(ablation[k], "onehop incoming outgoing fields")
                )
            # Display only public Git paths. The current report text is never serialized.
            anchors = []
            for selection in sorted(x["sites"], key=lambda t: -t["weight"]):
                path = x["paths"][str(selection["anchor"][0])]
                tag = [path, selection["line"]]
                if tag not in anchors:
                    anchors.append(tag)
                if len(anchors) >= 3:
                    break
            allrows.append(
                dict(
                    k=k,
                    p=x["repo"],
                    s=x["split"],
                    v=vals,
                    f=label["fix"],
                    b=x["parent"],
                    paths=[p for _, p in label["files"]][:8],
                    an=anchors,
                    c=[
                        x["file_count"],
                        x["method_count"],
                        len(label["files"]),
                        len(label["methods"]),
                        int(src["events"]),
                        int(m[k]["direct"]),
                        int(m[k]["local"]),
                        int(start[k]["observed"]),
                        int(parts[k]["templates"]),
                        int(f[k]["frames"]),
                    ],
                )
            )
    assert len({r["k"] for r in allrows}) == 3356
    return allrows


def services():
    rpc = BASE / "rpc"
    allrows = []
    ob = indexed(rpc / "base.csv", "case")
    dynamic = indexed(rpc / "dynamic.csv", "case", "base")
    tt = indexed(rpc / "timing.csv", "case")
    short = indexed(rpc / "gate.csv", "case")
    early = defaultdict(dict)
    for row in read(rpc / "onset.csv"):
        if row["minimum"] == "20" and row["before"] == row["after"]:
            early[row["case"]][int(row["after"])] = row
    service = defaultdict(list)
    for x in read(rpc / "train_features.csv"):
        if min(int(x["before_n"]), int(x["after_n"])) < 20:
            continue
        row = [
            x["service"],
            *nums(x, "before_duration after_duration before_residual after_residual"),
        ]
        service[x["case"]].append(row)
    for r in read(rpc / "all_cases.csv"):
        k = r["case"]
        values = {
            "log": nums(
                r,
                "error_count volume_change stack_change actual omit_stack post_only first_line no_frame sham",
            )
        }
        extras = []
        if k in ob:
            values["ob"] = nums(ob[k], "logs proto all_rpc scope") + nums(
                dynamic[k], "client_error client_latency exclusive_time plain linked"
            )
        if k in tt:
            values["tt"] = nums(
                tt[k], "raw time linked raw_avg mass time_avg linked_avg raw90 linked90"
            )
            values["pause"] = nums(
                short[k], "mean linked_mean fixed gap gate gate_linked"
            )
            values["window"] = [
                int(early[k][n][tag])
                for n in (60, 90, 105, 120, 180, 300)
                for tag in ("mean", "linked_mean")
            ]
            pool = service[k]
            keep = {r["service"]}
            for i, j in [(1, 2), (3, 4)]:
                if pool:
                    keep.add(max(pool, key=lambda z: (z[j] + 1) / (z[i] + 1))[0])
            extras = sorted(
                (z for z in pool if z[0] in keep), key=lambda z: z[0] != r["service"]
            )
        allrows.append(
            dict(
                k=k,
                p=r["dataset"],
                s=r["service"],
                v=values,
                c=nums(
                    r,
                    "has_logs services target_present pre post stack_before stack_after",
                ),
                details=extras,
            )
        )
    assert len(allrows) == 360
    return allrows


if __name__ == "__main__":
    catalog = [
        [
            r[k]
            for k in (
                "issue",
                "repo",
                "sample",
                "parent",
                "fix",
                "log_lines",
                "files",
                "source",
                "fields_sha256",
            )
        ]
        for r in read(BASE / "catalog.csv")
    ]
    assert len(catalog) == 4791
    data = {"a": apache(), "r": services(), "catalog": catalog}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    out = BASE / "report.html"
    out.write_text((BASE / "report.html.in").read_text().replace("/*DATA*/", blob))
    print(len(data["a"]), len(data["r"]), out.stat().st_size)
