import csv, math
from .report import by_key, read, save, exact


def audit():
    data = read("stages-systems") + read("stages-storage")
    assert (
        len(data) == 472
        and {r["issue"] for r in data} == by_key("reserve-pairs").keys()
    )
    strict = [r for r in data if int(r["strict"])]
    with open("reserve-reviews.csv") as f:
        labels = list(csv.DictReader(f))
    assert len(labels) == len(strict)
    assert {r["issue"] for r in labels} == {r["issue"] for r in strict}
    out = []

    def group(level, name, rows):
        n = len(rows)
        if not n:
            return
        counts = {
            m: sum(int(r[m]) for r in rows)
            for m in "prior retrieved complete_pool sliced logs logpaths distant routes producers substantive_display hidden split".split()
        }
        wins = sum(int(r["producers"]) > int(r["routes"]) for r in rows)
        losses = sum(int(r["producers"]) < int(r["routes"]) for r in rows)
        out.append(
            dict(
                level=level,
                group=name,
                n=n,
                need_for_80=math.ceil(4 * n / 5),
                **counts,
                wins=wins,
                losses=losses,
                p_exact=round(exact(wins, losses), 7),
            )
        )

    group("primary", "off_stack", strict)
    group(
        "sensitivity", "outside_frame_files", [r for r in strict if int(r["outside"])]
    )
    group("sensitivity", "remote", [r for r in data if r["scope"] == "remote"])
    combined = [r for r in data if r["scope"] in ("remote", "unresolved", "unmapped")]
    group("sensitivity", "hard_or_unknown", combined)
    overlap = by_key("reserve-overlap")
    for name, rows in [("hard_or_unknown", combined), ("off_stack", strict)]:
        group(
            "unique_words", name, [r for r in rows if not overlap[r["issue"]]["words"]]
        )
    for key in ["repo", "hypothesis", "stage"]:
        for name in sorted({r[key] for r in strict}):
            group(key, name, [r for r in strict if r[key] == name])
    for via in sorted({v for r in strict for v in r["via"].split()}):
        group("witness", via, [r for r in strict if via in r["via"].split()])
    save("pooled", out)


if __name__ == "__main__":
    audit()
