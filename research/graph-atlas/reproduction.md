# Replay guide

Run commands from research/graph-atlas. The saved metrics need only Python's standard library. The project tests used Python 3.13.10, Git, curl and JDK 21 on macOS ARM64. Use a disposable workspace for generated data. The reports from Jira stay local. Keep raw caches out of Git. The original snapshots, method features and per-ticket CSVs are durable. The command sequences below assume a fresh checkout.

## No network or source clones

```sh
sha256sum -c SHA256SUMS
python3 -Bm unittest atlas.test_report
python3 -Bm atlas.report
git diff --exit-code -- results
```

With the packages in requirements.txt installed you can rerun both fitted models from numeric feature rows. The archive has a path, line span, method name and 32 numbers per candidate. No issue description, log text or embedded model is required. Kafka is grouped by ticket in five folds for development. Fit on all Kafka rows for each transfer project.

```sh
W=$(mktemp -d)
unzip -q method-features.zip -d "$W"
export LOKY_MAX_CPU_COUNT=1 PYTHONHASHSEED=0
for p in kafka zookeeper flink; do
    python3 -Bm atlas.learn "$W" "$p"
done
python3 -Bm atlas.negative "$W"
git diff --exit-code -- results
```

## From public sources

Start with the archive audit in README.md, using its new W. The pinned evidence export is required. Install requirements.txt in a virtual environment. Reuse that environment for all commands. Reruns write derived tables in this directory. The extraction cache is local to W and uses trusted local Python objects. Use a clean workspace when changing parser versions or inputs.

```sh
export LOKY_MAX_CPU_COUNT=1 PYTHONHASHSEED=0
python3 -Bm atlas.data "$W"
python3 -Bm atlas.signals "$W"
git -C ../.. archive fe7030a783fc118dc6bc416abf22dc6f304d0abc research/rca-evidence/deep/sample.csv | tar -x -C "$W"
for p in kafka zookeeper flink; do
    git clone --single-branch --bare "https://github.com/apache/$p.git" "$W/$p.git"
    python3 -Bm atlas.index "$W" "$p"
    python3 -Bm atlas.boundaries "$W" "$p"
    python3 -Bm atlas.rank "$W" "$p"
    python3 -Bm atlas.learn "$W" "$p"
    python3 -Bm atlas.paths "$W" "$p"
    python3 -Bm atlas.typed "$W" "$p" build
    python3 -Bm atlas.typed "$W" "$p" score
done
python3 -Bm atlas.chronology "$W"
for p in zookeeper flink; do
    python3 -Bm atlas.exhaustive "$W" "$p"
done
python3 -Bm atlas.negative "$W"
python3 -Bm atlas.pack "$W"
```

The Jira search uses batched public keys. The reader fails on a mismatch in summary, description, creation or resolution, on a missing revision, or when parent, modified production paths, cohort or file counts disagree. Git heads are pinned in the evidence branch's build.py and validation/holdout.json. If the default branch changes, fetch the pinned history into the bare clone. Later Jira edits can make the original query unrecoverable. Use the feature snapshot for the published fit.

## Reconstruct the historical pre-cap set

The original archive covers seven Java projects at 1,018 parents. Use the same W. The project order is optional. This can take considerably longer than the offline replay.

```sh
python3 -Bm atlas.reconstruct "$W" prepare
for p in pig phoenix drill ambari cassandra ignite hadoop; do
    git clone --bare --no-tags --single-branch "https://github.com/apache/$p.git" "$W/graph-atlas/codegit/$p"
    python3 -Bm atlas.reconstruct "$W" "$p"
    python3 -Bm atlas.universe "$W" "$p"
done
python3 -Bm atlas.reconstruct "$W" report
python3 -Bm atlas.universe "$W" report
python3 -Bm atlas.report
git diff --exit-code -- results
```

The instrumented function returns its sets immediately after the original selection, before row serialization. The checksum per issue covers sorted pre-cap IDs joined by LF without a terminal newline. Drift is the symmetric difference between freshly capped IDs and the archived set. The new inventory independently retains the entire parent method table minus logging anchors for compatibility with the archived labels. It adds declarations recovered by masking template markup without changing line counts. A zero lexical or fusion rank indicates no positive-scoring target. worst_rank counts an unscored target at the end of the tied fallback tail.

The second graph experiment uses the original Net and Slice code on the new parents. It reads probable logging methods from the fixed replay, matches literal fragments to log tokens, follows typed calls, local guards, argument and field definitions, exception handlers and returns. Its input shortlist is the saved ten blend predictions. It may add methods. The control rotates only the extra graph score. The top list is deterministic within ties, so compare to base in the same typed table. The proof files contain static paths, never proof of execution. This follow-up and scoring all methods were designed after development results and the ZooKeeper check. Neither replaces the frozen primary endpoint.
