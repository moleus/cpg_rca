"""Generate an offline reader. Only links, symbolic evidence and numerical ranks."""

from common_a import AD, read, indexed, cases
import json
from collections import defaultdict


def encode():
    names = read("locations.csv.gz")
    cards = defaultdict(list)
    for r, n in zip(read("candidates.csv"), names, strict=True):
        assert all(r[k] == n[k] for k in ("issue", "file", "byte"))
        flags = [
            k
            for k in [
                "site",
                "frame",
                "from_stack",
                "to_stack",
                "from_site",
                "to_site",
                "data_flow",
                "todo",
                "changes",
            ]
            if int(r[k])
        ]
        cards[r["issue"]].append(
            [
                int(r["rank"]),
                n["path"],
                (n["owner"] + "." if n["owner"] else "") + n["method"],
                int(n["arity"]),
                int(r["lo"]),
                int(r["hi"]),
                int(r["match"]),
                flags,
                int(r["logs"]),
                int(r["add_headers"]),
                int(r["add_jvm"]),
            ]
        )
    allrows = cases()
    reserve = indexed(read("follow_rows.csv"))
    audit = indexed(read("name_audit.csv"))
    out = []
    fields = "issue repo hard_clean strict_clean priority high novelty unmodified hints n_graph can_graph can_gate can_gate_flow can_jvm can_headers can_calls log_lines anchored ambiguous request_hint thread_hint text calls headers jvm graph shuffle history fusion gate gate_flow mask measures".split()
    for r in read("casebook.csv"):
        k = r["issue"]
        a = allrows[k]
        b = audit[k]
        rr = {t: int(r[t]) if r[t].isdecimal() else r[t] for t in fields}
        rr.update(
            parent=a["parent"],
            fix=a["fix"],
            cards=sorted(cards[k]),
            clean_name=int(not int(b["add_jvm_method"]) and not int(b["add_jvm_file"])),
            later=int(reserve[k]["extra3"]),
            standard=int(reserve[k]["extra0"]),
        )
        assert (
            sum(x[6] for x in rr["cards"]) > 0
            if 0 < rr["graph"] <= 10
            else not any(x[6] for x in rr["cards"])
        )
        out.append(rr)
    return json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )


if __name__ == "__main__":
    (AD / "explore.html").write_text(
        (AD / "viewer.in").read_text().replace("/*DATA*/", encode())
    )
