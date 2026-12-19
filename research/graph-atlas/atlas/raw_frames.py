import re, json, html, gzip
from collections import Counter
from .data import root, queries
from .report import by_key, read, save

pattern = re.compile(
    r"(?<![\w$])([\w.$]+)\.([\w$<>]+)\s*\(\s*(?:([\w$]+)\.java(?::\d+)?|Unknown Source|Native Method)\s*\)"
)


def positions(desc):
    body = html.unescape(html.unescape(desc))
    for match in pattern.finditer(body):
        cls, name, file = match.groups()
        owner = cls.rsplit(".", 1)[-1]
        if name == "<init>":
            name = owner.rsplit("$", 1)[-1]
        if name.startswith("lambda$"):
            name = name.split("$")[1]
        yield (file or owner.split("$")[0], name)


def status(keys, frames):
    pairs = {(k.split(":")[0].split("/")[-1][:-5], k.split()[-1]) for k in keys}
    same = pairs & set(frames)
    return int(bool(same)), int(bool({k[0] for k in pairs} & {k[0] for k in frames}))


def audit():
    history = by_key("through-five")
    rows = [
        r
        for w in "study systems storage batch services dataapps frameworks content infra related".split()
        for r in read("stages-" + w)
        if int(r["strict"])
    ]
    selected = {r["issue"] for r in rows}
    qs = queries()
    for folder in ("fresh", "reserve", "next", "fourth", "fifth"):
        for p in (root / folder / "jira").glob("*/*.json"):
            for item in json.loads(p.read_bytes())["issues"]:
                if item["key"] in selected:
                    qs[item["key"]] = item["fields"]
    out = []
    for r in rows:
        k = r["issue"]
        d = json.loads(
            gzip.decompress((root / "remote" / r["repo"] / (k + ".gz")).read_bytes())
        )
        frames = list(positions(qs[k]["description"] or ""))
        visible, linked = status(d["gold"], frames)
        out.append(
            dict(
                issue=k,
                repo=r["repo"],
                historical=int(k in history),
                hit=history[k]["hit"] if k in history else "",
                frames=len(frames),
                frame_method=visible,
                frame_file=linked,
                original_outside=r["outside"],
            )
        )
    save("raw-frames", out)
    print(Counter((r["historical"], r["frame_method"], r["frame_file"]) for r in out))
    print("matches", [(r["issue"], r["hit"]) for r in out if r["frame_method"]])


if __name__ == "__main__":
    audit()
