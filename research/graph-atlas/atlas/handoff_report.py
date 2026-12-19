import csv, gzip, json, zipfile
from collections import Counter
from .report import by_key, hit, save, exact, read

metrics = "names plain bridge mixed uniform field rescue title hint combined".split()


def audit():
    with open("next-reviews.csv") as f:
        labels = {r["issue"]: r["hypothesis"] for r in csv.DictReader(f)}
    old = by_key("next-pairs")
    data = []
    for w in ("batch", "services"):
        stages = by_key("stages-" + w)
        sub = by_key("substance-" + w)
        with (
            zipfile.ZipFile("remote-" + w + ".zip") as base,
            zipfile.ZipFile("handoff-" + w + ".zip") as extra,
        ):
            for r in read("transfer-" + w):
                key = r["issue"]
                audit = stages[key]
                assert key in old and r["strict"] == audit["strict"]
                if r["strict"] != "1":
                    continue
                prefix = r["repo"] + "/" + key + ".gz"
                gold = set(
                    json.loads(gzip.decompress(base.read("remote/" + prefix)))["gold"]
                )
                change = gold - set(json.loads(sub[key]["unchanged_keys"]))
                feat = json.loads(gzip.decompress(extra.read("handoff/" + prefix)))
                top = json.loads(r["mixed_top"])
                chosen = gold.intersection(top)
                paths = [(a, b, c, t) for a, b, c, t in feat["proof"] if b in gold]
                assert bool(paths) == bool(int(r["witness"]))
                assert len(gold) == int(r["gold"]) > 0
                assert int(r["retrieved"]) == sum(
                    feat["values"].get(k, [0])[0] for k in gold
                )
                assert (
                    int(r["original"]) > 0
                    if int(audit["retrieved"])
                    else not int(r["original"])
                )
                data.append(
                    dict(
                        issue=key,
                        repo=r["repo"],
                        hypothesis=labels[key],
                        outside=int(audit["outside"]),
                        prior=int(audit["prior"]),
                        original=int(audit["retrieved"]),
                        retrieved=int(int(r["retrieved"]) > 0),
                        complete=int(int(r["retrieved"]) == len(gold)),
                        rank=int(r["mixed"]),
                        witness=int(bool(paths)),
                        witness_display=int(
                            hit(r, "mixed") and any(b in chosen for _, b, _, _ in paths)
                        ),
                        substantive=int(hit(r, "mixed") and bool(chosen & change)),
                        expanded=int(
                            not int(r["original"]) and int(r["retrieved"]) > 0
                        ),
                        **{
                            k: int(audit[k])
                            for k in [
                                "logs",
                                "logpaths",
                                "distant",
                                "producers",
                                "hidden",
                            ]
                        },
                        **{k: int(hit(r, k)) for k in metrics},
                    )
                )
    assert {r["issue"] for r in data} == set(labels)
    assert len(old) == len(
        {r["issue"] for w in ("batch", "services") for r in read("stages-" + w)}
    )
    save("handoff-audit", data)
    table = []

    def group(tag, rows):
        wins = sum(r["mixed"] > r["hidden"] for r in rows)
        losses = sum(r["mixed"] < r["hidden"] for r in rows)
        table.append(
            dict(
                group=tag,
                n=len(rows),
                **{
                    k: sum(r[k] for r in rows)
                    for k in data[0]
                    if k not in ("issue", "repo", "hypothesis", "rank")
                },
                wins=wins,
                losses=losses,
                p_exact=round(exact(wins, losses), 7),
            )
        )

    group("all", data)
    for k in ["outside", "witness", "expanded"]:
        group(k, [r for r in data if r[k]])
    for k in ["repo", "hypothesis"]:
        for v in sorted(set(r[k] for r in data)):
            group(v, [r for r in data if r[k] == v])
    save("handoff-summary", table)
    contrasts = []
    for left, right in [
        ("mixed", "hidden"),
        ("mixed", "producers"),
        ("mixed", "names"),
        ("bridge", "plain"),
        ("mixed", "plain"),
    ]:
        counts = Counter((r[left], r[right]) for r in data)
        a, b = counts[1, 0], counts[0, 1]
        contrasts.append(
            dict(
                model=left,
                control=right,
                wins=a,
                losses=b,
                both=counts[1, 1],
                neither=counts[0, 0],
                p_exact=round(exact(a, b), 7),
            )
        )
    save("handoff-contrasts", contrasts)


if __name__ == "__main__":
    audit()
