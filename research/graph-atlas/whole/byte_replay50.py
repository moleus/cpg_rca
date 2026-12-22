"""Independently serialize a verification replay. Refuse missing historical outputs."""
import runpy
import sys
import tempfile
from hashlib import sha256
from pathlib import Path


def main():
    mod, *args = sys.argv[1:]
    if not __debug__ or mod not in (
        "replay50", "origins51", "origin_roots51", "reach52", "rotate53", "anchor_paths54"
    ):
        raise ValueError("use a supported replay with assertions enabled")
    if mod in ("replay50", "reach52"):
        from whole import fit_audit as writer
        assert args[-1:] == ["--verify"]
    else:
        from whole import cuts43 as writer
        if mod in ("origins51", "rotate53"):
            assert args[0] == "verify"
    original = writer.save
    seen = set()

    def compare(path, values):
        assert path.is_file() and path not in seen
        before = path.read_bytes()
        original(path, values)
        with tempfile.TemporaryDirectory() as work:
            fresh = Path(work) / path.name
            original(fresh, values)
            assert before == fresh.read_bytes() == path.read_bytes(), path
        seen.add(path)
        print(sha256(before).hexdigest(), path.name, flush=True)

    writer.save = compare
    try:
        sys.argv = [mod, *args]
        runpy.run_module("whole." + mod, run_name="__main__")
    finally:
        writer.save = original
    assert len(seen) == dict(replay50=3, origins51=4, origin_roots51=1,
                             reach52=4, rotate53=2, anchor_paths54=2)[mod]


if __name__ == "__main__":
    main()
