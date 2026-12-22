# EAGLE-471 — can the writer sit outside any method?

One of 626 previously inspected reports had the relevant exception in the [fourteen type matches](../results/serialization51.csv). Both accepted headers identify java.util.concurrent.ThreadPoolExecutor. The report motivated the diagnostic. This is a retrospective mechanism check.

## Results

The complete parent `e383e879622b27bf43ff1be4fd062acda1cfbbd5` contains 1,312 Java files and 8,244 methods. Original manifest, observation digest and graph digest agree. The graph is `a92517201a3c9e35e945d2359fa443e9c8f36c57756ad3d0be1c53afc3053991`. Of 525 instance initializers, 520 writes have no method owner. Only 26 initializers are reachable from the observations. See [counts](results/origins51/counts.csv).

In the pre-fix [AlertBolt field](../origins51.md) at line 103, typed Executors.newFixedThreadPool call 19271 has an **assign** edge to write 19273 (owner 0, outside recorded methods), a **store** from 19273 to field 19270, and a **load** from 19270 to read 19373 on line 136 in execute (method 1264). These are existing directed edges. The static chain is present even though the observed roots miss it.

| Input | Matched keys | Root calls | Distinct nodes reached | Depth of call / write / field / read |
|---|---:|---:|---:|---|
| Logs | 2 | 8 | 179 | −1 / −1 / −1 / −1 |
| Frames | 5 | 75 | 3,703 | −1 / −1 / −1 / −1 |
| Combined | 7 | 83 | 3,758 | −1 / −1 / −1 / −1 |

These are graph roots associated with methods, not counts of emitted messages. [Separate passes](results/origins51/channels.csv) keep the graph unchanged and verify the combined minimum individually for every recorded node. Distances use the unrestricted receiver traversal. Both edits have mixed call depth four and no reverse data path in the recorded method results.

[Eleven rows](results/origins51/chains.csv) involve six field identities and six readers before applying the production and persistence checks. The matching group has one method. The [edit comparison](results/origins51/edits.csv) follows scoring.

| ID | Registered rank | Change | Selected |
|---|---:|---|---|
| 1264 | 45 | Behavior, acquisition moved into execute | Yes |
| 1268 | 151 | Formatting, blank lines only | No |

A selected reader could point to a remedy even if serialization fails before that read ever executes. The type cannot establish the instance, its traversal by a serializer or the execution of the reader. A matching group of one confers no independent Top-10 result.

## Controls and repeatability

OpenJDK 21.0.13 rejected all five pool holders. Only the fixed and cached factories produced the exact reported type. The other three produced wrapper or scheduled types. The plain string succeeded. No tasks were submitted and no serialized bytes were retained or read back. [JDK table](results/origins51/jdk.csv). The synthetic fixture includes shadowing, a disconnected second object, transient and static fields and a different runtime type. Its reachable chain had read, field, write and call depths 1, 2, 3 and 4. The disconnected matching object still passed the type filter, an explicit false-positive risk.

Run the [original build and verification](../origins51.md) with the original panel 17 workspace and fresh overlay classes. From the same root use

```sh
python3 -Bm whole.byte_replay50 origins51 verify
python3 -Bm whole.origin_roots51
python3 -Bm whole.byte_replay50 origin_roots51
```

[The verifier](byte_replay50.py) also serializes each replay into a new temporary directory and compares bytes. All five tables matched. Only JDK probes and static source analysis ran.
