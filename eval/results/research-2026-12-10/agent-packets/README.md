# Frozen agent inputs, 10 December 2026

The archive contains 60 pairs of inputs and the fixed prompt and protocol. It contains no answers.
Each pair has identical log evidence. The code condition adds static candidates and local code context.

`packets.tar.xz` preserves `logs/case_NNNN.json`, `code/case_NNNN.json`, `manifest.json`, `agent_prompt.md`, and `agent_protocol.md`.
The manifest lists input hashes and output hashes. `summary.json` gives archive integrity and size checks.
These are prepared inputs. They are not agent responses or RCA accuracy results.

Regenerate from the blind dataset and static artifacts with:

```bash
python -m eval.ranking.prepare_packets \
  --blind-dir /path/to/blind \
  --artifacts /path/to/artifacts/current \
  --output-dir /path/to/packets
```

The generator reads no answer file. The protocol is in `eval/ranking/agent_protocol.md`.
The fixed prompt is in `eval/ranking/agent_prompt.md`.
The source/runtime version match is unknown. The logs supply no request IDs.
