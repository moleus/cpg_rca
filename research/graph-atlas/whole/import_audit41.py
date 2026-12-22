"""Public verification of the intake-20-only import evidence."""
from collections import Counter
import re
from whole.fit_audit import ROOT,table,indexed

DEST=ROOT/"type-origin41"


def main():
    old=table(ROOT/"slots40-member/first.csv")
    reads=Counter({(r["issue"],r["id"]):int(r["n"]) for r in old})
    inventory=indexed(table(DEST/"inventory.csv"))
    assert len(inventory)==6
    refs=indexed([r for r in table(ROOT/"twentieth/graphs.csv") if r["view"]=="all"])
    proof=table(DEST/"evidence.csv")
    for k,g in inventory.items():
        assert all(g[c]==refs[k][c] for c in ("repo","parent","tree"))
        assert sum(int(g[c]) for c in ("language","schema","build","config"))==int(g["paths"])
        assert re.fullmatch("[0-9a-f]{64}",g["manifest"])
    for row in proof:
        assert row["issue"] in inventory and int(row["line"])>0
        assert re.fullmatch("[0-9a-f]{40}",row["blob"])
        for c in ("sha256","line_sha256"):
            assert re.fullmatch("[0-9a-f]{64}",row[c])
    sites=table(DEST/"sites.csv")
    assert len(sites)==14 and Counter((s["issue"],s["id"]) for s in sites)==reads
    assert len({(s["issue"],s["path"],s["start"]) for s in sites})==14
    for s in sites:
        k=s["issue"]
        assert s["repo"]==inventory[k]["repo"] and s["parent"]==inventory[k]["parent"]
        assert int(s["line"])>int(s["import_line"])>0
        assert re.fullmatch("[0-9a-f]{64}",s["file_sha256"])
        assert int(s["namespace_matches"])==0 and int(s["descriptors"])>0
        evidence=[r for r in proof if r["issue"]==k]
        if s["status"]=="undetermined":
            assert not evidence and not s["candidate"]
        elif s["status"]=="descriptor_candidate":
            assert any(r["role"]=="dependency" and s["candidate"].endswith(":"+r["match"]) for r in evidence)
        else:
            assert s["status"]=="ant_conditional"
            assert {r["role"] for r in evidence}=={"flag","exclusion_guard","artifact_name","reference_class"}
    print(len(inventory),"trees",sum(int(r["paths"]) for r in inventory.values()),"paths",
          Counter(s["status"] for s in sites))


if __name__=="__main__":
    assert __debug__
    main()
