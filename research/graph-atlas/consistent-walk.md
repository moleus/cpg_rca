# Recovering alternatives to mismatched calls

The [complete witness audit](whole/ORIGINAL-WITNESSES.md) saved 389 off-root receiver routes. Of these, 215 enter a method through one call and use its return at a different call in the same segment. Rejecting only the selected route leaves 174 edits with a witness. **Searching again on the saved edges reaches 195.** This is a lower bound on graph reach for this search policy. It says nothing about Top-10 placement. The saved routes were selected using labels, so this subset cannot serve as a candidate graph for evaluation.

## Why a single bit suffices here

The [Java graph builder](runtime/VariableGraph.java#L274-L289) emits an operand edge from an argument expression to its call before emitting the argument edge into the formal. The [whole-project graph](whole/Whole.java#L229-L242) retains both. A store or load starts a new segment for the historical call-pair check. A segment may begin or end inside an activation.

Consider a shortest walk passing that check with unit edge costs and an operand edge available for every argument. If it contains a matched argument and return, replace the excursion from the argument expression to the original call by the direct operand edge. The endpoints stay the same. Removing a matched pair and its nested pairs preserves compatibility. There is no intervening storage boundary. The shorter walk contradicts minimality. Thus a shortest compatible walk has all unpaired returns before any arguments in each forward segment.

[Reverse search](atlas/ConsistentWalk.pm) starts at every observation. Keep a bit indicating that a return has already occurred since the last store or load. Set the bit at returns, clear it at storage boundaries and skip arguments when it is set. Keep both states per node. A breadth-first search visits each state once. The result can repeat a node in a different state. Record that explicitly. The simplification depends on the direct operand edges, the segment policy and unit costs. It does not extend automatically to a query that requires visiting a particular callee or to an arbitrary graph without these shortcuts.

The bit prevents one kind of false return. A field boundary may still join different objects and an operand shortcut can skip a callee that ignores its input. Cross-thread timing and branch feasibility remain unknown.

## What survives in the recorded subgraphs

[The replayer](atlas/recombine_walks.pl) unions the 44,131 exported node occurrences by issue and compiler ID, using all five witness kinds. No edge is invented. Some operand shortcuts may be missing from the export. Values excludes receiver edges. In both modes every off-root historical distance through 24 edges, including each miss, must reproduce before the second search. No selected shortest route had a matching or ambiguous pair. All original passing distances survive.

| Mode and set | Edits reached | First route passes | After search | Reports passing before | Reports passing after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Receiver, 271 | 389 | 174 | 195 | 79 | 80 |
| Values, 271 | 366 | 147 | 164 | 70 | 71 |
| Receiver, strict 60 | 129 | 41 | 48 | 28 | 28 |
| Values, strict 60 | 122 | 34 | 41 | 24 | 24 |
| Receiver, no prior frame contact 55 | 127 | 40 | 46 | 27 | 27 |

[Results by method](results/recombined.csv) · [Results by group](results/recombined-summary.csv)

Of 21 recovered receiver edits, two tie the old distance and 19 require more edges. None of the selected replacement paths repeats a node. FLINK-9427 is the only additional report with a passing route. Methods 35762 and 35793 move from incompatible distances of 8 and 14 to passing distances of 11 and 17. On FLINK-15437 the four-edge path via checkNotNull is replaced by a four-edge path via the yarnClient field and getYarnClient. The [patch review](witness-contact.md) explains why that route alone cannot diagnose the configuration bug.

## Reproduction

The tests include 768 independent comparisons with forward stack enumeration on 256 small acyclic graphs, plus nine controls for bad returns, a field reset, a cycle, depth, receiver edges and open-ended calls.

```sh
prove atlas/consistent_walk.t
perl atlas/recombine_walks.pl "$OUT" | cmp - results/recombined-summary.csv
cmp "$OUT" results/recombined.csv
```
