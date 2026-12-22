"""Compatibility entry point for the pinned historical driver. Never runs intake 21."""
from hashlib import sha256
import os
from pathlib import Path
import sys
import types
from collections import Counter


def checked(name, digest):
    source = Path("atlas", name + ".py").read_bytes()
    assert sha256(source).hexdigest() == digest
    return source.decode()


def replay():
    wave = os.environ["ATLAS_INTAKE"]
    assert __debug__ and wave in "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth".split()
    code = checked("state_replay", "d6cc615a0f62e722ae932f870ddd2be86b4a158045d7858fd90895d899d91ef4")
    checked("state_links", "1cb6b720011f9e08a9d5cc37f12d1133d9f3a20c3132786d09fa4cdc0382b34a")
    # Keep ranks and their hashes under the original model names.
    assert code.count("writers=") == 2
    driver = types.ModuleType("pinned_replay")
    exec(compile(code.replace("writers=", "writer_count="), "atlas/state_replay.py", "exec"), driver.__dict__)
    import atlas.state_links as links
    assert Path(links.__file__).resolve() == Path("atlas/state_links.py").resolve()
    original_ends = links.ends
    count = Counter()
    def observe(blob, owner):
        read, write = original_ends(blob, owner)
        if ("access", b"IfAbsent") in read:
            count["reads"] += 1
        if ("access", b"IfAbsent") in write:
            count["writes"] += 1
        return read, write
    original_combine = driver.combine
    cases = []
    def track(*args):
        count.clear()
        result = original_combine(*args)
        cases.append((count["reads"], count["writes"]))
        return result
    links.ends = observe
    driver.combine = track
    try:
        with driver.threadpool_limits(limits=1):
            driver.main()
    finally:
        links.ends = original_ends
    if sys.argv[2] != "summary":
        keys = driver.read(driver.DEST / (wave + "-receipts.csv"))
        rows = [dict(issue=r["issue"], readers=a, writers=b) for r,(a,b) in zip(keys,cases,strict=True)]
        driver.save(wave + "-ifabsent", rows, len(sys.argv) == 4)


if __name__ == "__main__":
    replay()
