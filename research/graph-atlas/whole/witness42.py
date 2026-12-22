"""Store anonymous vectors for triggered reports after exact recall of the frozen replay."""
import lzma
from pathlib import Path
import sys
from atlas.ninth import descriptions,wave
from atlas.ninth_graph import sources
from whole import replay42 as run


def main():
    ref=run.st.read(run.DEST/(wave+"-receipts.csv"))
    assert any(r["rules"] for r in ref)
    receipts,data=run.score(wave,Path(sys.argv[2]),sources,descriptions())
    run.save(wave,"receipts",receipts,True)
    cases,edits=run.evaluate(wave,data,receipts)
    run.save(wave,"paired",cases,True)
    run.save(wave,"edits",edits,True)
    raw=bytearray()
    for r in ref:
        if not r["rules"]:
            continue
        ranks,marks,rotated=data[r["issue"]]
        for name in run.BASES:
            raw.extend(ranks[name].astype("<i4").tobytes())
        raw.extend(marks.tobytes())
        raw.extend(rotated.tobytes())
    dest=run.DEST/(wave+"-active.xz")
    if not dest.exists():
        with lzma.open(dest,"xb",preset=3) as f:
            f.write(raw)
    assert lzma.decompress(dest.read_bytes())==raw
    print(wave,"verified vectors",len(raw)//10)


if __name__=="__main__":
    assert __debug__ and sys.argv[3:]==[]
    main()
