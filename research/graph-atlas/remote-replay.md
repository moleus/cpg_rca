# Reproduce the remote localization study

Use Python 3.13 and the [pinned packages](requirements.txt) from this directory. The CSVs and numeric archives are the frozen artifacts. W holds disposable caches. Keep it separate from the checkout.

## Offline

```sh
shasum -a 256 -c SHA256SUMS
python3 -Bm unittest atlas.test_report atlas.test_remote
W=$(mktemp -d)
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
for f in remote-*.zip; do unzip -q "$f" -d "$W"; done
python3 -Bm atlas.compare "$W" dev
for wave in wave1 brokers ozone; do
    if test -f "remote-$wave.zip"; then python3 -Bm atlas.compare "$W" "$wave"; fi
done
git diff --exit-code -- results
```

The archive holds per-method numeric features, paths, spans, candidate IDs, mapped change labels and group metadata. The model sees only the selected numeric columns. The reciprocal rank sentinel for an absent match is 0.001. Use the same candidate snapshots when comparing variants.

## Extract from public sources

Start with W from the [full replay](reproduction.md), including the typed caches, bare repositories and original Jira export. A fresh Jira search can change. Inspect any change in digests or membership and use the offline archives for exact comparisons. Never reuse extraction caches after parser or feature changes.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
for p in zookeeper flink; do
    python3 -Bm atlas.diagnose "$W" "$p"
    python3 -Bm atlas.remote "$W" "$p"
done
mkdir -p "$W/fresh"
(cd "$W/fresh" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["AMQ","ARTEMIS","STORM","ACCUMULO","HDDS"]]')
for p in storm accumulo activemq activemq-artemis ozone; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/fresh/$p.git"
    ln -s "fresh/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W"
python3 -Bm atlas.overlap "$W"
for p in storm accumulo activemq activemq-artemis ozone; do
    python3 -Bm atlas.prepare_external "$W" "$p"
    python3 -Bm atlas.remote "$W" "$p"
done
for wave in dev wave1 brokers ozone; do
    if test -f "remote-$wave.zip"; then
        python3 -Bm atlas.compare "$W" "$wave"
        python3 -Bm atlas.changes "$W" "$wave"
        python3 -Bm atlas.verify_remote "$W" "$wave"
        python3 -Bm atlas.snapshot "$W" "$wave"
    fi
done
```

The Java parser check and runtime probes used Corretto 21.0.13.1. The probes use the ASM copy in that JDK. Instrumented and plain runs must agree on every result.

## Check the data flow

Use the [CodeQL bundle v2.27.7](https://github.com/github/codeql-action/releases/tag/codeql-bundle-v2.27.7) with java-all 9.3.6 under W/codeql. The macOS archive codeql-bundle-osx64.tar.zst used here had SHA-256 `677e4202b73c68033e41a082757ece04de17be016910847b2e36a34725ab53b8`. Follow the [Java data flow guide](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/). This experiment uses the public ZooKeeper source. It ships no CodeQL executable, pack or database.

```sh
python3 -Bm atlas.runtime "$W"
mkdir -p "$W/qlsrc"
parent=$(grep '^ZOOKEEPER-4843,' results/zookeeper.csv | cut -d, -f2)
git -C "$W/zookeeper.git" archive "$parent" zookeeper-server/src/main/java zookeeper-jute/src/main/java | tar -xf - -C "$W/qlsrc"
(cd "$W" && ./codeql/codeql database create qldb --language=java --build-mode=none --source-root=qlsrc --threads=2 --ram=3000)
for q in State Transfer; do
    "$W/codeql/codeql" query run "codeql/$q.ql" --database="$W/qldb" --threads=2 --ram=3400 --output="$W/$q.bqrs"
    "$W/codeql/codeql" bqrs decode "$W/$q.bqrs" --format=csv --output="$W/$q.csv"
done
python3 -Bm atlas.flowcheck "$W"
```

## Reproduce the producer study

Offline, use W from the numeric replay above. The study command fits four folds. The independent batches use identical training data and parameters. Run each published archive once.

```sh
for f in producer-*.zip; do unzip -q "$f" -d "$W"; done
for wave in study systems storage; do
    if test -f "producer-$wave.zip"; then
        python3 -Bm atlas.experiment "$W" "$wave"
        python3 -Bm atlas.scorecard "$W" "$wave"
    fi
