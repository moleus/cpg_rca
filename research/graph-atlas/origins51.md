# When an object escapes its declaring method

The [earlier review](seventeenth-review.md) identified EAGLE-471 as a failure while serializing an object graph. Both accepted exception headers name the same runtime class. The pre-fix [field declaration](https://github.com/apache/eagle/blob/e383e879622b27bf43ff1be4fd062acda1cfbbd5/eagle-core/eagle-alert-parent/eagle-alert/alert-engine/src/main/java/org/apache/eagle/alert/engine/runner/AlertBolt.java#L103) initializes a pool before the [read](https://github.com/apache/eagle/blob/e383e879622b27bf43ff1be4fd062acda1cfbbd5/eagle-core/eagle-alert-parent/eagle-alert/alert-engine/src/main/java/org/apache/eagle/alert/engine/runner/AlertBolt.java#L136). The [patch](https://github.com/apache/eagle/commit/2cd17cbfa2a5788e9514a441c90d0e7076ca17ba) moves acquisition into execute. Neither labelled method contains the old field initializer. The second method loses only blank lines. The registered ranks were 45 and 151. Both methods have a call path at distance four and neither has a recorded reverse data path.

## Selection and limits

Of the [626 reports](results/activation49.csv), fourteen trigger the type expression. This expression includes every occurrence of the exception name with word boundaries in the accepted logs and unsuppressed exception headers. [Checking those fourteen](results/serialization51.csv) finds just one report with NotSerializableException, naming java.util.concurrent.ThreadPoolExecutor twice. This is a retrospective case study. The input record does not identify a particular object or prove which field the serializer visited. A read in execute may never have occurred. The changed method is a possible remedy for that earlier write.

## Checks

1. Run five JDK pool factories on a fresh JVM. Put each pool into a small serializable holder and write it into a discard stream. Compare the observed type and the exception message against the recorded type. Include a plain string control. Do not start tasks, read serialized bytes or run project applications. The probe describes the current JDK only.
2. Process every pre-fix Java file. Check manifest, graph digest, root digest, declaration counts and unrestricted reverse traversal. Use a typed invocation targeting java.util.concurrent.Executors. Require an actual assignment into a class field initializer, a store edge to that declaration and a load from the same declaration for every reported read. Retain the graph IDs and distances to each node. A distance of −1 means the observation did not reach that node. Method ID zero means outside a recorded method.
3. For each regular instance field of a production file that matches the runtime type, project to all reader methods. Exclude static and transient declarations from the projection. Report the distinct group size and overlap with both edits after scoring. Count neither a field alone nor a simulated serialization as a method hit. Test shadowed names, a disconnected second object, a transient member, a static member and a different runtime type.

The diagnostic covers direct factory initializers. It does not model custom serialization, alias lifetimes or containers reached through other objects. A factory with multiple possible runtime implementations could match by coincidence. The evidence tests a local explanation and has no independent Top-10 interpretation.

## Reproduction

Use the seventeenth source and observation cache in the cloud. Use new disposable class and work directories. The build reuses the [graph overlay compiler](whole/cuts43.py). Only the staging copy changes. The worker's original digest must agree.

```sh
perl atlas/activation49.pl "$W" | cmp - results/activation49.csv
perl atlas/serialization51.pl "$W" | cmp - results/serialization51.csv
export PYTHONPATH="$PWD:$PWD/whole" R="$PWD" ATLAS_INTAKE=seventeenth
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export RUN="$F/run51" CUT_WORK="$F/tmp51" WHOLE_CLASSES="$F/classes51"
python3 -Bm whole.origins51 build
python3 -Bm whole.origins51 verify
```
