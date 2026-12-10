# Agent packet selection v2: targeted regression

This is a post-hoc check of an input selection defect found in the frozen v1 pilot.
It is not a new estimate of overall agent accuracy. Do not combine these responses
with the primary pilot results. Keep the v1 packets and responses unchanged.

## Fixed change

The v1 union can omit a frequent error if that error already occurred before the
boundary. Its count can be below the two most frequent routine messages after
the boundary. Service error totals alone do not retain the missing message text.

V2 retains all four v1 lists. It adds two lists for each service:

1. The two most frequent error-word messages after the boundary, whether new or old.
2. The two messages with the greatest positive `count_after - count_before`.

Each list has at most two messages. Sort by descending selection score, then text.
The growth list excludes zero and negative growth. The other five lists use their
window's message count. The final union is shown in text order. Repeated messages
appear once and record every list that selected them.

The unchanged four lists are top before, top after, top new error, and top new any.
New means absent from the complete preceding window for that service.
The fixed, case-insensitive error pattern is
`error|exception|failed|failure|fatal|panic|unavailable|timeout|timed out|refused|traceback`.

Every v2 packet records all six rules and limits. Each service records every
ordered list, its evidence IDs, and its selection scores, including empty lists.
UUID, email, number, and whitespace normalization remain the same as v1.

## Inputs and comparison

Use the same blind 120-second windows, fixed candidate universe, static artifacts,
and exact `agent_prompt.md` bytes as v1. The generator does not read answer files.
Only the selected message set and its selection metadata change. Both conditions
share the identical base packet. The code condition adds matching CALL candidates
and bounded local static context. These candidates do not prove an observed path,
branch, request link, precise fault mechanism, or root cause. Source/runtime
versions remain unverified. Request correlation remains absent.

Generate both conditions for all 60 cases. Run fresh isolated agents only on
`case_0045`, the case where the input omission was found. Use the same model,
reasoning settings, output budget, and fixed prompt in both conditions. Give each
agent only its assigned packet and prompt. Do not give previous answers or results.
This targeted case was selected after inspection. It cannot support a new general
accuracy estimate. Preserve both fresh responses, including failures or abstentions.

## Reproduce

```bash
python -m eval.ranking.prepare_packets \
  --blind-dir /path/to/blind \
  --artifacts /path/to/builder/output \
  --output-dir /path/to/packets-v2 \
  --selection-policy v2
```

The default remains `v1`. Use a separate output directory. The manifest records
input, artifact, generator, prompt, protocol, and packet hashes. Byte counts are
input-size measures, not model token or billing measurements.

Check that the 1-to-485 error is present in v2. Check both paired base packets for
equality. Report the targeted regression separately. Do not change primary scores.