done
python3 -Bm unittest atlas.test_report atlas.test_remote atlas.test_study
git diff --exit-code -- results
```

For full extraction use the earlier source replay first. Use a full fetch of the peer evidence branch so the pinned commits are present.

```sh
git -C ../.. archive 8f067e3ed665cee70688ad40900f93f15598f4f5 research/rca-evidence/deep/fresh/cases.csv research/rca-evidence/deep/fresh/sample.csv | tar -xf - -C "$W"
python3 -Bm atlas.lineage "$W"
mkdir -p "$W/reserve"
(cd "$W/reserve" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["TEZ","OAK","IOTDB","ATLAS","BOOKKEEPER","FLUME"]]')
for p in tez jackrabbit-oak iotdb atlas bookkeeper flume; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/reserve/$p.git"
    ln -s "reserve/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W" reserve
python3 -Bm atlas.overlap "$W" reserve
for p in tez jackrabbit-oak iotdb atlas bookkeeper flume; do
    python3 -Bm atlas.prepare_external "$W" "$p"
    python3 -Bm atlas.remote "$W" "$p"
done
for p in flink zookeeper storm accumulo tez jackrabbit-oak iotdb atlas bookkeeper flume; do
    python3 -Bm atlas.producer "$W" "$p"
done
for wave in systems storage; do
    for m in compare snapshot changes verify_remote; do python3 -Bm "atlas.$m" "$W" "$wave"; done
done
for wave in dev wave1 brokers ozone systems storage; do python3 -Bm atlas.substance "$W" "$wave"; done
for wave in study systems storage; do
    python3 -Bm atlas.experiment "$W" "$wave"
    python3 -Bm atlas.scorecard "$W" "$wave"
done
```

Use atlas.casebook locally with W, a wave and optional ticket IDs to inspect the descriptions, affected symbols and changes. The review CSVs contain paraphrased interpretations. Reclassification must stay separate from the model inputs.

For the pooled checks run `python3 -Bm atlas.pooled` after both test batches. Run `python3 -Bm atlas.retry "$W"` against the full Flink bare repository for the offline cache fixture. The injected transport has no network access.

The next project inventory uses the same pinned collector and separate caches. After the full source extraction above, run the following.

```sh
mkdir -p "$W/next"
(cd "$W/next" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["RATIS","OOZIE","GIRAPH","KARAF","CXF"]]')
for p in ratis oozie giraph karaf cxf; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/next/$p.git"
    ln -s "next/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W" next
python3 -Bm atlas.overlap "$W" next
for p in ratis oozie giraph karaf cxf; do
    for m in prepare_external remote producer; do python3 -Bm "atlas.$m" "$W" "$p"; done
done
```

## Third freeze

For an offline run extract all remote, producer and handoff ZIPs into a fresh W, preserving paths. Use the same pinned environment and working directory as above. The training archive holds only the 177 strict cases. Skip the source extraction loop for offline scoring.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1
for p in flink zookeeper storm accumulo tez flume bookkeeper atlas jackrabbit-oak iotdb ratis giraph oozie karaf cxf; do
    python3 -Bm atlas.handoff "$W" "$p"
done
python3 -Bm atlas.transfer "$W" explore
for w in batch services; do
    for m in compare snapshot changes verify_remote substance experiment scorecard transfer; do
        python3 -Bm "atlas.$m" "$W" "$w"
    done
done
```

For offline replay use only transfer in the inner loop. Run `python3 -Bm unittest atlas.test_remote atlas.test_report atlas.test_study atlas.test_transfer` after replay.

For the third freeze, run `python3 -Bm atlas.handoff_report` after both groups. The audit uses frozen scores, the review file and the published ZIPs. Run `python3 -Bm atlas.marker "$W"` and `python3 -Bm atlas.occupancy "$W"` with JDK 21 and the Tez and Karaf bare clones. The outputs are results/marker.csv and results/occupancy.csv. The offline verification compared all three handoff ZIPs, all three transfer CSVs and all three handoff summary or audit CSVs byte for byte.

## Additional inventory after the third freeze

