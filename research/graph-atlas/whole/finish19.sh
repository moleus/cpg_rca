#!/bin/bash
# Continue after the older stage report's zero-nonregular-Java precondition.
set -euo pipefail
test "$PWD" = "$BASE19" && test "$ST" != "$BASE19" || exit 1
sha256sum --quiet -c "$T"/{engine,export,seal}.sha256 results/nineteenth-lock.sha256
test "$(cat "$D/replay.commit")" = "$1"
git merge-base --is-ancestor "$1" HEAD
git merge-base --is-ancestor "$1" FETCH_HEAD
for f in "$T"/{link-proof.csv,reader.sha256,seal.sha256,predictions.csv,ranks.csv};do
 git show "$1:research/graph-atlas/$f" |cmp - "$f"
done
cp -n "$T/link-proof.csv" "$ST/$T/"
cmp "$T/link-proof.csv" "$ST/$T/link-proof.csv"
cd "$ST"
export PYTHONPATH="$ST:$ST/whole:${SITE19:-/workspace/atlas8/lib313}"
sha256sum --quiet -c "$T"/{reader,export,seal}.sha256 "$D"/{freeze,cache,reproduced}.sha256
for n in whole/{evaluate19,evidence19,stages19}.py;do cmp "$n" "$BASE19/$n";done
for name in graphs.csv methods.tsv.xz;do cmp "$T/$name" "$H/confirm/$name";done
gzip -dc "$H/confirm/targets.tsv.gz"|cmp - <(gzip -dc "$T/targets.tsv.gz")
perl atlas/ninth_gate.pl --nineteenth "$T" prior all |cmp "$D/nineteenth-gate.csv" -
python3 -B - <<'PY'
from pathlib import Path
import csv
root=Path("whole/results/nineteenth")
rows=list(csv.DictReader((root/"link-proof.csv").open()))
live={r["issue"]:r for r in csv.DictReader(open("results/nineteenth-linked.csv"))
      if r["mode"]=="120000" and r["path"].endswith(".java")}
assert len(live)==len(rows)==len({r["issue"] for r in rows})==7
for r in rows:
    a=live[r["issue"]]
    assert r["issue"].startswith("TRAFODION-") and a["path"].endswith("/TrafConfiguration.java")
    assert a["object"]==r["link_object"]=="811c58c044356103fd3d48a64eb07aae84eb0a3d"
    assert a["target_id"]==r["target_id"] in {"80b93825e3c2f1b96af89f81d89ccef0e66850ee","52599c3337f8e1551dc35861c721d3f11c572db7"}
    assert r["target_mode"]=="100644"
census=list(csv.DictReader(open("results/nineteenth-census.csv")))
assert len(census)==70 and all(int(r["nonregular_java"])==int(r["issue"] in live) for r in census)
source=Path("atlas/recent_stages.pl").read_text()
assert source.count("!$t->{nonregular_java}")==1
selector=" || ".join("$k eq '"+k+"'" for k in sorted(live))
Path("atlas/check_links19.pl").write_text(source.replace("!$t->{nonregular_java}",
    "$t->{nonregular_java}==(("+selector+") ? 1 : 0)"))
PY
perl atlas/check_links19.pl nineteenth > "$D/stages.csv"
echo FULL_INVENTORY_OK
python3 -Bm whole.evaluate19 "$W"
python3 -Bm whole.evidence19 "$W" effects
python3 -B whole/stages19.py > "$T/stages.csv"
sha256sum --quiet -c "$T"/{reader,export,seal}.sha256 "$D/reproduced.sha256"
echo STAGES_VERIFIED
