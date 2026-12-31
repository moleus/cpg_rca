"""Cross-check full artifacts locally, then retain only counts, costs and hashes."""
from pathlib import Path
import hashlib
import json
import os
import re
import sys

lab, at = [Path(x).resolve() for x in sys.argv[1:]]
os.chdir(lab)
scores, costs = {}, {}


def load(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(directory):
    return {f.name: digest(f) for f in directory.glob("*.json")}


def check_catalogs(dirs):
    control, off, typed = dirs
    baseline = files(control)
    assert baseline and baseline == files(off)
    changed = files(typed)
    assert changed.pop("trie.json") != baseline.pop("trie.json") and changed == baseline
    payload = load(typed/"trie.json")
    parts = payload.pop("java_parts_v1")
    assert set(parts) == {str(t["call_node_id"]) for t in payload["templates"]}
    assert payload == load(control/"trie.json")
    return {"unchanged_off": len(baseline)+1, "unchanged_typed": len(baseline),
            "side_table_bytes": (typed/"trie.json").stat().st_size - (control/"trie.json").stat().st_size}


for group in ("cli", "dev", "hold"):
    release = group == "cli"
    graphs = Path("services/cli" if release else group+"/services/fixture")
    stderr = Path("at/commons.stderr" if release else group+"/run-1.stderr")
    metrics = scores[group] = {"dot_sha256": digest(graphs/"export.dot"),
                               "jvm_sha256": digest(stderr)}
    times = costs[group] = {}
    if release:
        pinned = load(at/"results/metrics.json")
        assert metrics["jvm_sha256"] == pinned["input_sha256"]["jvm_cli"]
        metrics["at_dot_sha256"] = pinned["input_sha256"]["cli_dot"]
        ref = load(Path("at/reference.json"))
        for mode in ("base", "on"):
            assert ref[mode] == pinned["runtime"][mode]
        metrics["same_at_reference"] = True
        metrics["at_harness_typed"] = load(Path("replay/result.json"))["typed"]
        dirs = [Path(name)/"cli" for name in ("at/on", "aw/off", "aw/typed")]
        stats = load(Path("loader.json"))
        times["initial_import_seconds"] = stats.pop("loader_seconds")
        metrics["graph"] = stats
    else:
        assert digest(Path(group)/"run-2.stderr") == metrics["jvm_sha256"]
        dirs = [Path(group)/"build"/mode/"fixture" for mode in ("on", "off", "typed")]
    metrics["catalog_checks"] = check_catalogs(dirs)
    for mode in ("base", "on", "off", "typed"):
        source = Path("scores")/group/mode
        metrics[mode] = load(source/"score.json")
        times[mode] = load(source/"cost.json")
        if release:
            path = Path("at" if mode in {"base", "on"} else "aw")/(mode+".tests")
            count, = re.findall(r"(\d+) passed", path.read_text())
            metrics[mode]["tests_passed"] = int(count)
    for mode, directory in zip(("on", "typed"), (dirs[0], dirs[2])):
        standard = files(directory)
        if release:
            standard.pop("summary.json")
            repeated = files(Path("repeat")/mode/"cli")
            times[mode]["repeat_after_import"] = load(Path("repeat")/mode/"repeat.cost")
        else:
            repeated = files(Path(group)/"build"/(mode+"2")/"fixture")
        assert standard == repeated and standard
        metrics[mode]["same_files_on_repeat"] = len(standard)
dest = Path("results")
dest.mkdir(exist_ok=True)
for name, data in [("metrics", scores), ("costs", costs)]:
    (dest/(name+".json")).write_text(json.dumps(data, sort_keys=True, indent=2)+"\n")
