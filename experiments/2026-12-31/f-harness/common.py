"""Strict JSONL, pinned protocol, and local Git/Java source reader."""
import base64
import functools
import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def strict_object(pairs):
    data = dict(pairs)
    check(len(data) == len(pairs), "duplicate JSON field")
    return data


def decode(raw):
    return json.loads(raw, object_pairs_hook=strict_object, parse_constant=reject)


def reject(value):
    raise ValueError(f"invalid value {value}")


def stamp(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


P = decode((HERE / "protocol.json").read_bytes())
LOCK = (HERE / "protocol.sha256").read_bytes()
pins = [line.split() for line in LOCK.decode().splitlines()]
check([name for _, name in pins] == ["protocol.json", "PROTOCOL.md"], "missing protocol pin")
for expected, filename in pins:
    check(digest((HERE / filename).read_bytes()) == expected, "protocol changed")
SCHEMA = decode((HERE / "schema.json").read_bytes())
DRAFT = Draft202012Validator(SCHEMA)
DRAFT.check_schema(SCHEMA)
VALIDATORS = {key: DRAFT.evolve(schema=SCHEMA["$defs"][key])
              for key in ("query", "labels", "ranking", "outcome")}


def validate(obj, kind):
    error = next(VALIDATORS[kind].iter_errors(obj), None)
    if error:
        raise ValueError(f"invalid {kind} {error.json_path}: {error.message}")
    return obj


def read_rows(path, kind):
    with Path(path).open(encoding="utf-8") as file:
        for i, line in enumerate(file, 1):
            try:
                yield validate(decode(line), kind)
            except ValueError as exc:
                raise ValueError(f"{path}:{i}: {exc}") from exc


def write_rows(path, rows):
    data = "".join(canonical(validate(r, r["kind"])) + "\n" for r in rows)
    Path(path).write_bytes(data.encode())


def git(repo, *args, data=None):
    """No network, checkout, or branch resolution in the search path."""
    check(not Path(repo).is_symlink() and (Path(repo)/"HEAD").is_file()
          and (Path(repo)/"objects").is_dir(), "expected local bare Git store")
    proc = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch", "-C", str(repo), *args],
                          input=data, capture_output=True)
    check(proc.returncode == 0, proc.stderr.decode(errors="replace").strip() or "Git check failed")
    return proc.stdout


def revision(repo, sha):
    check(re.fullmatch(r"[a-f0-9]{40}", sha), "expected full SHA-1")
    commit = git(repo, "cat-file", "commit", sha)
    # No symbolic refs, abbreviated object IDs or tag indirection.
    check(hashlib.sha1(b"commit %d\0" % len(commit) + commit).hexdigest() == sha, "commit mismatch")
    lines = commit.split(b"\n\n", 1)[0].splitlines()
    when = next(line.rsplit(b" ", 2)[1] for line in lines if line.startswith(b"committer "))
    parents = [line.split()[1].decode() for line in lines if line.startswith(b"parent ")]
    return int(when), parents


@dataclass(frozen=True)
class Method:
    key: str
    name: str
    arity: int
    source: str
    calls: tuple

    @property
    def owner(self):
        return self.key.rsplit("#", 1)[0]


def un64(value):
    return base64.b64decode(value).decode()


class Reader:
    """One javac process per phase. Cache parsed blobs and a bounded number of snapshots."""
    def __init__(self):
        self.parse = functools.lru_cache(maxsize=4096)(self._parse)
        self.snapshot = functools.lru_cache(maxsize=3)(self._snapshot)
        self.proc = None

    def __enter__(self):
        self.proc = subprocess.Popen(["java", str(HERE / "Methods.java")],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __exit__(self, tp, value, trace):
        self.proc.stdin.close()
        self.proc.stdout.close()
        code = self.proc.wait()
        if not tp:
            check(code == 0, "javac process failed")
        self.parse.cache_clear()
        self.snapshot.cache_clear()

    def _parse(self, path, source):
        source.decode("utf-8")  # fail closed instead of silently replacing characters
        self.proc.stdin.write(base64.b64encode(source) + b"\n")
        self.proc.stdin.flush()
        result = []
        for raw in self.proc.stdout:
            line = raw.rstrip(b"\r\n")
            if line == b".":
                return tuple(result)
            if line.startswith(b"!"):
                raise ValueError(path + ": " + un64(line[1:]))
            ident, name, arity, body, calls = line.split(b"\t")
            result.append(Method(path + "::" + un64(ident), un64(name), int(arity),
                                 un64(body), tuple(un64(calls).split())))
        raise ValueError("unexpected end of javac output")

    def _snapshot(self, repo, sha):
        listing = git(repo, "ls-tree", "-r", "-z", "--full-tree", sha)
        entries = []
        for raw in listing.split(b"\0"):
            if not raw.endswith(b".java"):
                continue
            meta, path = raw.split(b"\t", 1)
            mode, kind, oid = meta.split()
            check(mode in (b"100644", b"100755") and kind == b"blob", "unsupported Java entry")
            entries.append((path.decode(), oid))
        methods = {}
        for start in range(0, len(entries), 128):
            batch = entries[start:start+128]
            data = git(repo, "cat-file", "--batch", data=b"".join(oid + b"\n" for _, oid in batch))
            offset = 0
            for path, oid in batch:
                end = data.index(b"\n", offset)
                actual, kind, length = data[offset:end].split()
                check(actual == oid and kind == b"blob", "blob mismatch")
                offset = end + 1
                source = data[offset:offset+int(length)]
                offset += int(length) + 1
                for m in self.parse(path, source):
                    check(m.key not in methods, "ambiguous method " + m.key)
                    methods[m.key] = m
        return methods
