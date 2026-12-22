# Can compatible paths alone rescue the old misses?

On the **60 original development cases** the old producer order hit 17. Even a perfect selector restricted to the following extra signals could reach only 48 while protecting every old hit. That is exactly the required count before allowing for a single ranking error. **There is no observed 48-hit ranking here.** This is a ceiling for one way of augmenting the old order. The other 211 original reports do not enter this denominator.

| Evidence allowed in addition to the 17 old hits | Reports with evidence | Additional misses covered | Optimistic total |
|---|---:|---:|---:|
| First compatible receiver witness through 24 edges | 28 | 21 | 38 |
| Any compatible receiver walk through 24 | 31 | 23 | 40 |
| Any compatible receiver walk without a depth limit | 39 | 29 | 46 |
| Compatible values without receiver edges, unlimited | 31 | 23 | 40 |
| Either unlimited search or an edited observation method | 43 | 31 | 48 |

Count each report once, including all six reports with a directly edited root. For the other evidence consider off-root edits only. “First” checks the saved first shortest path. “Any” allows another compatible route. The [compatibility check](whole/ALTERNATIVES.md) reconciles argument and return sites. It cannot certify the runtime path. When checking the first witness, just eight reports have a compatible path starting on a changed old line. The line check is post-fix evidence used only for diagnosis.

## Where evidence disappears

* **Expanded roots** add FLINK-29816 and FLINK-9458 beyond the unlimited compatible receiver search. The earlier [distance audit](original-paths.md) used the original roots. Its totals belong to that projection.
* **Hard pruning** would lose the old hits on FLINK-1119, FLINK-6541, FLINK-7294, FLINK-7732 and FLINK-7978. None has a compatible route or an edited root here. Preserve every method when suppressing a specific impossible walk.
* **Four missed reports have ordinary routes but no accepted one.** FLINK-20615 concerns reuse after connection failure, FLINK-28984 visibility during close, FLINK-32945 listener registration after restore and FLINK-33248 an empty argument list. A conflict in this model does not prove that the patch is unreachable at runtime.
* **Eight more misses** have no ordinary receiver route or edited root either. [Prior patch readings](original-reviews.csv) include a disabled assignment in ZOOKEEPER-1319 and an absent constructor binding in FLINK-38098. Better selection among existing assignments cannot instantiate a missing write.
* **State restoration** reaches at most two of five cases, representation three of five and lifecycle eight of eleven. Together they account for eight uncovered reports in the case table. These categories were assigned after reading patches and must stay outside ranking.

## Variables and replay

Among the 60, ten have an ordinary saved receiver path through a local or parameter with no field or unbound access anywhere along it. Thirty-five touch instance state and six touch static state. These counts overlap between edits and use the 24-edge [first-witness audit](first-exit.md). They describe observed static paths. A variable touched somewhere on the path need not carry the first transfer into another method.

[Per report](results/mechanisms61.csv) · [Per mechanism](results/mechanisms61-groups.csv) · [Join and checks](atlas/mechanisms61.pl). Run `prove atlas/mechanisms61.t` to validate all 246 direct edits against the two walk modes and check the report totals against both published audits.
