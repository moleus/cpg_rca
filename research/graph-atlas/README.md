# RCA graph atlas — 2026-12-19

**Publication status: partial.** This branch currently contains the archive manifest and reproduction instructions only. The actual archives still need to be uploaded; a clone alone is not sufficient.

## Original research archives

| Archive | SHA-256 |
|---|---|
| `rca-graph-atlas-lab.zip` | `13728b5290bdd76de32c32e5f2436ae20690e94d1a00b1a0aef474a8165a773f` |
| `rca-1482-lab.zip` | `d7d94e20ce395055a528d9df5c28c69b02ddda679e448c994466187e82de0e2c` |
| `rca-log-order-lab.zip` | `c7e9d0bfc12a93a4631ba8f98a8503d41a59fcef83f1f12310eeb27b31db7944` |

The main archive contains 353 entries, including source scripts, case catalog, derived features, labels, negative controls, results, README, NOTICE, and SHA256SUMS. It covers 1,482 previously evaluated fixes and 1,018 newly analyzed fixes. The original source snapshots and raw logs are not included. See the archive NOTICE for attribution and CC BY 4.0 data terms. Review data for sensitive content before public upload.

## Reproduction (after obtaining the archives)

Extract the main archive into a separate directory. Run `python3 -B verify.py` for saved-result verification. For full recalculation of derived features and rankings, use Python 3.12, Linux, g++ C++17, `python3 -m pip install -r requirements.txt` and `bash rebuild.sh` in a separate extracted copy. See the archive README for reconstructing static features from upstream Git repositories.

## Scientific limitations

Patch localization is not proof of root cause. The graph did not show robust general superiority. Exploratory subgroup selection is not independent confirmation. Keep negative results and project-held-out tests. Do not treat archive publication as a new experimental result.

Sources: https://doi.org/10.5281/zenodo.24217071 ; https://doi.org/10.5281/zenodo.15719919 ; https://doi.org/10.5281/zenodo.17569722 .
