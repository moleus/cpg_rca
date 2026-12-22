# Reachability, ranking and competing declarations

## What a hard cutoff discards

Use the [20th](whole/results/twentieth/orders.xz) and [21st](whole/results/twentyfirst/orders.xz) published vectors. The [comparison](whole/reach52.py) verifies the archived worst ranks and depth vectors, keeps every candidate including the tail without a numeric declaration ID and seals its scores before joining any label. Reproduce both the registered order and distant. For any positive mixed call distance, unrestricted data distance and data distance through 24 edges, compare promoting the whole reached group against requiring membership in that group. A method outside the group cannot score a hit under the requirement. In the promotion variant, the original order within both groups remains intact. Dropping unreachable methods is diagnostic only.

In another order, multiply rank plus five by the fraction reached if reached. Also halve that product for a positive path beyond 24 steps, or quarter it at 24 steps and below. Smaller is better. Compare with moving the depth classes by half the declaration count, leaving the tail alone. The near and remote variants instead halve rank plus five only when the data path coincides with a one or two hop call path, or only when it does not, respectively. Rotate the remote mask as a control. Preserve the worst rank of ties. The per-edit variable flag refers to the loss of all observed data paths to that edit in [the separate ablation](flow43.md). These scores do not estimate the ranking after removing particular kinds of variables.

All 217 reports and 660 direct edits have already been examined. Report exploratory gains and losses for each panel and its difficult cases. No order changes the frozen 22nd study.

```sh
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest whole.test_reach52
python3 -Bm whole.reach52
python3 -Bm whole.reach52 --verify
```

## Which source definition wins

In THRIFT-517 four unbound methods carry frame roles in the Java ME sources. The main Java tree defines the same types. In MPLUGIN-452 there are 166 unbound methods in files with competing declarations. These two examples were selected after inspecting [the recorded paths](whole/results/cuts43).

[Rotate the files](whole/rotate53.py) only within each disjoint set of conflicting paths, preserving the original slots. Each file has a turn as the first definition. Include every source file at every step. Keep the same seed set and compiler inputs. Check the first graph against the published digest and every unbound ID. Match methods across rounds by path, line range, name and occurrence within the same key. Require unchanged method inventory and observation roles. Save the original ID, ordered binding indicators, unrestricted data depths and mixed call depths. A row is retained for every unbound method in the baseline, every root, every edit and every changed method. The remaining methods have invariant observations and binding status.

A method with a symbol in at least one ordering has a possible binding. Each path must exist in one entire run. Combining edges across incompatible source layouts could manufacture a path. Testing the rotations neither reconstructs the original build nor enumerates combinations of modules.

Use the same cloud inputs as the [ablation](flow43.md). In the corresponding working copy, give each panel a fresh WHOLE_CLASSES and the existing absolute W, R, CUT_WORK and RUN. THRIFT-517 used the stock compiler. Run each command in its corresponding panel.

```sh
python3 -Bm whole.rotate53 build THRIFT-517
python3 -Bm whole.rotate53 verify THRIFT-517
python3 -Bm whole.rotate53 build MPLUGIN-452
python3 -Bm whole.rotate53 verify MPLUGIN-452
```

## A second pass on newly matched loggers

The [independent literal scan](whole/ANCHORS20.md) found two single new method identities for log records. NETBEANS-6401 has nine matching observations with one production method. NETBEANS-3903 has one match outside production and existing frame observations. Neither method is a direct edit. [This replay](whole/anchor_paths54.py) resolves both archived identities by digest, promotes each to a logging method in its own snapshot and keeps all previous frames. Require the exact same graph digest with only the root choice changed. Compare the number of applicable log calls, reached methods and unrestricted depths to each edit. A new logging method need not contain any call recognized by the graph as a log. This is a reachability check. The original ranks stay frozen.

Run sequentially in the 20th panel's working copy with the same compiler, heap and classes as the variable ablation. Call each a second time to check the original output byte values.

```sh
for issue in NETBEANS-6401 NETBEANS-3903
do
    python3 -Bm whole.anchor_paths54 "$issue" "$ST/whole/results/twentieth/methods.tsv.xz"
done
```
