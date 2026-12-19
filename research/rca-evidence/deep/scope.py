"""Common adapter shared by follow-up experiments. Set RCA_SCOPE=fresh from deep/."""

import os, sys, json
from pathlib import Path

FRESH = os.environ.get("RCA_SCOPE", "original") == "fresh"
if FRESH:
    sys.path.insert(0, str(Path(__file__).parent.resolve()))
    os.chdir("fresh")
    from fresh import bootstrap
import inputs
from inputs import TMP, BASE, ROOTS, cases, tree, read, write, root  # noqa:F401
import compare


def load(tag="views"):
    if FRESH:
        return compare.lexical([TMP / (tag + "-" + r + ".tsv") for r in ROOTS])
    if tag == "views":
        return compare.lexical_parent()
    return compare.lexical([TMP / (tag + "-" + r + ".tsv") for r in ("first", "test")])


def labels():
    wanted = {x["key"] for x in cases()}
    return {x["issue"]: x for x in read(BASE / "cases.csv") if x["issue"] in wanted}


def targets(record, paths):
    return {paths[p] for p in json.loads(record["paths"])}


def all_matches():
    for repo in ROOTS:
        yield repo, json.loads((TMP / (repo + ".matches")).read_bytes())


def groups(rows):
    for split in sorted(set(x["split"] for x in rows)):
        yield split, [x for x in rows if x["split"] == split]
