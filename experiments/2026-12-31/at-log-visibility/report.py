"""Release only aggregate results for the four CLI builds and the small controls."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

work = Path(sys.argv[1]).resolve()
os.chdir(work)
sys.path.insert(0, str(work / "ac_ref"))
from language import Machine, compare, event, literal

modes = ("base", "off", "flow", "on")


def read(path):
    return json.loads(Path(path).read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hashes(path):
    return {p.name: digest(p.read_bytes()) for p in path.glob("*.json")}


def load(folder, expected):
    data = {}
    rows = read(folder/"index.json")
    assert len(rows) == expected and read(folder/"summary.json")["entrypoints_ok"] == expected
    for row in rows:
        assert row["status"] == "ok"
        fsm = read(folder/row["fsm_file"])
        flow = read(folder/row["flow_file"])
        root = row["entrypoint_full_name"]
        assert fsm["entrypoint_full_name"] == flow["entrypoint_full_name"] == root
        assert fsm["entrypoint_node_id"] == flow["entrypoint_node_id"]
        assert root not in data
        data[root] = (fsm, flow)
    return data


def epsilon_or_one(machine, e):
    expected = dict(states=[{"id":"s"},{"id":"t"}], start_states=["s"], terminal_states=["s","t"],
                    transitions=[dict(e, source_segment_id="s", target_segment_id="t")])
    assert compare(Machine(expected), machine)["equal"]


def analyze(mode, mre):
    folder = Path(f"at/mre-{mode}/probe" if mre else f"at/{mode}/cli")
    original = Path("at/mre-base/probe" if mre else "at/base/cli")
    size = 6 if mre else 43
    base = load(original, size)
    actual = load(folder, size)
    assert list(base) == list(actual)
    if mode in ("base","off"):
        assert hashes(original) == hashes(folder)
    changed, different_flow = [], []
    added, removed, sites = set(), set(), set()
    trie = read(folder/"trie.json")["templates"]
    assert len(trie) == (4 if mre else 1)
    for root, (fsm, flow) in actual.items():
        old, old_flow = base[root]
        assert old["entrypoint_node_id"] == fsm["entrypoint_node_id"]
        assert set(flow["methods"]) == set(old_flow["methods"])
        if old_flow != flow:
            different_flow.append(fsm["entrypoint_name"])
        first, last = (set(event(e) for e in f["transitions"]) for f in (old, fsm))
        added.update((root, x) for x in last-first)
        removed.update((root, x) for x in first-last)
        sites.update(x[1] for x in last)
        for e in fsm["transitions"]:
            owner = flow["methods"][e["method_full_name"]]
            assert owner["method_node_id"] == e["method_node_id"]
            assert any(e["log_call_node_id"] in n["call_node_ids"] for n in owner["nodes"])
            assert any(e["log_call_node_id"]==t["call_node_id"] and e["template"]==t["raw_template"] for t in trie)
        same = compare(Machine(old), Machine(fsm))["equal"]
        exact = lambda edge: edge["template"]
        assert same == compare(Machine(old, exact), Machine(fsm, exact))["equal"]
        if same:
            assert old == fsm
        else:
            changed.append(fsm["entrypoint_name"])
            assert Machine(old).accepts([]) and not old["transitions"]
            edge, = fsm["transitions"]
            epsilon_or_one(Machine(fsm), edge)
            if not mre:
                assert root.endswith(".getOptionObject:java.lang.Object(char)")
                assert edge["method_full_name"].endswith(".getOptionObject:java.lang.Object(java.lang.String)")
    expected = (["direct","wrapper"] if mre else ["getOptionObject"]) if mode in ("flow","on") else []
    assert sorted(changed) == expected and not removed and len(added) == len(expected)
    if not mre:
        assert different_flow == changed
    summary = dict(roots=size, changed_languages=sorted(changed), equal_languages=size-len(changed),
                   changed_flows=sorted(different_flow), visible_sites=len(sites), templates=len(trie),
                   added_root_events=len(added), dropped_root_events=len(removed),
                   transitions=sum(len(f["transitions"]) for f,_ in actual.values()),
                   json_sha256=digest(json.dumps(hashes(folder), sort_keys=True).encode()))
    if mre:
        by_name = {f["entrypoint_name"]: Machine(f,literal) for f,_ in actual.values()}
        words = [x.splitlines() for x in Path("at/mre.stderr").read_text().split("@")[1:]]
        missed = [r for r,*word in words if not by_name[r].accepts(word)]
        summary.update(witnesses=len(words), missed=missed, accepted=len(words)-len(missed))
        assert missed == (["guarded"] if expected else ["wrapper", "direct", "guarded"])
        assert not by_name["existing"].accepts(["after","before"])
        assert not by_name["silent"].accepts(["direct error"])
        assert not by_name["twice"].accepts(["bad input"])
    else:
        if mode != "off":
            repeat = hashes(Path("at/repeat-"+mode))
            assert repeat == {k:v for k,v in hashes(folder).items() if k!="summary.json"}
            summary["repeat_identical_files"] = len(repeat)
        tests = re.search(r"^(\d+) passed in ", Path(f"at/{mode}.tests").read_text(), re.M)
        assert tests and int(tests[1]) == 38
        summary["project_tests"] = int(tests[1])
    return summary


def main():
    result = {}
    for mode in modes:
        result[mode] = dict(commons=analyze(mode, False), probe=analyze(mode, True))
    zero = load(Path("at/zero/probe"), 6)
    assert not next(fsm for fsm,_ in zero.values() if fsm["entrypoint_name"]=="wrapper")["transitions"]
    result["depth_zero_wrapper_transitions"] = 0
    result["stages"] = {m: read("at/trace-"+m+".json") for m in ("base","flow","on")}
    result["runtime"] = read("at/runtime.json")
    for mode in modes:
        r = result["runtime"][mode]
        assert r["completed"] == (2 if mode=="on" else 0)
        if mode in ("flow","on"):
            assert r["supplied_correct_ids"] == 2 and r["supplied_wrong_ids"] == 0
    times = {p.stem: read(p) for p in Path("at").glob("*.cost")}
    assert set(times) == set(modes)|{"repeat-"+m for m in ("base","flow","on")}
    assert all(c.get("exit",0)==0 for c in times.values())
    result["input_sha256"] = {name: digest(Path(p).read_bytes()) for name,p in
        [("cli_dot","services/cli/export.dot"),("probe_dot","at/mre/probe/export.dot"),
         ("jvm_cli","at/commons.stderr"),("jvm_probe","at/mre.stderr")]}
    for key,obj in (("metrics",result),("costs",times)):
        Path("at/"+key+".json").write_text(json.dumps(obj, sort_keys=True, indent=2)+"\n")
    print("All four CLI configurations checked, including every root and method set.")


if __name__ == "__main__":
    main()
