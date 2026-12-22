# Which observation can distinguish the executions?

These two diagnostics follow the [review of the Synapse changes](synapse-review.md). Both leave the original cohort, masks, ranks and denominator intact. Each can fail without changing those results.

## Replaying only the reviewed branches

For SYNAPSE-887 the question is whether two calls with identical observed messages can leave different property values. For the controller, check whether constructing a manager and reusing a manager with the hook already enabled are equivalent. The [driver](atlas/synapse_trial.py) verifies the revision, path and Git object identity of each extracted block. It inserts only the reviewed methods or branches into a [fixture](runtime/SynapseTrial.java.in) with in-memory collaborators. It never loads an Apache service. Build each version twice in separate temporary directories and require byte-identical output. Recheck every combination and record the source and output digests.

* Cross initial presence of A, a write to A or B, child addition or replacement and one or two elements. Capture the key of each property access, readback of A, object identity, number of appended children and digest of the two log messages. Expect insertion into the original object only after the change when a present A is the destination of child addition.
* Start with no manager, one with the hook disabled or one with the hook enabled. Check initialization count, identity, writes and final flag. Expect different final behavior only for the already enabled manager.

These are synthetic choices of input and collaborators. The experiment can establish a distinction a runtime probe could measure. It cannot infer the incident values, demonstrate a full service reproduction or estimate ranking accuracy.

## Recovering an observation site

The [scanner](whole/LogSites.java) and [matcher](whole/literal_sites.py) revisit all 70 parent trees from intake 19. Check file counts, aggregate content, original candidate streams and the full multiset of method keys for each tree. Keep diagnostics and abort on a method discrepancy. Exclude fix text. Use only the previously selected log events and exception headers.

Split literals at formatting placeholders. Require an exact sequence of at least two normalized tokens with eight alphabetic characters in the fragment. Direct calls with an explicit level require level evidence. Wrapper calls require an owner token. Match exception constructors to headers separately. Accept a unique site at method granularity only when all matches for the event in that channel resolve to the same unambiguous method. Compute the logger union before requiring uniqueness. Keep unmatched owners in the ambiguity check. Count distinct methods once even across repeated events. Raw literals, observations and code stay outside the published output.

For every repository with multiple reports, rotate observations to the next issue in lexical order, wrapping at the end. Use the same tree for both runs. Compare only paired rows when interpreting that control. A rotated match can be a real shared logging site. A unique match is evidence for an observation, not proof of the first cause. Report the 20 cases with a labeled method and no original logger among the 45 reports from separate projects independently of the six primary cases. Another six have neither a label nor a logger. Keep all six in the intake coverage counts.

## Reproduction on a worker

Use the paths from the [scope experiment](scope-probe.md) and the original [intake script](whole/run19.sh). Keep the temporary adapted checkout and its parser settings. BASE19 is the absolute atlas directory, ST is its adapted copy and W contains the intake mirrors.

```sh
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm atlas.synapse_trial "$OLDW/eleventh/synapse.git" /dev/shm
cp whole/LogSites.java whole/literal_sites.py "$ST/whole/"
cd "$ST"
export PYTHONPATH="$ST:$ST/whole:${SITE19:-/workspace/atlas8/lib313}"
export ATLAS_INTAKE=nineteenth RUN="$H"
python3 -Bm whole.literal_sites "$W" /dev/shm fixtures
python3 -Bm whole.literal_sites "$W" /dev/shm "$BASE19/whole/results/literal-sites"
```

The first command writes three tables under `whole/results/synapse-trial`. The last produces a row for each available tree and observation pairing in `cases.csv`. The fixture includes ambiguity, owner and token-boundary controls.

## Two observed return paths

Run `python3 -Bm atlas.return_trial "$W/nineteenth" /dev/shm` with the original checkout on PYTHONPATH. The driver requires four pinned Git blobs and the eight ordered graph witnesses for COCOON-2076 and WAVE-332. It checks read, result and call coordinates before comparing the actual method bodies twice per revision. Only the harness, state table and digests are retained.

* Change the application context between two servlet map requests. Hold the context fixed, replace it at an equal startup time, then replace it with a later startup time in fresh trials. Count bean reads and compare map identity. The equal-time control checks whether stale state can survive the fix.
* Change a personal wave map between iterator reads. Cross that intervention with all-user versus personal queries. Use one entry per distinct key and a deterministic LinkedHashMap iterator. Check whether the returned object aliases the subscriber's map and whether the second read fails.

The fixture controls the collaborators and mutation order. It does not replay a production scheduler, test Guava internals or guarantee safe copying during mutation. Both tests were designed after viewing fixes. No resulting feature enters a sealed ranking.
