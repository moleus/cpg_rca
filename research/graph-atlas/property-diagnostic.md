# A property can cross a serialization boundary

[USERGRID-644](https://issues.apache.org/jira/browse/USERGRID-644) is one of the fourteen [unconnected prior misses](line-ceiling.md). Its graph includes 1,860 Java files and 14,439 methods. The earlier retrieval found the sole labeled method, but its rank was 202. None of the twelve data or directed-call columns reached it. Even mixing caller and callee directions without a depth limit missed it.

## Evidence

* The nested Jackson error names an unrecognized property `deleted` on `org.apache.usergrid.persistence.graph.impl.SimpleEdge`. The [pre-fix reader type](https://github.com/apache/usergrid/blob/903d57405b887fa903ebfd6bcb5837c4d5ed5e5f/stack/corepersistence/graph/src/main/java/org/apache/usergrid/persistence/graph/impl/SimpleEdge.java#L32-L79) exposes getters for the four other properties in the message.
* The [subclass](https://github.com/apache/usergrid/blob/903d57405b887fa903ebfd6bcb5837c4d5ed5e5f/stack/corepersistence/graph/src/main/java/org/apache/usergrid/persistence/graph/impl/SimpleMarkedEdge.java#L32-L52) declares a final instance field `deleted`. The constructor writes it on line 40. The second constructor delegates on line 45. The getter `isDeleted` returns the field on line 51.
* The [change](https://github.com/apache/usergrid/commit/76cf9c4bf3c09cdda146398641e8a59ea3bc3cb3) adds `@JsonIgnore` to the getter. This supports a mismatch between the property exposed by a writer and the type used by the reader. The trace alone cannot identify the runtime class of the original writer, mapper configuration or bytes. The field is local to an object. Reconstruction across serialization requires information beyond a Java assignment edge.

## Diagnostic and negative control

The [screen](atlas/PropertyDiagnostic.pm) requires a recognized log or exception header containing a Jackson-style unrecognized field and a qualified receiving class. It rejects suppressed headers, nonidentifier keys and keys without a class. A prospective writer is a production method named `getX` or `isX` in another source file in the same package path. This is a naming heuristic. It cannot prove subtyping, visibility or a zero-argument signature. It misses renamed fields, unconventional accessors and writers outside that package.

The [channel scan](results/property-observations.csv) checks the description fingerprints of 298 previously studied reports, including 60 original cases, 228 earlier cases and ten from intake 17. **Only the motivating case triggers.** Removing exception headers leaves zero triggers. No transfer benefit can be established here.

The [full-pool check](atlas/property_ranks.pl) verifies ordered candidate hashes. It places the eligible methods above the rest, preserving prior scores and taking the worst tied position. Compare removing package specificity and keeping logs alone. [The replay](results/property-ranks.csv) finds one getter in the package and eight across the project. Either promotion places method 8071 first among 14,439 candidates. Removing the exception header leaves it at 202. This is a post hoc experiment. It does not change any frozen score.

```sh
perl atlas/typed_observations.pl "$W" --properties > "$W/properties.csv"
cmp "$W/properties.csv" results/property-observations.csv
prove atlas/property_diagnostic.t
perl atlas/property_ranks.pl "$W"
```
