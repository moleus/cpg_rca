"""Load pinned first-party code. Network acquisition of AO inputs is explicit."""
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
PINS = {
    "AH": ("3fed99fd8ba45c0dee774f335ad544bf0c77df27", "ah-label-mapper"),
    "AO": ("e0bda5ad4d1c2ee6316c1121b54241b8d766c739", "ao-label-mapper-recheck"),
    "B": ("b5c2b1388d312e16b798d3a7bc7eb018d737c756", "b-recall"),
    "J": ("917d77c4f2560f2e05ecb62642ae2f86cfce8710", "j-recall-generalization"),
    "Q": ("4397ad99e1c164728deb8ecfb196c275a5873293", "q-ground-truth"),
}
LOCKS = {".diff": "9f7e819dbc57b92b796f7418fcece9e553f7e362ad7b3b9938855524e9d13ac3",
         ".src.patch": "46ee51a25525660357fe7af38998656c7921cc0546f1e7b1e4823e9d21a2ee9e",
         ".jar": "11cbda4e782cd961398290e17d60eaca963400fecfbc5d2603360763567cda99"}


def digest(raw):
    return sha256(raw).hexdigest()


def show(pin, path):
    commit, folder = PINS[pin]
    return ["git", "show", f"{commit}:experiments/2026-12-31/{folder}/{path}"]


def read(pin, path):
    if path.endswith(".csv"):
        raise ValueError("No result tables")
    return subprocess.check_output(show(pin, path), cwd=ROOT)


def frame(pin):
    # Project only ID/project/cohort/reason/time fields. Other columns never
    # reach Python, the mapper, the reference, logs, or the experiment cache.
    assert pin == "J"
    with subprocess.Popen(show(pin, "results/paired.csv"), cwd=ROOT, stdout=subprocess.PIPE) as p:
        raw = subprocess.check_output(["cut", "-d,", "-f1-9"], stdin=p.stdout)
        assert p.wait() == 0
    data = csv.DictReader(raw.decode().splitlines())
    assert data.fieldnames == ("id project cohort reason opened pre_open_ms open_attach_ms "
                               "attach_resolve_ms resolve_post_ms").split()
    return [r for r in data if r["cohort"] == "confirmed"]


def stage(where, public):
    for pin, names in [
        ("AH", "java_labels.py projection.py corpus.py test_labels.py integration.patch synthetic.json"),
        ("AO", "bridge.py cases.py reference.py inputs.py" if public else "bridge.py inputs.py"),
    ]:
        for name in names.split():
            (where / name).write_bytes(read(pin, name))


def verify(cache):
    checked = {}
    for suffix, lock in LOCKS.items():
        paths = sorted(cache.glob("*" + suffix))
        fingerprint = digest("".join(f.name+" "+digest(f.read_bytes())+"\n" for f in paths).encode())
        if fingerprint != lock:
            raise ValueError("AO source panel unavailable or changed "+suffix)
        checked[suffix] = dict(count=len(paths), sha256=lock)
    return checked


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    assert __debug__ and sys.argv[1] == "--fetch" and len(sys.argv) == 3
    cache = Path(sys.argv[2]).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp) / "isolated" / "AO"
        tmp.mkdir(parents=True)
        (Path(tmp) / "inputs.py").write_bytes(read("AO", "inputs.py"))
        sys.path.insert(0, str(tmp))
        import inputs
        inputs.ROOT, inputs.read, inputs.rows = ROOT, read, frame
        inputs.bpatches(cache, True)
        inputs.fetch_j(cache)
        print(verify(cache))
