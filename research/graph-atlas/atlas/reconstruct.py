import os, sys, json, lzma, hashlib, zlib
from pathlib import Path
from .archive import lab, read, write, records


def prepare():
    (lab / "slates.json").write_bytes(
        lzma.decompress((lab / "slates.json.xz").read_bytes())
    )
    for name in ("cache", "audit", "frozen", "codegit"):
        (lab / name).mkdir(exist_ok=True)
    for k, data in records("features"):
        (lab / "frozen" / k).write_bytes(
            zlib.compress(json.dumps(sorted(data["rows"])).encode())
        )


def audit(project):
    os.chdir(lab)
    os.environ["REPOSITORIES"] = str(lab / "codegit")
    sys.path.insert(0, str(lab / "old/scripts"))
    import build

    if not Path("cache", project + ".done").exists():
        build.do(project)
    program = Path("program/relations.py").read_text()
    marker = "    meta.update(\n        dict(\n            realMethods="
    assert program.count(marker) == 1
    program = program.replace(
        marker, "    return set(scores), set(keys), set(keep), set(start)\n" + marker
    )
    module = {"__name__": "instrumented"}
    exec(compile(program, "program/relations.py", "exec"), module)
    g = module["Net"](project)
    targets = read(Path("targets.json"))
    for i, r in enumerate(read(Path("inputs", project + ".json"))):
        k = r["u"]
        output = Path("audit", k + ".json")
        if output.exists():
            continue
        files = build.files(r)
        g.update(files)
        scored, capped, original, anchors = module["process"](g, k)
        frozen = set(json.loads(zlib.decompress(Path("frozen", k).read_bytes())))
        gold = set(targets[k]["gold"])
        universe = g.mm.keys()
        assert original <= capped <= scored <= universe
        row = dict(
            issue=k,
            project=project,
            base=r["base"],
            files=len(files),
            parse_errors=sum(bool(x[-1]) for x in g.data.values()),
            methods=len(universe),
            anchors=len(anchors),
            gold=len(gold),
            mapped=len(gold & universe),
            reserved=len(original & gold),
            precap=len(scored & gold),
            capped=len(capped & gold),
            archived=len(frozen & gold),
            drift=len(frozen ^ capped),
            pool=len(scored),
            retained=len(capped),
            sha256=hashlib.sha256("\n".join(sorted(scored)).encode()).hexdigest(),
        )
        output.write_text(json.dumps(row))
        if i % 20 == 0:
            print(project, i, k, row["drift"], flush=True)
    g.bb.close()


if __name__ == "__main__":
    if sys.argv[2] == "prepare":
        prepare()
    elif sys.argv[2] == "report":
        data = [read(p) for p in sorted((lab / "audit").glob("*.json"))]
        assert len(data) == 1018
        write("reconstruction", data)
    else:
        import fcntl

        with (lab / "cache" / (sys.argv[2] + ".lock")).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            audit(sys.argv[2])
