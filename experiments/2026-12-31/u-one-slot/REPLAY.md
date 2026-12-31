# Reproduce U locally

The fixed [protocol](PROTOCOL.md) and [checks](CHECKS.md) describe the
experiment. The runner performs **local static analysis** only. The Java
frontend sees a directory of source files. It never builds these projects,
installs their project dependencies or runs their tests.

## Quick checks

From this directory with Python 3.12 and assertions enabled, verify the
aggregate totals without any dependencies or downloads.

```sh
python3 -B verify.py
```

With the packages from [requirements.txt](requirements.txt) installed,
run the synthetic unit tests with `python3 -B -m unittest -v test_u`.
An additional `python3 -B smoke.py` runs the real Joern adapter on a toy
interface dispatch. It requires the Java toolchain below. These controls
have zero weight in the historical results.

## Full reconstruction

Tested with Linux x86-64, Python 3.12.14, Git 2.56.1, OpenJDK 21.0.13
(including the compiler module), Scala CLI 1.20.0, Scala 3.9.0,
JavaSrc2Cpg 4.0.722 and ujson 4.4.3. The run used four CPU cores and
16 GiB RAM. Allow multiple GiB of scratch space. Use normal JVM proxy
settings where required. Use a fresh directory, external to the checkout.
The script stops on drift, including a changed archive or graph digest.

```sh
set -eu
export WORK="$(mktemp -d)"
python3 -m venv "$WORK/venv"
. "$WORK/venv/bin/activate"
python3 -m pip install -r requirements.txt
export SCALA_CLI_JAR="$WORK/scala-cli.jar"
curl -fLsS https://repo.maven.apache.org/maven2/org/virtuslab/scala-cli/cliBootstrapped/1.20.0/cliBootstrapped-1.20.0.jar -o "$SCALA_CLI_JAR"
echo "42e0e1cae75a84e04413e6734fea8da540de3b3e3b64d7ee36c77c92f6af3420  $SCALA_CLI_JAR" | sha256sum -c -
export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:-} -XX:ActiveProcessorCount=4 -Xmx8g"
sh reproduce.sh
```

* [cohort.py](cohort.py) obtains the pinned public histories, derives an
  opening-only query file, and exports only regular Java source blobs from
  pre-report trees. Closure metadata stays outside the blind directory.
* [corroborate.py](corroborate.py) independently verifies opening hashes
  against another query of the same archive, plus git object identities
  and clock bounds. This checks transformation errors. The archive is a
  single historical source.
* [extract.sh](extract.sh) runs [Edges.scala](Edges.scala). It can resume
  on the same inputs after an interruption. Only atomically completed
  graphs are reused. The graph projection retains method positions and
  raw edge destinations independently of the call's full-name field.
* [predict.py](predict.py) takes only the blind inputs, graphs and a new
  output directory. It saves rankings and indexes and seals them with
  SHA-256. In the original run it ran concurrently with graph extraction
  using the optional `--wait` argument. Sequential replay uses the same
  inputs. A second ranking pass checks the full manifest for drift.
  [repeat.py](repeat.py) also rebuilds one graph per represented project,
  chosen by minimum snapshot SHA, in a fresh JVM.
* [fork_graph.py](fork_graph.py) uses four SHA-256 pinned Python modules
  from [the personal fork](https://github.com/moleus/cpg_rca/tree/a420a295b51645721ddcfb84da61d83941045bf5/research/flow)
  and NumPy 2.3.5 to compute a separate proposal for each input. A local
  Git export of the same four blobs is also accepted under
  `$WORK/upstream`. The benchmark, tests, labels and filtering code from
  that revision are never loaded.
* [score.py](score.py) validates every frozen input and output before it
  reads closure records and derives any patch labels. To rerun scoring
  alone pass the original manifest SHA-256 from [metrics.json](metrics.json)
  followed by its fork SHA-256 and an unused destination path. The file also records a separate hash
  of all prediction digests so graph serialization drift can be isolated.

Public data are live dependencies. Historical availability, repository
names and service limits can change. If a comparison fails, inspect the
local hashes and restore matching inputs before interpreting the result.
Do not publish the work directory. It contains third-party source, query
text, closure metadata and individual rankings.

## Sources and terms

[GH Archive](https://www.gharchive.org/) records GitHub public events.
The SQL in the two Python collectors uses the public
[ClickHouse playground](https://play.clickhouse.com/) and its
`github_events` table. The closure references use a restricted subset of
[GitHub closing keywords](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue).
The graph adapter reads the [Joern CPG](https://cpg.joern.io/#callgraph)
and compares it with a rule modeled on the fork's
[full-name lookup](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L308-L322).

The eight upstream source histories are pinned in [pins.json](pins.json).
License files at the pins are linked below. Upstream code, issues and
metadata remain subject to their own terms. This distribution contains
the experiment, configuration, aggregate measurements and documentation.
It redistributes no upstream code, issues, patches, compiled dependencies
or individual historical cases.

* [EsotericSoftware/kryo](https://github.com/EsotericSoftware/kryo/tree/0c38e746fee54ae33edc313f9c4deafda187e17b) · [terms](https://github.com/EsotericSoftware/kryo/blob/0c38e746fee54ae33edc313f9c4deafda187e17b/LICENSE.md)
* [brettwooldridge/HikariCP](https://github.com/brettwooldridge/HikariCP/tree/a4d93f4f85517f90e632b795486d7102e933d7ff) · [terms](https://github.com/brettwooldridge/HikariCP/blob/a4d93f4f85517f90e632b795486d7102e933d7ff/LICENSE)
* [classgraph/classgraph](https://github.com/classgraph/classgraph/tree/eda8348735c43ef9a288e0ea22d4f3abe668d84c) · [terms](https://github.com/classgraph/classgraph/blob/eda8348735c43ef9a288e0ea22d4f3abe668d84c/LICENSE-ClassGraph.txt)
* [codeborne/selenide](https://github.com/codeborne/selenide/tree/d09b6b3c20f4baaf54525ac53722ed7b505f3489) · [terms](https://github.com/codeborne/selenide/blob/d09b6b3c20f4baaf54525ac53722ed7b505f3489/LICENSE)
* [jknack/handlebars.java](https://github.com/jknack/handlebars.java/tree/c5fa40124a82c3a8df6e4632f6c67ee278d9c70b) · [terms](https://github.com/jknack/handlebars.java/blob/c5fa40124a82c3a8df6e4632f6c67ee278d9c70b/src/etc/LICENSE)
* [junit-team/junit4](https://github.com/junit-team/junit4/tree/890f3c972647de378f25e7271d8fbbd9d3456b79) · [terms](https://github.com/junit-team/junit4/blob/890f3c972647de378f25e7271d8fbbd9d3456b79/LICENSE-junit.txt)
* [square/javapoet](https://github.com/square/javapoet/tree/b9017a9503b76e11b4ad4c1a9f050e2d29112cb0) · [terms](https://github.com/square/javapoet/blob/b9017a9503b76e11b4ad4c1a9f050e2d29112cb0/LICENSE.txt)
* [xerial/sqlite-jdbc](https://github.com/xerial/sqlite-jdbc/tree/e9d20c3af76aabf90db2f2cab765c4b03c45c68d) · [terms](https://github.com/xerial/sqlite-jdbc/blob/e9d20c3af76aabf90db2f2cab765c4b03c45c68d/LICENSE)
