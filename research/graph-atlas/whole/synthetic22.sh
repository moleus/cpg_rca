#!/bin/bash
# Only generated examples, historical code, prior weights and checksums. No network.
set -euo pipefail
export R="$PWD" ATLAS_INTAKE=twentysecond PYTHONHASHSEED=0
export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1
export GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=0
export GIT_CONFIG_KEY_1=maintenance.auto GIT_CONFIG_VALUE_1=false
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export RUN="$1" T=whole/results/twentysecond
test ! -e "$RUN" && test "$RUN" = "$(realpath -m "$RUN")" || exit 1
export W="$RUN/lab" ST="$RUN/reader" OLDW="$RUN/old" BODY_CACHE="$RUN/body"
export WHOLE_CLASSES="$RUN/classes"
mkdir -p "$W" "$RUN/generated"/{results,whole/results} "$BODY_CACHE"
mkdir -p "$OLDW"/{research,graph-atlas,previous,receivers,remote,slices,producer,carriers,gaps,handoff,scenarios,valueflow}
perl atlas/stage_twentysecond.pl "$W/reader22"
perl atlas/blind22.pl | cmp - whole/blind22.py
for file in whole/{gate,run,after}22.sh;do bash -n "$file";done
python3 -B whole/build22.py "$WHOLE_CLASSES" >"$RUN/classes.sha"
(cd "$WHOLE_CLASSES"; sha256sum --quiet -c "$RUN/classes.sha")
(
 cd "$RUN/generated"
 ln -s "$R/atlas" atlas
 ln -s "$R/runtime" runtime
 ln -s "$R/whole/"*.py "$R/whole/constraints42.json" "$R/whole/quality20.pl" whole/
 mkdir -p whole/results/any-edit/future
 cp "$R/whole/results/any-edit/future/weights.csv" whole/results/any-edit/future/
 python3 -B - <<'PY'
from pathlib import Path
import json,re
for wave in re.findall(r'Path\("(\w+\.json)"\)', Path("atlas/sets.py").read_text()):
    Path(wave).write_text("{}")
pins={f"SYN{i}":[f"synthetic{i}","0"*40] for i in range(7)}
Path("twentysecond.json").write_text(json.dumps(pins))
Path("results/twentysecond-pairs.csv").write_text("issue,repo\n" + "".join(
    f"SYN{i%7}-{i+1},synthetic{i%7}\n" for i in range(10)))
PY
 python3 -B whole/stage22.py
)
python3 -B whole/register22.py >"$RUN/reader.sha"
cd "$ST"
sha256sum --quiet -c "$RUN/reader.sha"
export PYTHONPATH="$ST:$ST/whole${PYTHON_DEPS:+:$PYTHON_DEPS}"
python3 -Bm unittest atlas.test_java_terminators atlas.test_symptoms22 atlas.test_edit_owners whole.test_blind22 whole.test_order22
python3 -Bm whole.test_eval22 "$W"
python3 -B - "$W" <<'PY'
import sys
from atlas.sources22 import sources
from whole import blind22
assert "atlas.symptoms22" in sys.modules and "whole.constraints42" in sys.modules
assert not {"atlas.ninth","atlas.fresh","atlas.remote"} & sys.modules.keys()
blind22.guard({})
for name in ("eligibility.csv","masks.csv","targets.tsv.gz","fix.patch","enclosing.csv"):
    try:
        (blind22.ROOT / name).read_bytes()
    except RuntimeError as err:
        assert "Unregistered data input" in str(err)
    else:
        raise AssertionError(name)
print("Synthetic guard rejected 5 forbidden inputs")
PY
python3 -Bm whole.fixture22 "$W" setup
for mode in prior all; do python3 -Bm atlas.ninth_graph "$W" "$mode"; done
python3 -Bm whole.checkpoint22 "$W" checkpoint_full
python3 -Bm whole.fixture22 "$W" features
(cd whole; python3 -B ninth_replay.py --twentysecond --extract "$W" --features-only)
python3 -Bm whole.fixture22 "$W" body
python3 -Bm whole.blind22 "$W" seal
python3 -Bm whole.order22 receipts
python3 -Bm whole.blind22 "$W" repeat
python3 -Bm whole.order22 verify "$W/prospective-twentysecond"
echo "SYNTHETIC ONLY: all toy fixtures passed"
