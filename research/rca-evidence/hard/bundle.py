"""Pack only numerical features keyed by pre-patch file ordinal and byte offset.
Leave labels in the original Deep answer files. No ranking reads issue summaries.
"""

from common_h import TEMP, HERE, jsondata, by, table, indexed, write
import gzip, json, sys
import numpy as np

DIRECT = "file byte logs diag throw frames priority s_log s_diag s_throw s_stack s_pri tokens span frame frame_line site stack_file site_file from_stack to_stack near_stack from_site to_site near_site second degree".split()
TEXT = "file_log file_diag plain body masked severe literal residue within".split()
ROUTES = "caller all nearest typed_all typed_nearest value guard flow typed_flow argument param_caller catch returned state exit".split()
FIELDS = ["all_mentions", "writer", "assignment", "rotated"]
FEATURES = DIRECT + TEXT + ROUTES + FIELDS
COL = {name: i for i, name in enumerate(FEATURES)}
HEADER = "universe stack_rows matched_stack matched_line printed matched_site typed_edges adjacent probe".split()
STORE = HERE / "numeric"


def records(path):
    with gzip.open(path, "rb") as f:
        for header in f:
            tag, key, *nums = header.decode().split()
            assert tag == "@"
            attrs = dict(zip(HEADER, map(int, nums), strict=True))
            block = b"".join(next(f) for j in range(attrs["probe"]))
            yield (
                key,
                attrs,
                np.fromstring(block, sep=" ", dtype=np.int32).reshape(-1, len(DIRECT)),
            )


def pack(part, matrix, diag):
    # Include the older name, local-line and slice candidates missed by the new rankers.
    extra = {}

    def add(i, j, name, x):
        dest = extra.setdefault((i, j), {})
        dest[name] = max(dest.get(name, 0), x)

    for name in TEXT[2:]:
        for f, b, rk in part["methods"][name]:
            add(f, b, name, rk)
    for entry in part["sites"]:
        for name, sub in entry["routes"].items():
            if name in ROUTES:
                for f, b, val in sub:
                    add(f, b, name, round(10000 * val * entry["weight"]))
    for name in FIELDS:
        for f, b, val in part["fields"].get(name, []):
            add(f, b, name, round(10000 * val))
    positions = {(int(i), int(b)): j for j, (i, b) in enumerate(matrix[:, :2])}
    assert len(positions) == len(matrix)
    appended = sorted(extra.keys() - positions.keys())
    size = len(matrix) + len(appended)
    x = np.zeros((size, len(FEATURES)), np.int32)
    x[: len(matrix), : len(DIRECT)] = matrix
    if appended:
        x[len(matrix) :, :2] = appended
        positions.update((ref, j) for j, ref in enumerate(appended, len(matrix)))
    for ref, attrs in extra.items():
        i = positions[ref]
        for name, v in attrs.items():
            x[i, COL[name]] = v
    for name, d in [("file_log", dict(part["files"]["full"])), ("file_diag", diag)]:
        x[:, COL[name]] = [d.get(int(i), 0) for i in x[:, 0]]
    first = {ref: int(x[i, 2]) for ref, i in positions.items() if 0 < x[i, 2] <= 30}
    assert first == {(f, b): r for f, b, r in part["methods"]["named"]}, part["issue"]
    return x


def generate(repos):
    diag = (
        json.loads((TEMP / "file.json").read_bytes())
        if (TEMP / "file.json").exists()
        else {
            r["issue"]: r["diagnostic"]
            for r in __import__("common_h").read("../quality/jira/top30.csv.gz")
        }
    )
    STORE.mkdir(exist_ok=True)
    metadata = []
    samples = by(table("sample.csv"), "repo")
    inputs = indexed(x for x in jsondata("features") if not repos or x["repo"] in repos)
    for repo in repos or samples:
        arrays = []
        keys = []
        bounds = [0]
        for k, r, x in records(TEMP / (repo + ".pool.gz")):
            p = inputs.pop(k)
            assert (
                p["method_count"] == r["universe"] and r["printed"] == r["matched_site"]
            )
            ranks = {
                int(v.split(":")[0]): int(v.split(":")[1])
                for v in diag[k].split(",")
                if v
            }
            a = pack(p, x, ranks)
            metadata.append(
                dict(issue=k, repo=repo, split=p["split"], **r, pool=len(a))
            )
            arrays.append(a)
            keys.append(k)
            bounds.append(bounds[-1] + len(a))
        assert set(keys) == {r["key"] for r in samples[repo]}
        out = np.concatenate(arrays)
        # Reproducible, lossless compressed integer blocks. Store candidate identities separately in the first two columns.
        np.savez_compressed(
            STORE / (repo + ".npz"),
            keys=keys,
            bounds=bounds,
            features=out,
            cols=FEATURES,
        )
        print(repo, len(keys), len(out), flush=True)
    assert not inputs
    write("inventory.csv" if not repos else TEMP / "test_inventory.csv", metadata)


def parts(repo):
    with np.load(STORE / (repo + ".npz"), allow_pickle=False) as g:
        assert g["cols"].tolist() == FEATURES
        x = g["features"]
        keys = g["keys"].tolist()
        bounds = g["bounds"]
        for k, start, end in zip(keys, bounds, bounds[1:]):
            yield k, x[start:end]


if __name__ == "__main__":
    generate(sys.argv[1:])
