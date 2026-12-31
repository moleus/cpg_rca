"""CLI smoke test with real installed packages and two services, failure first."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pydot
import pyparsing as pp
from release import files, digest, sha


# A small library task prints a receipt, calls an internal helper, then finishes.
GOOD = r'''digraph receipt {
  # a real comment
  1 [label="METHOD", NAME="printReceipt", FULL_NAME="Desk.printReceipt", IS_EXTERNAL="false"]
  2 [label="METHOD", NAME="total", FULL_NAME="Desk.total", IS_EXTERNAL="false"]
  3 [label="CALL", NAME="println", METHOD_FULL_NAME="Console.println", CODE="println(start)"]
  4 [label="LITERAL", ARGUMENT_INDEX="1", CODE="&quot;Receipt #17 // open&quot;"]
  5 [label="CALL", NAME="total", METHOD_FULL_NAME="Desk.total", CODE="total()"]
  6 [label="CALL", NAME="println", METHOD_FULL_NAME="Console.println", CODE="println(end)"]
  7 [label="LITERAL", ARGUMENT_INDEX="1", CODE="&quot;Paid /* thank you */&quot;"]
  8 [label="METHOD_RETURN"]
  9 [label="METHOD_RETURN"]
  1 -> 3 [label="AST"]; 1 -> 5 [label="AST"]; 1 -> 6 [label="AST"]
  1 -> 8 [label="AST"]; 2 -> 9 [label="AST"]
  3 -> 4 [label="AST"]; 6 -> 7 [label="AST"]
  1 -> 3 [label="CONTAINS"]; 1 -> 5 [label="CONTAINS"]; 1 -> 6 [label="CONTAINS"]
  1 -> 3 -> 5 -> 6 -> 8 [label="CFG"] // printed in order
  2 -> 9 [label="CFG"] /* helper */
}'''
BAD = "digraph route {\n" + "".join(
    f's{i} -> s{i+1} [label="stop {i}"];\n' for i in range(256)
) + "\ts256 -> ;\n}"


def run(root, variant, fast, backend):
    output = root / "out"
    command = [sys.executable, str(Path(variant, "builder.py").resolve()),
               "--services-dir", ".", "--output-dir", "out"]
    if fast:
        command.append("--fast-dot")
    result = subprocess.run(command, cwd=root, capture_output=True, check=True)
    tree = files(output)
    failed, ok = json.loads(tree["services_index.json"])
    assert failed["status"] == "error" and failed["error"].startswith("ValueError:")
    assert failed["service"] == "bad" and not any(k.startswith("bad/") for k in tree)
    assert ok["service"] == "receipt" and ok["templates"] == 2
    assert (ok["entrypoints_ok"], ok["entrypoints_error"]) == (1, 0)
    fsm, = [json.loads(v) for k, v in tree.items() if k.endswith(".fsm.json")]
    assert len(fsm["states"]) >= 2 and fsm["transitions"]
    assert len(tree) == 6 and "receipt/trie.json" in tree
    assert b"line:258" in result.stdout and result.stdout.count(b"^") == 1
    log = result.stderr.decode()
    assert "1/2" in log and "ValueError:" in log
    events = [line.split("] ", 1)[1] for line in log.splitlines() if "dot_parse " in line]
    prefix = "dot_parse backend=" + backend
    assert events == ([prefix + " status=error result=empty", prefix + " status=ok"] if fast else [])
    return tree, result.stdout, (len(fsm["states"]), len(fsm["transitions"]))


def check(pair):
    assert not sys.flags.optimize and os.environ["PYTHONHASHSEED"] == "0"
    assert pair == f"{pydot.__version__}/{pp.__version__}"
    backend = "guard reason=pinned" if pair == "4.0.1/3.3.2" else "pydot reason=version"
    ref = None
    for variant, fast in [("base", False), ("ba", False), ("ba", True), ("ba", True)]:
        with tempfile.TemporaryDirectory(dir=".") as name:
            root = Path(name)
            for service, text in [("bad", BAD), ("receipt", GOOD)]:
                (root / service).mkdir()
                (root / service / "export.dot").write_text(text, encoding="utf-8")
            current = run(root, variant, fast, backend)
            if ref is None:
                ref = current
            assert current == ref
    tree, stdout, fsm = ref
    return dict(pydot_pyparsing=pair, opt_in=backend, cli_runs=4, exits=[0] * 4,
                tree_sha256=digest(tree), diagnostic_sha256=sha(stdout),
                files=len(tree), fsm_states=fsm[0], fsm_transitions=fsm[1],
                bad_service="ValueError", receipt="ok")


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1]), sort_keys=True))
