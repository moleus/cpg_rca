# Unexpected compiler failures

MNG-8469 at 677e3b01bbaf2135698c0c251bd6fd4a6f6465b1 failed both production and all Java attribution on OpenJDK 21.0.13 at Attr.visitYield. A TaskListener identified MetadataBridge in maven-compat as the last source entering analysis. Its switch returns Nature from the external Maven Resolver API. The pre-fix root pom.xml specifies resolverVersion 2.0.5. Adding just that one verified API jar to the type path sufficed. No class in that jar is executed. Rerun all three scopes with identical signatures in a separate directory and mark them in the resolver_api column. Keep the original selected result out of the matched comparison.

```sh
python3 -B run.py --cohort past --issues MNG-8469 --resolver --out repaired --cpus 1 --heap 2400
python3 -B score.py --cohort past --projects maven --repaired "$RUN/repaired" --output "$RUN/peer"
python3 -B verify.py maven --root "$RUN/peer"
```

Omit the project filter and output override for the complete earlier group. The compiler runner checkpoints each projection separately. A failure is logged and skipped so other cases can run. Scoring requires all expected projections, including failed cases after a successful retry.

TIKA-4739 at a2bc3513ac9c2dd6d0f63ea37363c3a3ec172cb4 hit the same compiler assertion. The last class in the task listener was PipesParsingHelper. The parent dependency management specifies jakarta.ws.rs-api 4.0.0. Providing that single signature jar permitted 1,392 production and 2,047 all-source files to be processed. The output marks jakarta_ws_api. The case is also in the 89-report diagnostic sample. Rebuild the three matched scopes via `python3 -B run.py --cohort past --issues TIKA-4739 --rescue --out repaired`. Run each affected issue separately and keep the original selected results in the main folder. Both retries use hashes from rescue.py. The main and sensitivity comparisons exclude the marked rows together only in the explicit omission control.
