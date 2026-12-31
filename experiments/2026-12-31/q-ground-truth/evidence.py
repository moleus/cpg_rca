"""Public inputs only. No ranking or evaluation of external code here."""
import csv
import hashlib
import io
import json
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = ("G4", "G7", "G8", "G9", "Compress15", "Compress30", "Collections8")
JAVAC = ["java", "-Duser.language=en", "-Duser.country=US", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none"]


def require(condition, fact):
    if not condition:
        raise ValueError(fact)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_inputs(cache, fetch=False):
    data = {}
    cache = Path(cache).resolve()
    root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True)
    require(not cache.is_relative_to(Path(root.strip())), "keep raw inputs outside the checkout")
    entries = csv.DictReader((HERE / "inputs.tsv").read_text().splitlines(), delimiter="\t")
    for row in entries:
        name, url = row["key"], row["source"]
        require(name == Path(name).name and name not in data, name)
        if url.startswith("git:"):
            b = subprocess.check_output(["git", "show", url[4:]], cwd=HERE)
        else:
            local = cache / name
            if local.exists():
                b = local.read_bytes()
            else:
                require(fetch, f"cache miss: {name}")
                require(url.startswith(("https://codeload.github.com/", "https://raw.githubusercontent.com/")), url)
                b = subprocess.check_output(["curl", "-fsSL", "--proto", "=https", "--proto-redir",
                                             "=https", "--max-time", "75", "--max-filesize", "30000000", url])
        require(len(b) == int(row["size"]) and digest(b) == row["sha256"], name)
        if not url.startswith("git:") and not local.exists():
            cache.mkdir(parents=True, exist_ok=True)
            with local.open("xb") as f:
                f.write(b)
        data[name] = b
    for lic in ("metadata-license.txt", "d4-b.txt"):
        require(b"Permission is hereby granted" in data[lic], lic)
    return data


def java_sources(payload, revision, gson):
    code = {}
    license_text = None
    with (tarfile.open(fileobj=io.BytesIO(payload)) if gson else zipfile.ZipFile(io.BytesIO(payload))) as archive:
        actual = archive.pax_headers["comment"] if gson else archive.comment.decode()
        require(actual == revision, revision)
        for rec in (archive if gson else archive.infolist()):
            if gson and not rec.isfile():
                continue
            name = rec.name if gson else rec.filename
            prefix, _, path = name.partition("/")
            require(prefix.endswith(revision) and ".." not in path.split("/") and not path.startswith("/"), name)
            if path in ("LICENSE", "LICENSE.txt"):
                license_text = archive.extractfile(rec).read() if gson else archive.read(rec)
            if path.endswith(".java") and path.startswith(("gson/src/main/java/", "src/main/java/", "src/java/")):
                require(path not in code, path)
                code[path] = archive.extractfile(rec).read() if gson else archive.read(rec)
    require(license_text and b"Apache License" in license_text and b"Version 2.0" in license_text and code, revision)
    return code, digest(license_text)


def load_case(data, case):
    project, number = re.fullmatch(r"([A-Za-z]+)(\d+)", case).groups()
    gson = project == "G"
    project = "Gson" if gson else project
    manifest = csv.DictReader(io.StringIO(data[project + "-active.csv"].decode()))
    row, = [r for r in manifest if r["bug.id"] == number]
    patch = data[("gold-" if gson else "") + case + ".src.patch"]
    info = {"case": case, "patch_sha256": digest(patch)}
    if not gson:
        info["paired_key"] = digest(("rcab1|" + row["report.id"].upper()).encode())[:12]
    trees = []
    for phase in ("buggy", "fixed"):
        name = (("buggy-" if phase == "buggy" else "gold-") + case + ".tar.gz"
                if gson else case + "-" + phase + ".zip")
        rev = row["revision.id." + phase]
        tree, license_hash = java_sources(data[name], rev, gson)
        info[phase] = {"sha": rev, "license_sha256": license_hash}
        trees.append(tree)
    return info, *trees, patch.decode()


def save(result, path):
    Path(path).write_text(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
