"""The whole command on the example of the README: the cause is in another file than the failing line."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
SHOP = ROOT / "examples" / "shop"


def run(*args):
    command = [sys.executable, "-m", "src.javagraph", "--repo", str(SHOP / "src"), "--log", str(SHOP / "log.txt"), *args]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def test_cause_is_among_the_first_three(tmp_path):
    out = tmp_path / "out.json"
    done = run("--entry", "shop.Main.main", "--json", str(out))
    assert done.returncode == 0, done.stderr
    found = json.loads(out.read_text())
    assert found["failure"]["written_by"] == ["Sender.deliver (shop/Sender.java:23)"]
    cause = next(row for row in found["ranked"][:3] if row["method"] == "Settings.load")
    assert cause["file"] == "shop/Settings.java"
    assert cause["path"] == ["Sender.deliver (Sender.java:23)", "variable limit (Sender.java:19)", "result of Settings.timeout (Settings.java:22)",
                             "field Settings.timeout", "written in Settings.load (Settings.java:18)"]
    assert "RemoteSettings.refresh" not in {row["method"] for row in found["ranked"]}      # its log line is absent


def test_unknown_line_is_an_error():
    done = run("--at", "no such text")
    assert done.returncode == 1 and "no such line" in done.stderr
