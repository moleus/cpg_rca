"""Optional actual Joern integration test on one original synthetic Java file."""
from pathlib import Path
import os
import subprocess
import tempfile
import json

from predict import joern_edges
from test_u import controls, fixture

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    src = root / "blind" / "control"
    src.mkdir(parents=True)
    (src / "Sample.java").write_bytes(fixture())
    subprocess.run(["sh", "extract.sh"], env=dict(os.environ, WORK=tmp), check=True)
    graph = json.loads((root / "graphs" / "control.json").read_bytes())
    direct, field, mapped = joern_edges(controls(), graph)
    assert mapped == 55 and direct[0] == {53, 54} and not field[0]
    print("Synthetic adapter check passed with two concrete Joern targets.")
    from fork_graph import run
    from predict import encode
    query = dict(synthetic=dict(query="diagnosticStamp", snapshot="control", project="toy"))
    (root / "blind" / "inputs.json").write_bytes(encode(query))
    run(root / "blind", root / "upstream", root / "fork.json")
    fork = json.loads((root / "fork.json").read_bytes())
    assert fork["predictions"]["synthetic"]["offers"] == [53, 54]
    print("Synthetic adapter check passed with the same two fork targets.")
