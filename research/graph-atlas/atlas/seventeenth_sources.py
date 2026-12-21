"""Attest complete source bytes for every parent, including zero-label reports."""
import os
import sys
from pathlib import Path

from .ninth import descriptions, expected, wave, write_csv
from .ninth_graph import by_key, sources
from .sixteenth_sources import record


def check():
    assert __debug__ and wave == "seventeenth"
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    pins = by_key(wave + "-census")
    assert len(pins) == expected and pins.keys() == descriptions().keys()
    rows = [record(r, sources(r)) for r in pins.values()]
    for col in ("issue", "parent", "tree"):
        assert len({r[col] for r in rows}) == expected
    assert sum(r["paths"] for r in rows) == 74413
    write_csv(Path(sys.argv[2]), rows)


if __name__ == "__main__":
    check()
