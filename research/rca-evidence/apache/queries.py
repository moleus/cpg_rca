"""Private intermediate. Only lines conforming to build.lines; no summaries/patches."""

import csv
import re
import sys
from pathlib import Path

from build import digest, lines, reports
from trees import cohort

root = Path(sys.argv[1])
wanted = {x["issue"] for x in cohort()}
hashes = {x["issue"]: x["fields_sha256"] for x in csv.DictReader(open("issues.csv"))}
with (root / "raw_queries.tsv").open("w") as stream:
    for key, fields in reports(root):
        if key not in wanted:
            continue
        assert digest(fields) == hashes[key], key
        words = re.findall(
            "[a-zA-Z]{2,80}", " ".join(lines(fields["description"] or ""))
        )
        print(key, " ".join(words), sep="\t", file=stream)
        wanted.remove(key)
assert not wanted, wanted
