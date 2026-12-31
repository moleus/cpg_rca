# R1 · Prospective simulation plan

Written before generating any R1 sample. The only data source is a new simulation.
The previously published L index (b31217665a013732d96faeb7987e9d8cbe2d4283)
and I feasibility report inform the question only. No reuse, reconstruction,
fitting or scoring of earlier cases. This is a mechanism test, not a replication
on historical defects. See [protocol.json](protocol.json) for all primary settings
and [gate.py](gate.py) for the observation interface and fixed rule.

## Question and decision

Does choosing one-hop graph expansion on observable evidence protect existing
text hits and improve top-10 utility? Use an available index, exactly one
resolved anchor, reported set confidence >= 0.80, and either an unresolved
additional symbol or a tie for the highest text score. Otherwise keep text.
The confidence threshold is a design choice allowing nominal extraction error
of at most 1 in 5. It is not a probability that the defect is in the set.
Run 0.60 and 0.95 only as named sensitivity checks. No fitting of weights,
threshold search, post-test choice of a gate or alternative endpoint.

Split before generation by project family (half-open intervals in JSON).
Each family contains two related projects, each with 40 distinct queries.
Train characterizes the nominal confidence proxy and text ambiguity.
Dev checks counting, fallback and point estimates on fresh families.
Neither split updates the rule. Run only the reference world on train and dev.
Test all five specified worlds with common random numbers on 64 unseen families.
Do not pool dependent worlds. Record each split separately, including failures.
Exclude missing report first, then unavailable snapshot. All remaining cases
have a simulated causal method in the snapshot. Include missing anchors,
unavailable indexes, all text misses and all graph misses. No eligibility by
label, success of joint retrieval, resolution, predicted rank or post-fix signal.

## Generative assumptions

Use disjoint local node IDs via independent random permutations of 40 candidates
per query. The observed caller is outside the production candidates. Its true
three callees form a uniform subset. Sample a latent cause uniformly inside this
set with probability route, otherwise uniformly outside it. Under null,
3/40 and no family route effect make the cause independent of the graph.
Positive is a planted dependence. In other worlds add a family offset uniform
in [-0.10, 0.10] to route. Give each family independent shared uniform offsets
to opacity (+/-0.12), unrelated token overlap (+/-0.04) and probability of
a unique anchor (+/-0.10). The shift changes both relevance and case mix.
Use the same random draws in each test world, even across conditional choices.

Each eligible report has five terms. Text score is the count of independent
matching terms. Match probabilities depend on the latent cause and opacity
for the cause and on family noise otherwise. Resolve ties by an independent
uniform permutation. Sample an unresolved extra symbol conditional on opacity.
There is no anchor with probability 0.12, a unique one with probability unique,
otherwise three. The first of three matches is correct with probability 1/3.
Confidence q is uniform over the declared levels. Correct extraction of the
three callees given the right caller has probability q. Otherwise use a random
disjoint group. A wrong caller gives an independent uniform group. Stale changes
only extraction correctness to (1-q)^2, preserving every gate observation,
text ordering and target. This is a deliberate stress test, not an estimate of
real miscalibration. The simulator may use latent state to generate observations.
Prediction must never receive the cause, latent state, patch or evaluation data.

Text uses the top ten. Graph takes the three observed neighbors in text order
then fills with unseen methods in text order, with exactly ten unique outputs.
Always-graph attempts this on every available case, including ambiguous anchors,
and must fall back to text if unavailable. Selective uses this very same expansion.
Freeze observations, decisions and paired lists before scoring. Report a random
router benchmark as the expectation under uniform selection of the same number
of available cases within each family, keeping the family budgets fixed.

## Estimands and uncertainty

Each query has one unit of value for a top-ten hit. Charge 0.02 units per
expansion (illustrative, equivalent to one hit per 50 calls, not measured
latency). Primary endpoint is mean utility difference vs always-text.
Also compare to always-graph and the budget-matched random expectation.
Include raw hits, paired gains and losses against both deterministic baselines,
coverage (expanded / eligible and expanded / available), selective miss risk
(misses / expanded), harm (lost text hits / expanded and / incumbent hits
among expanded), conditional net utility and fallback misses. Empty ratios
are undefined. Never treat abstention as a successful prediction.

Use a paired family cluster percentile bootstrap (4,000 draws of whole
families with replacement, both projects and all queries together). Recompute
pooled ratios on each draw. Use empirical inverse CDF at 2.5% and 97.5%.
Intervals quantify family sampling in this generator only. They are pointwise,
without multiplicity adjustment. Sensitivity rows are descriptive.
For evidence of transferable improvement within this simulation require
positive lower utility bounds against both deterministic baselines in reference
and shift, no negative mean utility difference vs text in stale or null, and
a positive mean vs text in the positive control. Report each failed condition.
No outcome here warrants changing production. A future real test requires new
families, dated pre-fix inputs, independent causal labels and observed costs.
