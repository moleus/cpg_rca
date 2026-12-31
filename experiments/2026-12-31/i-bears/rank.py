"""Pure paired rankers. Inputs are file paths from the buggy snapshot and failed CI logs."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import PurePosixPath
import re

BUDGET = 10
SOURCE = re.compile(r"(?:^|/)src/main/java/(.+)\.java$")
TOKEN = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
FAILURE = re.compile(
    r"^Tests run: \d+, Failures: (\d+), Errors: (\d+), Skipped: \d+,[^\n]*<<< FAILURE!.*?"
    r"(?=\n\n|\Z)", re.M | re.S)
FRAME = re.compile(r"^\s*at ([\w.$]+)\.[\w$<>]+\(", re.M)


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def production(paths):
    return sorted({p for p in paths if SOURCE.search(p)})


def blocks(log):
    clean = re.sub(r"\x1b\[[\d;]*m", "", log.replace("\r\n", "\n"))
    return [m[0] for m in FAILURE.finditer(clean) if int(m[1]) + int(m[2]) > 0]


def predict(paths, logs):
    """Count both failing matrix jobs as one incident. Emit only path digests."""
    paths = production(paths)
    if len(paths) < BUDGET or not logs:
        raise ValueError("Insufficient input")
    by_class = defaultdict(list)
    for path in paths:
        by_class[SOURCE.search(path)[1].replace("/", ".")].append(path)

    counts = Counter()
    direct = []
    for log in logs:
        counts.update(TOKEN.findall(log))
        snippets = blocks(log)
        if not snippets:
            raise ValueError("No failed Surefire block")
        for snippet in snippets:
            for frame in FRAME.findall(snippet):
                owner = frame.split("$", 1)[0].removesuffix("Test")
                direct.extend(by_class.get(owner, ()))
    frequency = sorted(paths, key=lambda p: (-counts[PurePosixPath(p).stem], p))
    frame_first = list(dict.fromkeys(direct + frequency))
    return {
        "budget": BUDGET,
        "candidate_count": len(paths),
        "candidate_set_sha256": digest("\n".join(paths)),
        "distinct_frame_matches": len(set(direct)),
        "frequency": [digest(p) for p in frequency[:BUDGET]],
        "frame_first": [digest(p) for p in frame_first[:BUDGET]],
    }
