"""Compare singleton logger replays with the published, full pre-change depth vectors."""
import tempfile
from hashlib import sha256
from pathlib import Path

from whole.fit_audit import ROOT, indexed, table, save
from whole.reach52 import older

PANEL = ROOT / "twentieth"
OUT = ROOT / "anchor_paths54"
TARGETS = ("NETBEANS-6401", "NETBEANS-3903")


def audit():
    graphs = indexed([r for r in table(PANEL / "graphs.csv") if r["view"] == "all"])
    labels = table(PANEL / "evaluation/edits.csv")
    old = {issue: (depth, ranks["registered"]) for issue, depth, ranks in older() if issue in TARGETS}
    rows = []
    for issue in TARGETS:
        graph = graphs[issue]
        depths, ranks = old[issue]
        receipt, = table(OUT / (issue + "-receipt.csv"))
        assert receipt["issue"] == issue and receipt["graph"] == graph["digest"]
        assert receipt["frames"] == graph["frameCalls"] and receipt["files"] == graph["parsed"]
        assert int(receipt["methods"]) == depths.shape[1] == int(graph["methods"])
        assert int(graph["logs"]) == int(graph["anchors"]) == 0
        edit, = table(OUT / (issue + "-edits.csv"))
        label, = (r for r in labels if r["issue"] == issue)
        assert edit["issue"] == issue and edit["id"] == label["id"] != receipt["logger"]
        i = int(label["id"]) - 1
        assert edit["registered"] == label["registered"] and ranks[i] == int(edit["registered"])
        logger = int(receipt["logger"]) - 1
        assert 0 <= logger < depths.shape[1]
        roots_before = int(graph["extra_deep_bothcall_roots"])
        assert int((depths[0] > 0).sum()) + roots_before == int(graph["extra_deep_bothcall_nodes"])
        delta = dict(loggerCallBefore=int(depths[0, logger]), loggerDataBefore=int(depths[1, logger]),
                     callRootsBefore=roots_before, callRootsAfter=roots_before + 1)
        for j, kind in enumerate(("call", "data")):
            before = int((depths[j] > 0).sum())
            after = int(receipt[kind + "Methods"])
            assert int(edit[kind + "Before"]) == depths[j, i]
            delta.update({kind + "Before": before, kind + "After": after, kind + "Delta": after - before})
        # The logger acquires role 1 from role 0. Depth-zero roots are excluded from positive counts.
        delta["callUnionBefore"] = delta["callBefore"] + roots_before
        delta["callUnionAfter"] = delta["callAfter"] + roots_before + 1
        assert delta["callUnionAfter"] >= delta["callUnionBefore"]
        if delta["loggerCallBefore"] > 0:
            assert delta["callUnionAfter"] == delta["callUnionBefore"]
        rows.append(dict(issue=issue, graph=graph["digest"], logger=receipt["logger"],
                         logCalls=receipt["logCalls"], frames=receipt["frames"], **delta,
                         id=edit["id"], registered=edit["registered"],
                         oldData=edit["dataBefore"], newData=edit["data"],
                         oldCall=edit["callBefore"], newCall=edit["call"]))
    return rows


if __name__ == "__main__":
    assert __debug__
    data = audit()
    result = OUT / "comparison.csv"
    save(result, data)
    with tempfile.TemporaryDirectory() as work:
        fresh = Path(work) / result.name
        save(fresh, data)
        assert fresh.read_bytes() == result.read_bytes()
        print(sha256(result.read_bytes()).hexdigest())
