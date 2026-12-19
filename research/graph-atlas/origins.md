# Where 137 log anchors went missing

The [Flink](results/origins-flink.csv) and [ZooKeeper](results/origins-zookeeper.csv) ledgers cover all 271 earlier development cases. The original matcher resolved 134. An unresolved anchor says nothing about distance to a fix. We inspected the remaining 137 separately, including output paths that bypass Java logging calls. Categories are retrospective hypotheses about the available symptom. They do not label the cause of the incident.

| Primary source hypothesis | Cases | What remains to establish |
|---|---:|---|
| Build or test runner | 64 | Connect the test failure to a production invocation |
| Flink SQL console | 31 | Find the earlier step that supplied the error to the printer |
| External dependency or application | 15 | Identify the component and the boundary it crossed |
| Named class with unverified site | 10 | Verify the runtime version, wrapper or template |
| Other format | 5 | Distinguish an audit record, script or diagnostic text from a log |
| Truncated or almost empty | 5 | Obtain the missing message or next line |
| Scala or inherited logger | 3 | Resolve the implementation and dispatch |
| Literal with different severity | 2 | Check version and mapping between logging frameworks |
| Java wrapper with matching literal | 1 | Verify the dynamic value |
| Line in field initializer | 1 | Represent executable code outside ordinary methods |

[Raw Flink](results/rescan-flink.csv) and [raw ZooKeeper](results/rescan-zookeeper.csv) are intermediate candidate lists. The scan visited parent snapshots, including Java, Scala, Python and shell sources. It records the best textual lead and the count of distinct locations. It uses a limited literal grammar. Even a unique occurrence can be a consumer. In 64 Flink cases a shell hit ranked first, including package names in comments, exclusions and grep filters. These matches receive no credit. The [second pass](atlas/origins.py) checks concrete uses and separates human review from the broad search. A category such as build or test means at least one signal suggests that origin. It cannot rule out a relevant line elsewhere in the report.

## From constant to consumer

For all 31 console cases a declaration in CliStrings led to one or two production methods using the constant and a print or formatting operation. In 27 the declaration is MESSAGE_SQL_EXECUTION_ERROR. That text can be printed after unrelated parser, planner, connector and runtime failures. Of the other four, three use MESSAGE_EXECUTE_STATEMENT and one MESSAGE_UNKNOWN_SQL. Constant references are potential consumers. The predicate does not prove which call ran.

Starting from these consumers with the original four-step beam and state edges reached a modified method in seven cases. One was adjacent, one was two steps away, one was three steps away and four needed four steps. The only Top-10 match by displayed path order was the adjacent case FLINK-15468. None of these retrospective diagnostics enters a held-out score. The beam can truncate valid routes. A constant-to-printer edge alone cannot recover the preceding exception path.

[FLINK-1115](https://issues.apache.org/jira/browse/FLINK-1115) wraps a literal in getLogString at the logging call. In [ZOOKEEPER-1069](https://issues.apache.org/jira/browse/ZOOKEEPER-1069) the report carries FATAL while the parent source says error. Silently equating those levels would hide source drift. For [ZOOKEEPER-4843](https://issues.apache.org/jira/browse/ZOOKEEPER-4843), the numbered shutdown line is inside the SYSTEM_EXIT lambda stored in a static field. There is no enclosing ordinary method. The observable exit occurs downstream of the [length check](remote-replay.md). A shutdown signal cannot by itself tell us which earlier value was wrong.

## Replay

From the [original parent stores](remote-replay.md), run the following. The files retain source coordinates and symbol names only. The original scores stay frozen.

```sh
for p in flink zookeeper; do
    python3 -Bm atlas.rescan "$W" "$p"
    python3 -Bm atlas.origins "$W" "$p"
done
python3 -Bm unittest atlas.test_origins
```
