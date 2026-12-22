"""Generate and validate typed syntax fragments, then attach by frozen file ID."""
import csv
from pathlib import Path
import sys
import lzma

from whole.language_inventory import selected, TEST, extension
from whole.language_syntax import GRAMMARS, analyze
from whole.native_sources import cases, read_blob, sha


def run(mirrors, scratch, out, group, direct=False):
    cache = {}
    out.mkdir(exist_ok=True, parents=True)
    cats = {"native"} if group == "native" else {"jvm", "scripts"}
    assert group in ("native", "other")
    with lzma.open(out / (group + "-files.csv.xz"), "wt", preset=3) as stream:
        writer = None
        for row in cases("all"):
            found = selected(mirrors, row)
            n = 0
            for path, (fid, key, kind) in sorted(found.items()):
                if kind not in cats:
                    continue
                ext = extension(path)
                raw = read_blob(scratch / "blobs", key)
                n += 1
                for grammar in GRAMMARS[ext].split():
                    if (key, grammar) not in cache:
                        try:
                            cache[key, grammar] = analyze(raw, grammar, scratch, direct=direct)
                        except Exception:
                            print("failed", row["issue"], fid, key, grammar, flush=True)
                            raise
                    stats = cache[key, grammar]
                    record = dict(issue=row["issue"], category=kind, file=fid, path_sha=sha(path),
                                  blob=key, size=len(raw), ext=ext, test=int(bool(TEST.search(path))),
                                  grammar=grammar, **stats)
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=record, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(record)
            print(row["issue"], n, len(cache), flush=True)


if __name__ == "__main__":
    assert __debug__
    run(*map(Path, sys.argv[1:4]), sys.argv[4], direct=sys.argv[5:] == ["--direct"])
