# newbench: other public benchmarks for testing graph methods

Datasets (public, pinned by commit in `.github/workflows/lab-newbench.yml`):
- Nezha (FSE 2023), Online Boutique (56 faults) and Train Ticket (45 faults): logs with trace ids, spans, per-pod
  metrics at one-minute resolution; labels at pod level and, for code faults, a log-statement region.
- PetShop (CLeaR 2024): 68 injected issues, metrics only, 44 components, a given dependency graph.

Pipeline: `prepare.py` (dataset to case windows plus a separate `labels.json`), `rankers.py` (label-free evidence
channels, fusion, graph methods and controls), `finegrain.py` (log-statement ranking), `run.py` (scoring, strata,
mask study), `petshop.py`. Rankers never open labels; `run.py` passes labels only to the scoring step and, for the
mask study, to choose which service to hide.

Run: push a change to `RUN`. Results are uploaded as workflow artifacts.
