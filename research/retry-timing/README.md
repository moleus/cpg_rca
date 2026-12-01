# Reproduce RetryService from Python source

The original exporter identifies itself as Joern 4.0.478 in the META_DATA node of the saved graph. These jobs build fresh graphs from the same Python source with two Joern versions and both file and directory inputs. Each job runs the same artifact extractor and all 86 labeled executions from upstream a8b8ab1e.

| Joern | Input | Accepted valid train | Accepted valid test | Incorrectly accepted invalid | Balanced accuracy |
| --- | --- | --- | --- | --- | --- |
| 4.0.478 | file or directory | 40/40 | 40/40 | 1/6 | 0.916667 |
| 4.0.696 | file or directory | 0/40 | 20/40 | 1/6 | 0.541667 |

In the newer graph pipeline, the first divergent valid sequence stops at the third message, operation succeeded at retry_service.py line 92. The resulting FSM has no matching event. Exactly 26 decisions agree with the old model and 25 decisions match ground truth. These are separate comparisons. The older exporter reproduces 86/86 original decisions using either input mode.

Use the workflow **Freeze Joern version and file vs directory to verify RetryService acceptance** to run all four cells and download models, metadata and per-execution outcomes. The timing workflow separately measures training PRINS, building from a saved DOT, and building a new CPG.

[Four-cell experiment](https://github.com/moleus/cpg_rca/actions/runs/46627783716) · [End-to-end stage timing](https://github.com/moleus/cpg_rca/actions/runs/46626857699)
