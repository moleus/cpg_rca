# Published method-level results on Defects4J

All numbers are copied from the papers. Top-N = number of bugs with a faulty method in the first N.

| Method (source of the number) | Bugs | Top-1 / 3 / 5 | Needs | Training | Ties |
|---|---|---|---|---|---|
| Ochiai (GRACE Table 4, p. 10 of the PDF; same in DeepFL Table 2) | 395, v1.2 | 80 / 165 / 196 | coverage of failing and passing tests | none | worst |
| FLUCCS, original (Sohn and Yoo, ISSTA 2017, Table 4, p. 6) | 210 faults, older set | 106 / 153 / 173 | spectra, code and change metrics | 10-fold over faults | worst (max) |
| FLUCCS, simplified, no age and change history (DeepFL Table 2, p. 8) | 395 | 160 / 249 / 275 | spectra, complexity | leave one bug out, inside the project | see paper |
| DeepFL (Table 2, p. 8) | 395 | 213 / 282 / 305 | spectra, mutation, complexity, text of failing tests | leave one bug out, inside the project | see paper |
| DeepFL, other projects only (text of section 5, RQ4, p. 10) | 395 | 207 / 285 / 308 | as above | cross project | see paper |
| DeepFL without mutation (GRACE Table 4) | 395 | 166 / 248 / 279 | spectra, complexity, text | inside the project | worst |
| GRACE (Table 4) | 395 | 195 / 263 / 298 | coverage of each test as a graph, code structure | leave one bug out, inside the project | worst |
| AgentFL (arXiv 2403.16362, Table III, p. 9) | 395 | 157 / 183 / 187 | language model, failing tests, their coverage, code documentation | none | ranks few methods |
| AutoFL GPT-4, 2 runs (arXiv 2308.05487, Figure 3a, p. 11, read from the figure) | 353, v1.0 (no Mockito) | about 187 / 236 / 251 | language model, failing test, error, its coverage | none | ordinal |
| AutoFL GPT-3.5, 5 runs (same figure) | 353 | about 146 / 180 / 194 | as above | none | ordinal |
| CosFL (arXiv 2411.17230, Table 2, p. 14) | 835, v2.0 and others | Top-1 / 5 / 10 only: 324 / 532 / 566 | language model, embeddings, failing tests | none | see paper |

## Where the comparison is not like for like

* Ties. We and GRACE use the worst rank. AutoFL uses the ordinal rank, which is more favourable; its Ochiai line in the
  same figure (about 122 / 192 / 218 on 353 bugs) is far above the 80 / 165 / 196 of GRACE.
* Candidates. We rank all methods of the buggy version. The papers above mostly rank methods that the failing tests
  execute. Under worst ties our number can only be lower for this reason when no execution data is used.
* Bugs. We use Defects4J 3.0.1. Seven v1.2 bugs are deprecated there (Lang 2, 18, 25, 48, Closure 63, 93, Time 21) and
  count as misses, as do bugs we could not use.
* Truth. Our faulty methods are the methods whose lines the Defects4J source patch changes. The papers can differ.
* Training. Our main number is leave one project out. Learning methods above train inside the project, on other bugs of
  the same code. Our inside-project number uses 10 folds, not leave one bug out.
* Published values differ between papers: AgentFL lists GRACE as 192 / 260 / 294 and DeepFL without mutation as
  176 / 256 / 293, GRACE's own paper gives 195 / 263 / 298 and 166 / 248 / 279.
* CosFL reports per project for larger project sets (for example 166 Closure bugs) and no Top-3, so it is not compared.
* SoapFL, the journal version of AgentFL, was not opened. Its numbers are not here.
