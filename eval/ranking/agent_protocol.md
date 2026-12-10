# Blind paired agent protocol

## Question

Does local static code context help an agent rank the source of an incident when the observed logs remain the same?

The task is service investigation ranking. It is not proof of a fault mechanism or a faulty source line.
The observation boundary is supplied. The experiment does not detect incident onset.

## Input preparation

Run from the repository root:

```bash
python -m eval.ranking.prepare_packets \
  --blind-dir /path/to/blind \
  --artifacts /path/to/builder/output \
  --output-dir /path/to/packets
```

The generator reads the blind `manifest.json`, each listed case's `logs.csv`, and public builder artifacts.
It does not read an answer file. Case IDs must have the opaque form `case_NNNN`.
The candidate universe is fixed for all cases: the manifest's observed service union plus `productcatalogservice`.
An observed service outside that universe is an error. Product Catalog remains a candidate even without logs.

For each service, group messages after replacing UUIDs, email addresses, and numbers.
Collapse whitespace. Preserve error words and other message text.
The fixed selection is the union of four lists:

1. The two most frequent messages before the boundary.
2. The two most frequent messages after the boundary.
3. The two most frequent new messages after the boundary that match the error-word pattern.
4. The two most frequent new messages after the boundary, with no error filter.

New means absent from the complete preceding window for that service.
Sort each list by descending count, then by text. Show the final union in text order.
The error pattern is `error|exception|failed|failure|fatal|panic|unavailable|timeout|timed out|refused|traceback`, without regard to case.
It is a fixed text filter. It is not an incident label.
Service totals include omitted messages. A service with no rows has zero totals and an empty message list.

Each message gets an ID from SHA-256 of the service and normalized text.
The same message has the same ID in both conditions. All base fields are identical in the pair.
The packets contain relative time bounds. They contain no dataset source path, absolute event timestamp, fault type, or answer label as metadata.

## Static condition

Match all original raw variants of each selected message with `ServiceTrieMatcher`.
Do this before values are replaced. Take the union of matching physical CALL IDs.
Use `trie.json` for method names and raw templates. Use the same method's FLOW nodes for code and line context.
Deduplicate sites by CALL ID, owner method ID, and semantic node ID.
Keep CALL candidates even when their semantic unit is absent from FLOW, with an explicit limit.

Show at most five sites per message. Give total and shown counts and a truncation flag.
For each site, show at most one predecessor and one successor in the same method.
If a side has several neighbors, choose the first node ID in text order. These units are local static neighbors, not an observed path.
Limit each code unit to 600 characters. Include its full character count and a truncation flag.
Do not add an algorithm's ranking, a root-cause recommendation, or a score to either packet.

Both conditions state that source and runtime versions have not been shown to match and that request IDs are absent.
The code condition also states that a match does not prove a branch, path, or root cause.

## Agent execution

Use the exact `agent_prompt.md` bytes for every trial. The generated manifest records their SHA-256.
Use the same model, reasoning settings, and output budget for both conditions.
Start a fresh context for every packet. An agent must not read another case or the paired condition.
Do not give it this repository, the source dataset, labels, or prior experiment results.
Give it only the fixed prompt and its assigned packet. The run coordinator must record trial order and status.
Choose case IDs and trial order before reading answers. Keep failed or incomplete trials in the evaluation denominator.
Do not select examples because one condition performed better.

## Evaluation

Reveal answers only after responses are saved. Validate the JSON schema, candidate names, unique ranks, and cited evidence IDs.
Report service AC@1, AC@3, and MRR on incident windows. Report incident detection, abstention, and false alarms separately.
Report unsupported claims and citation validity separately from service ranking.
An agent can rank the correct service for the wrong stated reason; that does not validate its explanation.

Use the same cases for paired comparisons. Multiple trials from one incident are repeated measurements, not new independent incidents.
Report both the number of cases and the number of distinct underlying incidents when available after unblinding.
Any interval or significance claim must use the incident as the sampling unit.

Record bytes and SHA-256 for each packet. Record input CSV hashes and static artifact hashes in the manifest.
Packet size is an input-cost measure. It is not an exact token or model billing measure.
This generator prepares inputs. It does not launch agents or claim a ranking result.
