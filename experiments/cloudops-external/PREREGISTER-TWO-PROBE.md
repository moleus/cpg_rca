# Two observations from Cloud-OpsBench

Frozen before evaluating these policies on all 302 cases on 2026-12-01 at 01:53 MSK. The earlier one-probe audit identified the deployment-without-replicas gap, so the fixed pods/endpoints comparison is a retrospective reference. The rules below use no root service, fault label, admissible tool list, or unobserved follow-up response while deciding.

Population: all 98 Boutique code-defect cases and all 204 Train Ticket cases in pinned Cloud-OpsBench revision ec1d4f38b952a4dcb057af094290b4d35128c100. Each policy starts with only the case namespace and makes at most two read-only simulated observations from the published tool cache. GetAlerts consumes one observation. Missing or empty tool responses also consume an observation. Neither cached first responses not selected by the policy nor third queries are shown to it.

## Baselines

- Fixed Pods → Endpoints.
- Fixed Endpoints → Pods.
- Fixed Alerts → Pods. Empty/missing alerts still cost one query.

## Policies

- Pods → adaptive. Read the broad pod-table response. Rank non-healthy rows lexicographically by (restarts > 0, not ready, restarts), where not ready means state other than Running or Ready numerator less than denominator. If a single highest-ranked pod can be mapped to a service name, read its error-log summary. If no single pod qualifies, read endpoints. The service is inferred by removing a standard deployment pod suffix or a numeric StatefulSet suffix. A missing, non-table or unusable first response goes to endpoints. No runtime-dependent selection uses case labels.
- Alerts → adaptive. Read the published GetAlerts response. Any 4xx Client Error selects endpoints. Otherwise any 5xx Server Error with a named target selects the error-log summary of the highest-occurrence alert target. The remaining cases, including empty/missing responses, select the broad pod table.
- Pods → train-only stump. Use four fixed Boolean features of the actual first table: missing/unparseable, unique pod candidate, any row with restarts, several qualifying pods. On training cases only, select the highest-gain second action (endpoints, deployments, error logs of the unique pod candidate, or stop) either globally or with one binary split. Compare systems in both directions and hold out each of the four Train Ticket fault classes. Optimize verified new non-Alert milestones at observation two under the published rubric. Require at least 5 training cases on both sides of any split and prefer a fixed policy on ties.
- Pods → adaptive with first result hidden. This controlled ablation replaces the actual first response by an unavailable value. Otherwise use the same rule, and count the failed first observation in the budget.

## Outcomes

A tool call establishes a milestone only if its name and arguments are admitted, the cache contains an informative nonempty response and it matches all literal/regex/JSON evidence predicates specified for that use. The precedence graph is evaluated in observation order. An empty alert list can establish an unqualified alert milestone, but an absent tool response cannot establish anything. Score exact family and argument alignment separately only if auditing failure mechanisms.

Report first and second new milestone tallies, cases with at least one verified non-Alert milestone after the two observations, total non-Alert milestones, unsupported evidence predicate cases, selected second action counts, and missing first-response fallback outcomes. These measure evidence acquisition against the retrospective rubric, without equating a found clue with fault localization or successful recovery.
