# Frozen Drain3 control

This is a secondary post-hoc control. Parameters were fixed before this control produced scores.
The primary scoring formula was not changed. See `eval/ranking/drain_protocol.md`.

`drain-evidence.tar.xz` contains the complete raw predictions, all learned model templates and bucket counts,
input hashes, package/configuration hashes, and resource records for both datasets.
It also contains the exact small wrapper used to measure a fresh child process.
`manifest.json` records archive and member hashes. No native model pickle is needed or loaded.

`re3-scores.json` and `re2-scores.json` contain the later label-based evaluation.
`paired-contrasts.json` compares the frozen scores with the earlier text/code results.
It is an exploratory comparison, not a new preregistered primary test.

## Reproduce

```bash
pip install -r eval/ranking/requirements-drain.txt
python -m eval.ranking.measure_drain_process --resources resources.json \
  --inputs /path/to/blind --calibration /path/to/calibration \
  --output predictions.json
python -m eval.ranking.score_drain_baseline \
  --predictions predictions.json --answers /path/to/answers.json --output scores.json
```

Run the prediction stage before opening the answer file. Use the same candidate universe and input windows.
The resource record includes all training, calibration, evaluation, and JSON output serialization.
It is one process per dataset. It is not a statistical speed comparison with another method.
