"""Re-serialize all committed replay outputs independently, including order proofs."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from hashlib import sha256
from whole import prefix56 as replay
from whole.fit_audit import save


def check(name, rows):
    published = replay.DEST / (name + ".csv")
    assert published.is_file()
    with TemporaryDirectory() as work:
        fresh = Path(work) / published.name
        save(fresh, rows)
        raw = fresh.read_bytes()
        assert published.read_bytes() == raw, published
        print(sha256(raw).hexdigest(), published, flush=True)


def main(wave, lab):
    assert __debug__ and os.environ["ATLAS_INTAKE"] == wave
    if wave == "summary":
        check("summary", list(replay.summary(True)) + list(replay.summary(False)))
        return
    assert wave in (*replay.WAVES, "twentyfirst")
    proofs, vectors = replay.score(wave, Path(lab))
    check(wave + "-proofs", proofs)
    reports, edits = replay.evaluate(wave, vectors)
    check(wave + "-reports", reports)
    check(wave + "-edits", edits)


if __name__ == "__main__":
    main(*sys.argv[1:])