Use fourth.json for pinned revisions. The default Kylin 5 head f829ff95e159f111156d2533f54e113a5f06d451 yielded no qualifying pair among 2,133 reports. Its history contained only 1,006 commits. The historical kylin4 branch contained 8,800 commits and gave 65 eligible pairs. Helix yielded zero from 196 reports. Retain it in the inventory. Two Tajo reports share raw log lines with AMQ-3858 and WICKET-700 repeats a normalized symptom from earlier data. Exclude all cross-project symptom and blob matches from the clean test and show the unfiltered counts alongside it.

```sh
mkdir -p "$W/fourth"
(cd "$W/fourth" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["HELIX","CURATOR","TAJO","OPENJPA","KYLIN","WICKET"]]')
for p in helix curator openjpa wicket tajo kylin; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/fourth/$p.git"
    ln -s "fourth/$p.git" "$W/$p.git"
done
git -C "$W/kylin.git" fetch --no-tags origin refs/heads/kylin4:refs/heads/kylin4
python3 -Bm atlas.fresh "$W" fourth
python3 -Bm atlas.overlap "$W" fourth
for p in curator openjpa wicket tajo kylin; do
    for m in prepare_external remote producer handoff; do python3 -Bm "atlas.$m" "$W" "$p"; done
done
```

## Fifth population

