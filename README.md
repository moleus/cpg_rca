# Root Cause Analysis on Code Property Graph

## Table of Contents

- [Table of Contents](#table-of-contents)
- [Description](#description)
  - [Code Property Graph](#code-property-graph)
  - [Pipeline](#pipeline)
  - [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Requirements](#requirements)
  - [Input: exporting a CPG](#input-exporting-a-cpg)
  - [Running the builder](#running-the-builder)
  - [CLI options](#cli-options)
- [Output Artifacts](#output-artifacts)
  - [Log Trie](#log-trie)
  - [FLOW](#flow)
  - [FSM](#fsm)
  - [Index and summary files](#index-and-summary-files)
- [Core Modules](#core-modules)
- [Notebook: interactive exploration](#notebook-interactive-exploration)
- [Log observability coverage](#log-observability-coverage)
- [From a log line to the cause, for Java sources](#from-a-log-line-to-the-cause-for-java-sources)
- [Notes and Known Limitations](#notes-and-known-limitations)

## Description

### Code Property Graph

![cpg](./docs/resources/cpg.png)

A Code Property Graph (CPG) combines abstract syntax trees, control flow graphs, and data flow information into a unified graph structure. This enables powerful pattern matching, taint analysis, and semantic code understanding across multiple programming languages.

This project consumes CPGs exported from [Joern](https://cpg.joern.io) (as DOT files) and uses them for **static root cause analysis (RCA)**: reconstructing how a service's entrypoints reach logging statements, so that runtime log lines can later be mapped back onto the source-level call structure that produced them.

### Pipeline

For each service with a pre-built CPG, the pipeline performs three independent extraction steps:

1. **Log Trie** — every logger call (`log.Error`, `logrus.Warn`, `System.out.println`, etc.) reachable from a `CALL` node is traced backwards through `REACHINGDEF` (data-flow) edges to reconstruct its static message template (e.g. `failed to fetch the hostname for the pod <*>`). All templates are indexed into a prefix trie for fast matching against runtime log lines.
2. **FLOW** — starting from each structural entrypoint (a method with `in_degree = 0` in the internal call graph), the CFG is walked forward to build a `SemanticFlowGraph` per reachable method: source-level operations (assignments, conditions, loops, calls, returns) as nodes, and control-flow transitions (including branch labels `TRUE`/`FALSE`/loop conditions) as edges.
3. **FSM** — the `SemanticFlowGraph` of each entrypoint is compacted into a `StaticLogFSM`: a finite-state machine whose states are the *observable intervals* between one logger call and the next (or a return/dead end), and whose transitions are the logger calls themselves. This produces a compact, boundary-minimized automaton suitable for matching sequences of runtime log lines against expected static traces.

```
export.dot (Joern CPG)
        │
        ▼
 networkx.MultiDiGraph
        │
   ┌────┼─────────────────┐
   ▼    ▼                 ▼
 Trie  Entrypoints   (used by both branches below)
        │
        ▼
    EntrypointFlow.build()  ──▶  SemanticFlowGraph  (FLOW)
        │
        ▼
    LogFlowExtractor.extract()  ──▶  StaticLogFSM  (FSM)
```

### Project structure

- `services/*` — directory with Code Property Graphs, one subfolder per service, each containing an `export.dot` (Joern DOT export).
- `src/offline/constants.py` — CPG node/edge label strings matching the Joern DOT export schema, and project-level defaults (e.g. `DEFAULT_PROJECT_PREFIXES`).
- `src/offline/method.py` — `MethodConstructor`: builds a complete, ordered representation (`MethodGraph`) of a single method from its CPG `METHOD` node id (parameters, return type, locals, CFG, PDG, call sites).
- `src/offline/entrypoint.py` — `EntrypointDetector`: finds structural entrypoints using call-graph topology only (`in_degree = 0`, `out_degree ≥ 1` over internal, non-external methods).
- `src/offline/log.py` — builds log message templates from the CPG via backward data-flow traversal, indexes them into a `TrieNode` prefix trie, and renders a Matplotlib visualization.
- `src/offline/flow.py` — `EntrypointFlow`: builds one `SemanticFlowGraph` per reachable method directly from CFG edges (no path enumeration), producing an `EntrypointFlowResult` per entrypoint.
- `src/offline/finite_state_machine.py` — `LogFlowExtractor`: compacts a `SemanticFlowGraph` into a `StaticLogFSM` using a bounded data-flow walk between logger call boundaries.
- `src/offline/visual.py` — Graphviz renderers for `SemanticFlowGraph` (`draw_semantic_graph_graphviz`) and `StaticLogFSM` (`draw_log_fsm_graphviz`).
- `builder.py` — batch entry point: takes a folder of per-service CPGs and produces Trie/FLOW/FSM artifacts for every service and every entrypoint.
- `rca.ipynb` — exploratory notebook used to prototype the pipeline interactively, service by service.
- `output/*` — generated artifacts (see [Output Artifacts](#output-artifacts)), one subfolder per service.

## Getting Started

### Requirements

```bash
pip install networkx matplotlib pydot pandas graphviz
```

`graphviz` (the Python binding) additionally requires the Graphviz binaries to be installed on the system if you enable `--render-graphviz`.

### Input: exporting a CPG

Each service must be exported from Joern as a single `export.dot` file and placed under `services/<service_name>/export.dot`:

```
services/
  frontend/export.dot
  cartservice/export.dot
  checkoutservice/export.dot
```

### Running the builder

```bash
# Process every service found under services/
python3 builder.py --services-dir services --output-dir output

# Process a single service
python3 builder.py --services-dir services --output-dir output --service frontend

# Also render Graphviz PNGs for FLOW and FSM (slower)
python3 builder.py --services-dir services --output-dir output --render-graphviz -v
```

### CLI options

| Flag | Default | Description |
|---|---|---|
| `--services-dir` | `services` | Root folder containing `<service>/export.dot` subfolders |
| `--output-dir` | `output` | Root folder for generated artifacts |
| `--service` | *(all)* | Restrict processing to a single service by folder name |
| `--max-ddg-depth` | `5` | Backward data-flow depth used when reconstructing log templates |
| `--flow-max-depth` | `5` | Maximum interprocedural expansion depth for FLOW |
| `--flow-max-paths` | `50` | Retained for backward compatibility; has no effect on graph construction |
| `--render-graphviz` | off | Additionally render Graphviz PNGs for each entrypoint's FLOW and FSM |
| `-v`, `--verbose` | off | Enable debug-level logging |

## Output Artifacts

Running the builder produces, for each service, an `output/<service>/` folder:

### Log Trie

- `trie.png` — Matplotlib visualization of the prefix trie built from all detected log templates.
- `trie.json` — the same trie serialized as data:
  ```json
  {
    "templates_total": 77,
    "templates": [
      {"call_node_id": "...", "raw_template": "failed to fetch the hostname for the pod <*>", "tokens": ["failed", "..."], "static_count": 8}
    ],
    "trie": {
      "terminals": [],
      "children": { "failed": { "terminals": [...], "children": {...} } }
    }
  }
  ```

### FLOW

One `<entrypoint>.flow.json` per detected entrypoint, containing the entrypoint's `SemanticFlowGraph` for every reachable internal method: nodes (semantic units — assignments, conditions, loops, calls, returns — with `defines`/`uses`/`callee_full_names`), edges (with branch conditions), external calls, and a human-readable `summary`.

Optionally, `<entrypoint>.semantic.png` (Graphviz) when `--render-graphviz` is set.

### FSM

One `<entrypoint>.fsm.json` per entrypoint, containing the compacted `StaticLogFSM`: states (`ExecutionSegment` — observable intervals between logger calls, tagged `START_SEGMENT` / `BETWEEN_LOGS` / `RETURN_SEGMENT` / `INCOMPLETE_SEGMENT`), transitions (`LogTransition` — one per matched logger call, carrying the resolved log template), start/terminal state ids, and a `summary`.

Optionally, `<entrypoint>.fsm.png` (Graphviz) when `--render-graphviz` is set.

### Index and summary files

- `output/<service>/index.json` — one row per entrypoint: status (`ok`/`error`), reachable method count, semantic node/edge counts, FSM state/transition counts, and generated file names.
- `output/<service>/summary.json` — per-service totals: node/edge count of the raw CPG, template count, and entrypoint success/error counts.
- `output/services_index.json` — top-level summary across all processed services.

## Core Modules

| Module | Responsibility |
|---|---|
| `constants.py` | Joern DOT label/attribute constants; default project prefixes |
| `method.py` | `MethodConstructor` — parses one `METHOD` node into parameters, return type, locals, CFG, PDG, call sites |
| `entrypoint.py` | `EntrypointDetector` — topological entrypoint discovery (no naming heuristics) |
| `log.py` | Log template extraction (`build_templates_from_cpg`) + trie construction/matching (`build_trie`, `map_logs`) |
| `flow.py` | `EntrypointFlow` — CFG-to-semantic-graph construction (`SemanticFlowGraph`, `EntrypointFlowResult`) |
| `finite_state_machine.py` | `LogFlowExtractor` — semantic graph to boundary-minimized FSM (`StaticLogFSM`) |
| `visual.py` | Graphviz rendering for FLOW and FSM |
| `builder.py` | Batch CLI orchestrating all of the above across a folder of services |

## Notebook: interactive exploration

`rca.ipynb` mirrors the same pipeline interactively for a single service at a time — useful for inspecting intermediate structures (raw CPG, individual `SemanticFlowGraph`s, FSM transitions) and for prototyping runtime log classification against a built FSM catalog before promoting logic into `builder.py`.

## Log observability coverage

`eval/coverage.py` counts, per service and per entrypoint, the logger calls reachable through FLOW, the ones that are transitions of the entrypoint FSM (visible) and the rest (lost, in a callee or in the entry method). Entrypoints without a visible log are counted as zero-log. Definitions are in its docstring. It reads the `builder.py` output and needs only the standard library.

```bash
python3 -m eval.coverage output coverage/new   # writes coverage.json and coverage.md
python3 -m eval.compare coverage/old/coverage.json coverage/new/coverage.json   # exit 1 if visible decreases or lost increases
```

## From a log line to the cause, for Java sources

`src/javagraph` takes a directory with Java sources and a log file, and lists the methods that most probably caused the failure. For every method it tells the way through
the code from the failing line. It needs no compilation, no Joern and no network. It is independent of the pipeline above.

It needs Python 3.12. On macOS LightGBM also needs OpenMP: `brew install libomp`. Clone with `--depth 1`: the whole history with all branches is larger than 800 MB.

```bash
pip install -r src/javagraph/requirements.txt
python -m src.javagraph --repo examples/shop/src --log examples/shop/log.txt --entry shop.Main.main --top 4
```

```
Failure, line 5 of the log: shop.Sender - Timeout, order B-4 is not delivered after 5 ms
Written by Sender.deliver (shop/Sender.java:23)
12 methods in 6 files, 9 can have run

  1  Main.main  shop/Main.java:11  score -0.46
     Sender.deliver (Sender.java:23) <- parameter order (Sender.java:17) <- argument 1 given in Main.main (Main.java:21)
  2  Network.send  shop/Network.java:10  score -0.70
     Sender.deliver (Sender.java:23) <- condition (Sender.java:22) <- variable sent (Sender.java:20) <- result of Network.send (Network.java:10)
  3  Settings.load  shop/Settings.java:13  score -1.34
     Sender.deliver (Sender.java:23) <- variable limit (Sender.java:19) <- result of Settings.timeout (Settings.java:22) <- field Settings.timeout <- written in Settings.load (Settings.java:18)
  4  new Sender  shop/Sender.java:11  score -1.44
     Sender.deliver (Sender.java:23) <- variable limit (Sender.java:19) <- call of timeout (Sender.java:19) <- field Sender.settings <- written in new Sender (Sender.java:12)
```

The cause is `Settings.load`: it reads seconds and the code takes them for milliseconds. `RemoteSettings.refresh` writes the same field, but it is not in the list, because its log
line is absent.

How it works:

1. Read every file: classes, methods, calls, log statements (`syntax.py`), and what each value inside a method is made of (`values.py`).
2. Find the targets of every call by the rules of Java: types, overloads, overrides (`project.py`, `types.py`, `calls.py`, `overloads.py`). The types of the JDK come from the table
   `jdk.zip` (`jdk.py`, `jdk_types.py`), written by `jdk_table.py`. Then what a library or the language can call by itself, such as listeners, `toString`, `equals`
   (`library.py`), which function a call on an object runs (`flows.py`), and who changes the content of a variable or a field, also by a second name of the object (`changes.py`).
3. Find the log statement that wrote the failing line, and the methods whose log line is present or absent (`logs.py`).
4. Remove the methods that cannot have run: every run of the method writes a log line and the line is absent, or nothing that ran can enter the method (`pruning.py`).
5. Walk back from the failing line along values, conditions, exceptions, calls and fields (`dependence.py`, `walk.py`).
6. Order the methods that are left with a model trained on known bugs (`ranking.py`), and print the way in words (`explain.py`).

| Option | Meaning |
|---|---|
| `--at TEXT` | text of the line that reports the failure; the default is the last error of the log |
| `--entry CLASS.METHOD` | method where the request or the program enters; what it cannot reach is removed. The default is every method that the project never calls |
| `--top N`, `--json FILE` | number of methods to print, and a file for the result |

Limits:

- The code that ran and the sources must be the same version. A log line is found by its literal text; a message without literal text is not found.
- A missing line removes a method only when the log has all lines of the run. The tool takes a level as switched on for all classes when the log has a line of this level.
- With `--entry` of a request, code that ran before the request (start-up, configuration) is removed too. Use `main`, or leave the option out, when the cause can be there.
- The model learned on projects with hundreds of methods. In a project with ten methods the order says little, the ways still hold.
- Two objects of one class, the order of writes to a field, and values of keys are not told apart. Calls into other services are not followed.
- Of the exceptions that Java throws without a `throw` of the project, those of library calls, of arithmetic and of a write into a field lead into their `catch`. A read or a call
  through null is not followed: a change whose only effect is that such a read fails can be missed.
- A call that can throw is followed to the statements on the lines after it, not to another statement on the same line.
- When the class of an object cannot be told, every method with the name is taken: `new TreeSet<>(list).first()`, some generic methods of the JDK, reflection by
  the name of a method.
- Missing code has no line. The tool then lists the methods that could have changed a field on the way and do not, without a way in words.

Tests: `pip install pytest`, then `python -m pytest tests/javagraph`. The programs in `tests/javagraph/cases` show one feature of Java each; copy a directory there to add one.
The experiment on 818 real bugs and its result: [benchmarks/defects4j](benchmarks/defects4j/README.md).
