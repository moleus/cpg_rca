# Can an earlier change explain a failure outside the observed call chain?

This is a development experiment with known labels. Keep the 145 difficult reports from intakes 9–16 as the main comparison, the 101 archive-disjoint reports within them as a sensitivity check and intake 20 separate. Use the same candidate pools and initial orders for all 267 reports, including unmapped edits and empty history. Keep intakes 21 and 22 out of this experiment.

The [earlier activity check](project-history.md) used the number of changes, joint changes and overlap with a changed line. A new question is whether the *words* associated with earlier work in the project describe an observed symptom. For example, a message about parsing a value might resemble an older description of changing the producer of a file. There need not be a direct call between that producer and the parser. Earlier changes can also describe an unrelated problem in a busy file. Two controls measure how much that matters.

## Rules before replay

* Read only the pinned pre-fix parent's first-parent history. Compare merges to the first parent. Take stored Java paths with rename detection off. Check the tree and require complete history. No additional downloads or working trees are needed.
* Require the original four-field hash and a timezone for each creation timestamp. Use changes from 730 days to strictly more than 30 days before the report. Require both author and commit times to precede the upper cutoff. This buffer reduces contamination from incident triage. Neither time establishes a deployment. Drop subjects containing the current key and subjects matching the exclusions in [the filter](whole/changes44.py). Strip ticket identifiers before tokenization. No issue title, ordinary narrative, fix text or author identity enters the similarity score.
* Use the existing [words and bigrams](whole/body_signal.py) for the union of accepted log lines, exception headers and Java frames. Treat each earlier change subject as a document. Weight binary terms by log((1 + number of documents) / (1 + document frequency)). Compute squared cosine similarity within this vocabulary. Empty norms receive zero.
* For every Java path in each change, accumulate similarity times a decay with a one-year half-life divided by the square root of the number of Java paths touched. Use only exact path matches at the evaluated revision. Divide by the square root of the number of production methods outside observed roots in the file. Give this signal to all such methods. Keep all other methods with signal zero. Each channel is divided by its maximum with a floor of 1e-14 and rounded to units of 1e-8.
* Primary comparison is registered_archive against registered. Add the normalized signal times log(20) to −log(5 + baseline rank). Quantize to 1e-9 and use the worst position on ties. Compare with the distant baseline as a sensitivity check. Rotate similarities by half the number of changes, rounded down, keeping all paths and timestamps in place. A second control gives every change similarity one. Also measure the signal alone.
* An optimistic bound keeps all existing hits. For a missed report it grants a hit if any marked edit is in the first ten eligible methods of its own file under the corresponding baseline, counting ties pessimistically. All these methods receive the same bonus, so their within-file order cannot improve. A second bound allows *any* eligible file to receive such a bonus. Neither bound applies to evidence specific to a method. Report gains and losses against each baseline separately.

## Reproduction on a cloud worker

Use the [state replay](whole/STATE40.md) environment and its verified receipts. Copy the three Python modules ending in 44 to the same whole directory. Use a fresh results/changes44 directory under whole. LAB and W have the same meaning as in the state replay. For each of the same nine intakes run both passes independently. Preserve the Git version, graph and order checks, selection digests, anonymous score digests and raw outcome counts. Publish no raw subjects, source trees or report text.

```sh
export PYTHONHASHSEED=0 GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest whole.test_changes44
ATLAS_INTAKE="$wave" python3 -Bm whole.replay44 "$W" "$LAB"
ATLAS_INTAKE="$wave" python3 -Bm whole.replay44 "$W" "$LAB" --verify
```

For the independent table check, run `prove atlas/changes44.t`, then `perl atlas/changes44.pl > results/changes44-summary.csv` from the atlas root. This checks every edit rank against its report, the historical outcomes and the file ceilings before counting hits, paired gains and losses.