[fifth.json](fifth.json) fixes the source heads for 7,779 reports, 3,825 single-link pairs meeting the time and modification tests, and [215 with log lines](results/fifth-pairs.csv). The [peer revision](https://github.com/moleus/cpg_rca/commit/25a568016e54501afa7c9b6c54b2d547d6f6f51a) adds attachment controls. Its 5,165-case catalogue has the same Git blob as before. [No projects, IDs, revisions or report digests overlap](results/fifth-lineage.csv). Across [2,676 cases](results/fifth-overlap.csv) no raw symptoms or touched parent blobs coincide between new and older projects. Exclude SYNCOPE-103 for normalized word overlap and keep the 45 Jackrabbit cases separate because Oak is already represented. This leaves 169 cases for the new-project audit before evaluating difficulty. A key, timestamp and diff link cannot prove which version produced a log.

```sh
mkdir -p "$W/fifth"
(cd "$W/fifth" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["JAMES","TIKA","JCR","QPIDJMS","FELIX","SYNCOPE"]]')
for p in james-project tika jackrabbit qpid-jms felix-dev syncope; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/fifth/$p.git"
    ln -s "fifth/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W" fifth
python3 -Bm atlas.overlap "$W" fifth
git fetch origin research/rca-evidence-2026-12-19
python3 -Bm atlas.fifth_lineage
for p in james-project tika jackrabbit qpid-jms felix-dev syncope; do
    for m in prepare_external remote producer handoff gaps; do python3 -Bm "atlas.$m" "$W" "$p"; done
done
```

## Sixth population

[sixth.json](sixth.json) pins eight project heads. Of [18,976 fixed reports](results/sixth-inventory.csv), 4,121 had exactly one eligible link and [163 also had log lines](results/sixth-pairs.csv). The peer's [new 9,066-report audit](https://github.com/moleus/cpg_rca/tree/caca0d9cbe21b7b817a0a6fa032ba246c1e95016/research/rca-evidence/hard) now includes the fourth set. Its [225-row copy](https://github.com/moleus/cpg_rca/blob/caca0d9cbe21b7b817a0a6fa032ba246c1e95016/research/rca-evidence/quality/atlas_reserve.csv) shares all fourth IDs and field digests. [No fifth or sixth IDs](results/sixth-lineage.csv) occur in either table or in the 7,861 patch labels. Blank cells mean a comparison field is unavailable. The [2,839-case symptom and source audit](results/sixth-overlap.csv) finds two new normalized repeats across projects. Exclude AVRO-2817 and AXIS2-4389 from primary analysis. Keep the 163 raw rows for sensitivity. No raw lines or changed parent Java blobs coincide across projects for this set.

```sh
mkdir -p "$W/sixth"
(cd "$W/sixth" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["UIMA","AVRO","MYFACES","AXIS2","JENA","LOG4J2","OFBIZ","SLING"]]')
projects="uima-uimaj avro myfaces axis-axis2-java-core jena logging-log4j2 ofbiz-framework sling-org-apache-sling-engine"
for p in $projects; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/sixth/$p.git"
    ln -s "sixth/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W" sixth
python3 -Bm atlas.overlap "$W" sixth
git fetch origin research/rca-evidence-2026-12-19
python3 -Bm atlas.sixth_lineage
for p in $projects; do
    for m in prepare_external remote producer handoff gaps valueflow; do python3 -Bm "atlas.$m" "$W" "$p"; done
done
```

## Seventh population

[Ten source heads](seventh.json) cover [12,428 fixed reports](results/seventh-inventory.csv), 4,079 strict links and [246 linked reports with log lines](results/seventh-pairs.csv). The peer published a [consolidated catalogue of 9,066 reports](https://github.com/moleus/cpg_rca/tree/152337c3f85d616ad6dc585877a21825e92f8f5e/research/rca-evidence/hard). The [comparison](results/seventh-lineage.csv) finds all 225 fourth-set issues and digests in it. The fifth, sixth and seventh sets have zero overlap by repository, key, revision or digest. Blank comparisons indicate unavailable fields. The [3,085-case cross-project audit](results/seventh-overlap.csv) includes a normalized symptom repeat for MNG-4035. Exclude it from primary evaluation before difficulty selection, keep all raw rows for sensitivity. There are no matching raw symptoms or touched parent Java blobs between these ten projects and other projects in the comparison. The linkage does not prove deployment provenance.

```sh
mkdir -p "$W/seventh"
(cd "$W/seventh" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["HUDI","ASTERIXDB","WW","MNG","ARIES","VFS","OPENMEETINGS","KUDU","DIRMINA","MRM"]]')
projects="hudi asterixdb struts maven aries commons-vfs openmeetings kudu mina archiva"
for p in $projects; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/seventh/$p.git"
    ln -s "seventh/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W" seventh
python3 -Bm atlas.overlap "$W" seventh
git fetch origin research/rca-evidence-2026-12-19
python3 -Bm atlas.seventh_lineage
for p in $projects; do
    for m in prepare_external remote producer handoff gaps valueflow carriers scenarios; do python3 -Bm "atlas.$m" "$W" "$p"; done
done
```

## Eighth population

From [12 pinned source histories](eighth.json) across 13 Jira keys, the [inventory](results/eighth-inventory.csv) has 12,024 reports, 5,391 single qualifying links and [200 linked reports with log lines](results/eighth-pairs.csv). OPENEJB and TOMEE share a repository and must be indexed once. Aurora supplied no qualifying pair. The [peer comparison](results/eighth-lineage.csv) uses the same [9,066 reports](https://github.com/moleus/cpg_rca/tree/152337c3f85d616ad6dc585877a21825e92f8f5e/research/rca-evidence/hard) as the previous audit. Zero matches for the new cases by repository, issue, parent or fix, and report digest. [Against 3,285 cases](results/eighth-overlap.csv) no new raw symptom or touched production parent blob crossed projects. SQOOP-599 and MAHOUT-347 match each other after normalization. Keep both in raw sensitivity and remove both before difficulty selection for the primary test. This leaves 198, with eleven repositories contributing at least one pair. Re-fetching mutable reports requires verifying digests against the inventory.

```sh
mkdir -p "$W/eighth"
(cd "$W/eighth" && python3 -B -c 'import sys,pathlib; sys.path.insert(0,"../research/rca-evidence/apache"); from fetch import fetch; [fetch(pathlib.Path("."),p) for p in ["CALCITE","SAMZA","SQOOP","TAP5","CAY","OPENEJB","TOMEE","MAHOUT","CRUNCH","OLINGO","OPENNLP","AIRAVATA","AURORA"]]')
projects="calcite samza sqoop tapestry-5 cayenne tomee mahout crunch olingo-odata4 opennlp airavata aurora"
for p in $projects; do
    git clone --single-branch --no-tags --bare "https://github.com/apache/$p.git" "$W/eighth/$p.git"
    ln -s "eighth/$p.git" "$W/$p.git"
done
python3 -Bm atlas.fresh "$W" eighth
python3 -Bm atlas.overlap "$W" eighth
git fetch origin research/rca-evidence-2026-12-19
python3 -B -c 'from atlas.seventh_lineage import audit; audit("eighth")'
for p in calcite samza sqoop tapestry-5 cayenne tomee mahout crunch olingo-odata4 opennlp airavata; do
    for m in prepare_external remote producer handoff gaps valueflow carriers scenarios; do python3 -Bm "atlas.$m" "$W" "$p"; done
done
```
