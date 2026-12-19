"""Recompute file BM25 on the two development projects, reuse transfer views."""

from common_h import TEMP, DEEP, LAB, read, tree, table, dbroot, by
import json, csv, zlib, sqlite3, subprocess, tempfile


def generate():
    data = json.loads((TEMP / "input.json").read_bytes())
    passed = read(LAB / "quality/jira/top30.csv.gz")
    out = {x["issue"]: x["diagnostic"] for x in passed}
    binary = TEMP / "file_lex"
    subprocess.run(
        ["g++", "-O3", "-std=c++17", str(DEEP / "lex.cpp"), "-o", str(binary)],
        check=True,
    )
    for repo, group in by(
        [r for r in table("sample.csv") if r["split"] == "dev"], "repo"
    ).items():
        print(repo, flush=True)
        with tempfile.TemporaryDirectory(dir=TEMP) as folder:
            from pathlib import Path

            tmp = Path(folder)
            (tmp / "sources.raw").symlink_to("/dev/stdin")
            with (
                (tmp / "queries").open("w") as f,
                (tmp / "snapshots.tsv").open("w") as stream,
            ):
                print("issue", "selected", "diagnostic", sep="\t", file=f)
                for r in group:
                    k = r["key"]
                    print(k, *data[k]["terms"][:2], sep="\t", file=f)
                    print("@" + k, file=stream)
                    print(*(s for s, p in tree(r)), sep="\n", file=stream)
            con = sqlite3.connect(
                "file:" + str(dbroot(repo) / (repo + ".sqlite")) + "?mode=ro", uri=True
            )
            with subprocess.Popen(
                [str(binary), str(tmp), str(tmp / "queries"), str(tmp / "out")],
                stdin=subprocess.PIPE,
            ) as job:
                for sha, blob in con.execute("select sha,source from blobs"):
                    src = zlib.decompress(blob)
                    job.stdin.write(f"{sha} blob {len(src)}\n".encode())
                    job.stdin.write(src)
                    job.stdin.write(b"\n")
                job.stdin.close()
                assert job.wait() == 0
            con.close()
            with (tmp / "out").open() as f:
                for r in csv.DictReader(f, delimiter="\t"):
                    out[r["issue"]] = r["diagnostic"]
    assert len(out) == 3356
    (TEMP / "file.json").write_text(json.dumps(out))


if __name__ == "__main__":
    generate()
