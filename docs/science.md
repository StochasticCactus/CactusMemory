# Finding scientific papers and the right page

This benchmark tests whether a search finds a particular paper and opens a useful page. All 18 PDFs are real English-language arXiv papers. Each has two questions and one short search, paired in Brazilian Portuguese and English. Some short searches omit accents. The 108 queries include closely related work on ion hydration, membrane physics, free energies, sampling and simulation uncertainty.

## Baseline on CactusMemory 0.2.2

On [f213c54](https://github.com/StochasticCactus/CactusMemory/commit/f213c549621d8790f8ec75865f641306013dad9d) the app extracted 962 passages across 301 pages. The run used Debian 13 x86-64, Python 3.12.16, pypdf 6.21.4 and the pinned multilingual E5 small model with ONNX Runtime 1.24.4 on CPU. The locked environment lacks optional fontTools support. Some embedded fonts triggered a pypdf warning. Every labeled page yielded searchable text, though equations and special symbols can still decode imperfectly.

Each row covers 54 queries against the same English papers.

| Query language | Search | Paper@1 | Paper@5 | Page@5 | MRR@5 |
| --- | --- | ---: | ---: | ---: | ---: |
| Portuguese | Keyword | 13 | 27 | 9 | 0.3398 |
| Portuguese | Semantic | 33 | 48 | 35 | 0.7315 |
| Portuguese | Hybrid | 28 | 50 | 29 | 0.6719 |
| English | Keyword | 49 | 54 | 39 | 0.9506 |
| English | Semantic | 51 | 54 | 41 | 0.9722 |
| English | Hybrid | 51 | 54 | 38 | 0.9691 |

For the Portuguese searches, adding keyword matches brought two more target papers into the first five but reduced first-place hits by five. For example, the short search about asymmetric solvation and the water quadrupole put [the target paper](https://arxiv.org/abs/2103.12389v2) first with semantic retrieval and second after fusion. For the question about how shifting the molecular origin affects the Bethe potential, both approaches found [the paper](https://arxiv.org/abs/1702.05203v2) first. The displayed citation changed from page 24 to page 25, outside the labeled pages.

### By target split

Each cell gives Paper@1, Paper@5 and Page@5 in that order, out of 27 queries.

| Split | Language | Keyword | Semantic | Hybrid |
| --- | --- | --- | --- | --- |
| Development | Portuguese | 8 / 17 / 7 | 17 / 25 / 20 | 14 / 27 / 16 |
| Development | English | 25 / 27 / 19 | 26 / 27 / 17 | 27 / 27 / 16 |
| Test | Portuguese | 5 / 10 / 2 | 16 / 23 / 15 | 14 / 23 / 13 |
| Test | English | 24 / 27 / 20 | 25 / 27 / 24 | 24 / 27 / 22 |

## Reproduce the run

From the repository root, download the public corpus once. The [manifest](../scripts/science.json) lists arXiv IDs, versions, SHA-256 hashes, searches and acceptable physical PDF pages. The PDFs stay under the ignored `build/science` directory.

```sh
uv sync --locked
uv run --locked python -m scripts.science --fetch
```

The downloader requests one paper at a time. It can retry against the unversioned arXiv URL and always verifies the pinned bytes. Rerun the same command after an interruption. If an existing file fails verification, check its version and move it out of the cache before retrying. Use `--cache DIR` consistently to change the location.

Set `CACTUS_TEST_MODEL` to the verified E5 folder containing `tokenizer.json` and `onnx/model.onnx`. To install a separate copy as in CI, run this once with network access.

```sh
uv run --locked python -c 'from pathlib import Path; from cactusmemory.meaning import install; install(Path("build-model"), None, lambda: False, print)'
export CACTUS_TEST_MODEL="$PWD/build-model"
```

After setup, run the benchmark offline. Use `--keyword-only` to skip the model entirely.

```sh
uv run --locked --offline python -m scripts.science --split all --output build/results.json
```

Every run indexes only verified PDF copies in a temporary profile. It leaves the desktop index untouched. Each JSON row identifies a paper, one-based case number, language, mode and split. The `top` list holds the first five distinct files and their displayed pages. A null rank means the target missed the top five. Cases 1 and 2 are full questions. Case 3 is the short version of one of those topics.

## How to compare a change

Use the default `--split dev` to tune a change. Reserve `--split test` for checking the decision. Each split has nine target papers and 27 searches per language. All papers compete in every run. Both languages and all paraphrases of a paper stay together. Hold the suite hash constant between runs and compare the same cases. These are public development and evaluation sets, so repeated tuning on the test scores weakens their value.

- **Keyword** calls the application's search without a model.
- **Semantic** takes the model's nearest passages after the production cutoffs, keeping the first page for each paper. This diagnostic isolates the model's contribution.
- **Hybrid** runs the application's combined search and uses the page shown on each result row.

**Paper@1** and **Paper@5** count searches that put the target first or in the first five. **Page@5** also requires the displayed page of that target to be among the labeled pages. An answer hidden behind the additional matches button receives no page credit. **MRR@5** averages reciprocal paper ranks, with zero for misses. Higher is better.

These are known-paper searches. Another relevant paper or an unlabeled page may still be useful. The page labels were selected by reading the PDFs. They do not assess the exact highlighted sentence. Paired queries and variants share topics, so the counts do not represent independent samples. This small collection cannot predict performance on a personal library or measure false positives for unanswerable queries.
