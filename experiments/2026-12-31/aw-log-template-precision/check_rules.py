"""Contract checks against a patched checkout, using no release-specific terms."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from src.online.java_match import compile_parts
from src.online.trie_matcher import ServiceTrieMatcher


def check():
    rules = {
        "int": (["0", "-2147483648", "2147483647"], ["null", "+1", "01", "-0", "1.5", "2147483648", "１"]),
        "long": (["-9223372036854775808"], ["9223372036854775808", "3e5"]),
        "java.lang.Integer": (["null", "0"], ["NULL", " 3"]),
        "boolean": (["true", "false"], ["null", "True", "0"]),
        "java.lang.String": (["file-7", "два", "a" * 64], ["", "a" * 65, "two words"]),
        "detail": (['Bad path: "drive-3"', "null"], ["", "arbitrary free message"]),
    }
    for kind, (yes, no) in rules.items():
        accepts = compile_parts(["Stage (", kind, ") done."])
        assert all(accepts("Stage (" + v + ") done.") for v in yes)
        assert not any(accepts("Stage (" + v + ") done.") for v in no)
        assert not accepts("Stage (" + yes[0] + ") doneX")
    for parts in (None, [], ["", "int", " file"], ["Stage ", "int", "", "int", "."],
                  ["File ", "unknown", "."], ["Code ", "java.lang.Object", "."]):
        assert compile_parts(parts) is None
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "trie.json"
        payload = {"templates": [{"call_node_id": site, "raw_template": "task <*>"} for site in ("1", "2")]}
        path.write_text(json.dumps(payload))
        assert not ServiceTrieMatcher(path).match("task 2")
        assert not ServiceTrieMatcher(None).match("task 2")
        payload["java_parts_v1"] = {"1": ["task ", "int", ""], "2": ["task ", "unknown", ""]}
        path.write_text(json.dumps(payload))
        assert not ServiceTrieMatcher(path).match("task 2")
        payload["java_parts_v1"]["2"][1] = "long"
        path.write_text(json.dumps(payload))
        assert ServiceTrieMatcher(path).match_call_node_ids("task 2") == {"1", "2"}
    print("Rule checks passed")


if __name__ == "__main__":
    check()
