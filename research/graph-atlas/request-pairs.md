# Which log pairs require different objects?

The [observation parser](project-observations.md) now checks the [twelfth](results/twelfth-observations.csv) and [thirteenth](results/thirteenth-observations.csv) inputs as well. Each report must reproduce the archived Jira field digest and log count. The UUID check uses the [same definitions](project-requests.md) on the [twelfth](results/twelfth-opaque.csv) and [thirteenth](results/thirteenth-opaque.csv) reports. No fix or model output enters this check.

| Reports | Recognized lines | Distinct within report | Fewer than two distinct | At least two full dates | At least two offsets | Repeated thread or bracket | Repeated named ID | Any UUID | Repeated UUID |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Twelfth, 178 | 2444 | 2030 | 63 | 40 | 2 | 18 | 0 | 3 | 0 |
| Twelfth primary, 26 | 746 | 617 | 0 | 12 | 1 | 5 | 0 | 0 | 0 |
| Thirteenth, 91 | 904 | 784 | 42 | 7 | 0 | 3 | 0 | 4 | 0 |

The two reports with multiple offset-qualified dates, MRELEASE-1114 and MRELEASE-1022, have nested and outer Maven finish messages. They do not identify two method invocations in one request. Repeated thread names can span tasks. Missing identifiers convey no ordering constraint.

## One contradiction at the message object

In TINKERPOP-2769 the first retained line announces startup. The next two lines warn of traversal timeouts and carry distinct request identifiers. At the pinned parent the [processor captures a message](https://github.com/apache/tinkerpop/blob/dc9a3494e4abccdb74cae845e99a52da8458b3d7/gremlin-server/src/main/java/org/apache/tinkerpop/gremlin/server/op/traversal/TraversalOpProcessor.java#L153-L155) and [formats that object in the warning](https://github.com/apache/tinkerpop/blob/dc9a3494e4abccdb74cae845e99a52da8458b3d7/gremlin-server/src/main/java/org/apache/tinkerpop/gremlin/server/op/traversal/TraversalOpProcessor.java#L235-L237). Its [final UUID field](https://github.com/apache/tinkerpop/blob/dc9a3494e4abccdb74cae845e99a52da8458b3d7/gremlin-driver/src/main/java/org/apache/tinkerpop/gremlin/driver/message/RequestMessage.java#L34-L48) is [printed directly](https://github.com/apache/tinkerpop/blob/dc9a3494e4abccdb74cae845e99a52da8458b3d7/gremlin-driver/src/main/java/org/apache/tinkerpop/gremlin/driver/message/RequestMessage.java#L163-L168).

Under that logging site, ordinary Java construction and an unmodified transcript, reject only the hypothesis that warnings 2 and 3 observed the **same RequestMessage instance**. Both pairs involving startup remain undecided. The result is conditional on the source version and authentic logging. A copied identifier can recur in two distinct messages. The opposite inference would be unsafe. Keep shared components, common upstream writes, candidate methods and indirect causes. This diagnostic removes one identity hypothesis in the [pair table](results/request-pairs.csv). It removes zero methods and has no ranking credit.

The [replay](atlas/tinker_request.pl) checks both Git tree entries and blob contents. The [predicate](atlas/TinkerRequest.pm) reads the outer request field in the complete recognized template. [Controls](atlas/tinker_request.t) cover truncated messages, nested IDs, unknown templates and equal IDs. No raw UUIDs or payloads are exported. Use the same caches as the input audits. With a partial mirror, supply a second argument to the last command naming a directory containing the two pinned source files.

```sh
prove atlas/log_evidence.t atlas/tinker_request.t &&
for wave in twelfth thirteenth
do
  perl atlas/project_observations.pl --"$wave" "$W" 90 > "$W/$wave-observations.csv" &&
  cmp "$W/$wave-observations.csv" "results/$wave-observations.csv" &&
  perl atlas/project_observations.pl --"$wave" "$W" 90 --opaque > "$W/$wave-opaque.csv" &&
  cmp "$W/$wave-opaque.csv" "results/$wave-opaque.csv" || exit 1
done &&
perl atlas/tinker_request.pl "$W/thirteenth" > "$W/request-pairs.csv" &&
cmp "$W/request-pairs.csv" results/request-pairs.csv
```
