"""The whole command on the example of the README: the cause is in another file than the failing line."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
SHOP = ROOT / "examples" / "shop"


def run(*args):
    command = [sys.executable, "-m", "src.javagraph", "--repo", str(SHOP / "src"), "--log", str(SHOP / "shop.log"), *args]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def test_cause_is_first(tmp_path):
    out = tmp_path / "out.json"
    done = run("--entry", "shop.Main.main", "--json", str(out))
    assert done.returncode == 0, done.stderr
    found = json.loads(out.read_text())
    assert found["failure"]["written_by"] == ["Sender.deliver (shop/Sender.java:24)"]
    first = found["ranked"][0]
    assert (first["method"], first["file"]) == ("Settings.load", "shop/Settings.java")
    assert first["path"][-1] == "written in Settings.load (Settings.java:18)"
    assert "RemoteSettings.refresh" not in {row["method"] for row in found["ranked"]}      # its log line is absent


def test_unknown_line_is_an_error():
    done = run("--at", "no such text")
    assert done.returncode == 1 and "no such line" in done.stderr
