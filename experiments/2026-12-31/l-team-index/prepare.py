"""Export just the five study folders into a new workspace without merging branches."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
M = json.loads((HERE / "manifest.json").read_text())
URL = "https://github.com/moleus/cpg_rca.git"


def export(work, local):
    work = work.resolve()
    work.mkdir(parents=True)
    repo = local.resolve() if local else work / "objects.git"

    def git(*args, **kwargs):
        return subprocess.check_output(["git", "-C", str(repo), *args], **kwargs)

    studies = M["studies"]
    if set(studies) != set("ABCDF"):
        raise ValueError("unexpected study list")
    if not local:
        subprocess.run(["git", "init", "-q", "--bare", repo], check=True)
        git("remote", "add", "origin", URL)
        git("config", "remote.origin.promisor", "true")
        git("config", "remote.origin.partialclonefilter", "blob:none")
        git("fetch", "--depth=1", "--no-tags", "--filter=blob:none", "origin",
            *(s["commit"] for s in studies.values()))

    files = {}
    for key, study in studies.items():
        pin, folder = study["commit"], study["folder"]
        meta = git("cat-file", "commit", pin).split(b"\n\n", 1)[0].splitlines()
        parents = [line[7:].decode() for line in meta if line.startswith(b"parent ")]
        if parents != [M["base"]] or git("rev-parse", pin).decode().strip() != pin:
            raise ValueError(f"{key} revision or parent mismatch")
        root = f'{M["root"]}/{folder}/'
        for line in git("ls-tree", "-r", pin, "--", root).decode().splitlines():
            obj, path = line.split("\t")
            mode, kind, oid = obj.split()
            dest = (work / folder / path.removeprefix(root)).resolve()
            if (mode not in ("100644", "100755") or kind != "blob" or
                    not path.startswith(root) or not dest.is_relative_to(work / folder)):
                raise ValueError("unexpected Git object")
            files[dest] = oid
    if not local:
        ids = sorted(set(files.values()))
        git("fetch", "--no-tags", "--no-write-fetch-head", "--stdin", "origin",
            input="".join(oid + "\n" for oid in ids).encode())
    for dest, oid in files.items():
        dest.parent.mkdir(exist_ok=True, parents=True)
        data = git("--no-lazy-fetch", "cat-file", "blob", oid)
        if git("hash-object", "--stdin", input=data).decode().strip() != oid:
            raise ValueError("blob mismatch")
        dest.write_bytes(data)
    for study in studies.values():
        root = work / study["folder"]
        if hashlib.sha256((root / "PROTOCOL.md").read_bytes()).hexdigest() != study["protocol_sha256"]:
            raise ValueError("protocol mismatch")
        print(study["commit"], study["folder"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="directory that does not exist")
    parser.add_argument("--local", type=Path, help="repository with all five commits and experiment blobs")
    args = parser.parse_args()
    export(args.work, args.local)
