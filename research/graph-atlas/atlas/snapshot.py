import sys, zipfile, math, gzip, json
from .compare import waves
from .data import root
from .report import by_key


def pack(wave):
    expected = by_key("mechanism-" + wave)
    found = set()
    with zipfile.ZipFile("remote-" + wave + ".zip", "w") as archive:
        for p in waves[wave]:
            for path in sorted((root / "remote" / p).glob("*.gz")):
                data = path.read_bytes()
                d = json.loads(gzip.decompress(data))
                k = d["issue"]
                assert (
                    k == path.stem
                    and k not in found
                    and expected[k]["repo"] == p == d["repo"]
                )
                assert d["scope"] == expected[k]["scope"] and int(
                    expected[k]["candidates"]
                ) == len(d["features"])
                for key, vals in d["features"].items():
                    assert (
                        ".java:" in key
                        and len(vals) == 40
                        and all(math.isfinite(x) for x in vals)
                    )
                assert set(d) == set(
                    "issue repo scope methods gold anchors stack features".split()
                )
                assert sum(k in d["features"] for k in d["gold"]) == int(
                    expected[k]["retrieved"]
                )
                found.add(k)
                archive.writestr(zipfile.ZipInfo(f"remote/{p}/{path.name}"), data)
    assert found == expected.keys()


if __name__ == "__main__":
    pack(sys.argv[2])
