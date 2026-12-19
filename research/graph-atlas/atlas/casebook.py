from .sets import collection
import gzip, json, sys, re
from .fresh import build, cache, configure
from .changes import edits
from .data import root, queries
from .report import by_key


def show(wave, keys):
    if wave == "dev":
        refs = by_key("zookeeper") | by_key("flink")
        fields = queries()
    else:
        refs = by_key(collection(wave) + "-pairs")
        configure()
        fields = dict(build.reports(cache))
    for k, r in by_key("mechanism-" + wave).items():
        if (
            keys
            and k not in keys
            or not keys
            and (r["scope"] != "remote" or int(r["on_stack"]))
        ):
            continue
        p = r["repo"]
        data = json.loads(
            gzip.decompress((root / "remote" / p / (k + ".gz")).read_bytes())
        )
        plus, minus, h = edits(p, refs[k])
        print(k, fields[k]["summary"][:115])
        for name in ("anchors", "stack", "gold"):
            print(
                name,
                " ".join(
                    x.split("/")[-1].split(".java")[0] + "." + x.split(" ")[-1]
                    for x in data[name][:3]
                ),
            )
        print(" -", " ".join(minus)[:200])
        print(" +", " ".join(plus)[:230])
        desc = fields[k]["description"] or ""
        if keys:
            print(re.sub(r"\s+", " ", desc)[:380])
            print(*[s[:160] for s in list(build.lines(desc))[:3]], sep="\n")


if __name__ == "__main__":
    show(sys.argv[2], sys.argv[3:])
