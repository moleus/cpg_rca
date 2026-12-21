"""Re-read one complete pre-fix tree at a time and verify the sole Git link as metadata."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from .eighteenth_policy import family
from .ninth import cache, descriptions, expected, wave, write_csv
from .ninth_graph import by_key, sources
from .sixteenth_sources import record


def check():
    assert __debug__ and wave=="eighteenth" and expected==35
    assert os.environ["GIT_NO_LAZY_FETCH"]==os.environ["GIT_NO_REPLACE_OBJECTS"]=="1"
    pins=by_key(wave+"-census")
    assert len(pins)==expected and pins.keys()==descriptions().keys()
    rows=[]
    for key,pin in pins.items():
        assert pin["nonregular_java"]==pin["submodules"]=="0"
        assert int(pin["links"])==(key=="HTRACE-372")
        if int(pin["links"]):
            git=["git","-C",cache/(pin["repo"]+".git"),"ls-tree","-rz",pin["tree"]]
            items=subprocess.check_output(git).split(b"\0")
            link,=[x for x in items if x.startswith(b"120000 ")]
            target=b"../../htrace-webapp/src/main/webapp"
            oid=hashlib.sha1(b"blob "+str(len(target)).encode()+b"\0"+target).hexdigest()
            assert oid=="aefd68d0d32373e9dc1ad8c96ed284f98d4362c6"
            assert link==b"120000 blob "+oid.encode()+b"\thtrace-htraced/go/web"
            resources=[x for x in items if b"\thtrace-webapp/src/main/webapp/" in x]
            assert len(resources)==42 and not any(x.endswith(b".java") for x in resources)
        rows.append(record(pin,sources(pin)))
    for col in ("issue","parent","tree"):
        assert len({r[col] for r in rows})==expected
    for group,n,total in [("separate",28,56163),("related",7,3545)]:
        part=[r for r in rows if family(r["issue"])==group]
        assert len(part)==n and sum(r["paths"] for r in part)==total
    write_csv(Path(sys.argv[2]),rows)


if __name__=="__main__":
    check()
