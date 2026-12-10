# Secondary Drain3 control

Status: post-hoc ablation, specified after the primary text/code comparison.
This is not a new preregistered primary result. No Drain score has been read when this protocol is committed.

## Question

Does grouping messages with a learned log parser recover the gain attributed to static CPG grouping?
This control tests the value of static grouping against a stronger logs-only alternative.
It does not use static CALL matches, flow paths, agent answers, or fault labels.

## Fixed implementation

Use the PyPI release `drain3==0.9.11`. Its official tag is
[logpai/Drain3 v0.9.11](https://github.com/logpai/Drain3/tree/78d3cae4bcac329c4e4f275d416562e10c5c446e).
The source for the default configuration is
[template_miner_config.py](https://github.com/logpai/Drain3/blob/78d3cae4bcac329c4e4f275d416562e10c5c446e/drain3/template_miner_config.py).
The frozen match API is defined in
[template_miner.py](https://github.com/logpai/Drain3/blob/78d3cae4bcac329c4e4f275d416562e10c5c446e/drain3/template_miner.py).

Construct `TemplateMiner(config=TemplateMinerConfig())`. Do not load a local INI file or a persisted model.
The checked defaults are: similarity threshold 0.4, depth 4, maximum children 100, unlimited clusters,
no extra delimiters, no masking rules, numeric-token parameterization enabled, mask delimiters `<` and `>`.
Profiling is disabled. Parameter extraction cache capacity is 3000. No parameter search is allowed.

For every service in every evaluation or calibration window, create a new model.
Normalize messages with the unchanged `src.online.service_ranking.normalize_message` function.
Train on the before interval `[-120,0)` only, in CSV row order.
After training, freeze the model and call `match` for both intervals.
Use the release's default `full_search_strategy="never"`. This uses a tree search and can have false-negative matches.
Do not call `add_log_message` for any after-window event.
Assert that cluster IDs, templates, and training sizes do not change during matching.

A match produces a learned-cluster bucket. An unmatched event retains its normalized text bucket.
This fallback is used on both sides. No unmatched event is dropped.
Models are not shared across services, evaluation cases, or calibration cases.

## Fixed scores and calibration

`drain_jsd` is the same Jensen-Shannon divergence used by the primary ranker, applied to the learned buckets.
`drain_change = drain_jsd + volume_change`, with the primary volume rule unchanged.
An empty side has undefined distribution and JSD 0; the volume component remains separate.
Ties, candidate services, and calibration use the existing primary helpers unchanged.
These scores are neither CALL matches nor root-cause probabilities.

Run all 60 RE3 evaluation windows and 30 calibration windows.
Also run the already prepared 180 RE2 evaluation windows and 90 calibration windows if runtime permits.
Use separate pre-injection calibration windows and the existing empirical tail fraction with alpha 0.05.
Keep failed windows in the output with an explicit status. Do not select cases based on results.

## Evidence and interpretation

Save raw service rankings, window hashes, per-service learned templates, before/after bucket counts,
cluster-state hashes, configuration, package versions, installed module hashes, wall time, CPU time, and peak RSS.
Compute predictions before any answer file is opened. Label-based evaluation is a separate step.
Report these results as a secondary control. Do not alter the primary scoring formula or tune parameters after seeing the result.

The CPG groups known source messages without a healthy training window. Drain learns from the supplied healthy window.
This difference is part of the comparison. A result on these datasets does not establish a general winner.
