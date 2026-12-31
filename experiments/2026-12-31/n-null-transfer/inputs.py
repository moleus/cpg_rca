"""Public pins. N_ROOT is separate from results and is never published."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(os.environ.get("N_ROOT", "work")).resolve()
TMP = ROOT / "n-local"
D = "877aed980468367069ab1e627e43713f18fa8a1c"
SCALE = "7a52994627d074472e73dd4e043120b2e9551c34"
PINS = {
    "jhy/jsoup": "d90d57521d931db7bf7ee464a4c0a1a9293db088",
    "ben-manes/caffeine": "061f82c4baaf07f0469139e81fccb61800d626b2",
}
COUNTS = {"jhy/jsoup": 1131, "ben-manes/caffeine": 719}
FILES = {
    "d": (D, "experiments/2026-12-31/d-null", "graph.py predict.py prepare.py settle.py switch.cpp test_d.py"),
    "scale": (SCALE, "research/scale", "javafacts.py features.py observe.py slices.py snapshot.py"),
}
sys.path[:0] = [str(ROOT / sub) for sub in FILES]
sys.setrecursionlimit(20000)


def repo(name):
    assert name in PINS
    return ROOT / (name.rsplit("/", 1)[1] + ".git")


def git(name, *args):
    return subprocess.check_output(["git", "-C", str(repo(name)), *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def setup():
    ROOT.mkdir(parents=True, exist_ok=True)
    for name in PINS:
        if not repo(name).exists():
            subprocess.run(["git", "clone", "--bare", "--single-branch", "--no-tags",
                            f"https://github.com/{name}.git", str(repo(name))], check=True)
        assert git(name, "rev-parse", PINS[name] + "^{commit}").decode().strip() == PINS[name]
    source = ROOT / "pins.git"
    if not source.exists():
        subprocess.run(["git", "init", "--bare", str(source)], check=True)
    cmd = ["git", "-C", str(source)]
    subprocess.run(cmd + ["fetch", "--no-tags", "--depth=1", "https://github.com/moleus/cpg_rca.git", D, SCALE], check=True)
    for sub, (rev, path, files) in FILES.items():
        folder = ROOT / sub
        folder.mkdir(exist_ok=True)
        for f in files.split():
            (folder / f).write_bytes(subprocess.check_output(cmd + ["show", f"{rev}:{path}/{f}"]))
    subprocess.run(["g++", "-std=c++17", "-O3", "-fPIC", "-shared", "switch.cpp", "-o", "switch.so"],
                   cwd=ROOT / "d", check=True)
    subprocess.run([sys.executable, "-m", "unittest", "-q", "test_d"], cwd=ROOT / "d", check=True)


if __name__ == "__main__":
    assert __debug__
    setup()
