# Release candidate verification

For Portuguese and English searches against real scientific PDFs, see the [scientific retrieval benchmark](science.md). It scores both the paper and the displayed page.

## Measured on Linux x86-64

Debian 13, AMD EPYC 9V74 virtual CPU, about 9.7 GiB visible RAM, Python 3.12.16, Qt 6.10.3 and ONNX Runtime 1.24.4, CPU provider with two intra-op threads. The environment had no physical display. Timing excludes user typing and UI debounce.

| 100,000 synthetic passages | Build time | Peak resident memory | SQLite size | Warm median | Warm p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FTS5 | 2.70 s | 28.8 MiB | 31.34 MiB | 8.73 ms | 9.44 ms |
| FTS5 + real E5 | 550.68 s total | 1,163.4 MiB | 138.04 MiB | 319.29 ms | 356.03 ms |

Run `CACTUS_TEST_MODEL=/path/to/e5 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 uv run python scripts/benchmark.py`. The benchmark inserts 1,000 simulated books of 100 short, distinct passages each. It measures retrieval and grouping after four warm-ups over 40 queries, nearest-rank p95. It excludes file parsing and the separately installed weights. Vector construction took 547.98 s including 1.76 s for verification and model initialization. Steady RSS after hybrid search was 856 MiB. The run started before the code-symbol refinement, which concerns code passages. The corpus contains no source code. Longer passages and different machines will change the cost. Batched exact vector search met the latency target on this workload.

### Relevance

`CACTUS_TEST_MODEL=/path/to/e5 QT_QPA_PLATFORM=offscreen uv run pytest -s tests/test_relevance.py` uses 16 hand-written documents and 12 labeled queries. The development set helped tune weighting. It cannot establish expected accuracy on another library. The test blocks Python socket connections and DNS during inference and retrieval. This is not a system-wide network trace.

| Query | Keyword rank within five | Hybrid rank within five |
| --- | ---: | ---: |
| area under a curve | — | 2 |
| área sob a curva | — | 3 |
| Where did I implement numerical integration? | 1 | 1 |
| integrate_simpson | 1 | 1 |
| entropy | 1 | 1 |
| por que a luz muda de direção | — | 5 |
| time for radioactive material to halve | — | 2 |
| movimento aleatório de partículas | — | 4 |
| why do planets orbit | 1 | 1 |
| measure of central tendency resistant to outliers | 1 | 1 |
| troca de calor entre dois objetos | — | 3 |
| eigenvectors | — | 1 |
| Top-five hits | 5/12 | 12/12 |

The original hybrid run missed both curve queries. Averaging source embeddings with an embedding of the split symbol and module name helped on these examples. Common-word filtering also reduced the keyword-only score from 6 to 5. The Simpson fixture contains a short numerical integration docstring and no curve query text. Mock vectors test incremental behavior separately.

### Desktop process

Run `QT_QPA_PLATFORM=offscreen uv run python scripts/resources.py`. The Qt process indexed 1,500 Markdown files with 15,000 passages in keyword mode. CPU percentage is relative to one logical core. Active memory is peak RSS sampled during each phase. Hidden samples use the event loop without a polling sampler.

| Phase | Process CPU | RSS |
| --- | ---: | ---: |
| Indexing, 0.96 s | 105.4% | 77.6 MiB |
| Four UI searches, 0.21–0.24 s each | 38.4–54.5% | 87.0–103.9 MiB |
| Hidden, While open | 0.0% | 102.4 MiB |
| Hidden, In background | 0.0% | 102.0 MiB |

Each hidden interval lasted ten seconds after a one-second settle. Neither triggered a reconciliation. This does not measure all-night idle or idle with a loaded model. A 30-second timer checks for wake and two-minute model inactivity. Active collections have a 30-minute reconciliation fallback for missed file events.

## Platform evidence

[GitHub Actions run 50709656069](https://github.com/StochasticCactus/CactusMemory/actions/runs/50709656069) built and smoke-tested Linux x86-64 and macOS arm64 packages from commit 6502ede. The Ubuntu Xvfb check also passed. The overall jobs failed on the final artifact upload due to the Actions storage quota. PR validation and manual artifact retention are now separate. Neither package ships weights. PyInstaller used its default local macOS signing behavior without a Developer ID or notarization.

## Reproduce the desktop checks

- Run `QT_QPA_PLATFORM=offscreen uv run python scripts/qa.py` in a disposable checkout to regenerate the six captures. They show a clean profile, real sample search and a read-only cell at widths 490 and 732. They contain synthetic temporary paths. Inspect window anchoring, clipping and focus at both widths.
- Run `uv run python scripts/build.py` with the model variable set, then start the packaged executable from a new OS profile. The scripted smoke uses a temporary profile, indexes text and PDF fixtures, populates a result, renders a PDF page and checks real E5 output dimensions. A missing optional TIFF plugin dependency was reported by PyInstaller on this machine. TIFF is outside the supported formats.
- On Linux with Xvfb, xdotool and xmessage, run `xvfb-run -a env QT_QPA_PLATFORM=xcb uv run python scripts/check_x11.py` on a disposable display. The check uses another process, rebinds the key, exercises a conflict and releases it. The local sandbox denied Unix sockets, so this check requires a different host.
- On real X11, Wayland and macOS desktops register a free modified key, focus another app, invoke it, reassign and remove it. Check a conflict, portal denial and persistence after restart. Verify a second launcher invocation activates the first window. Confirm Quit releases the key and stops all workers. Check dark mode, high contrast, increased scaling, reduced transparency, multiple displays and previous-app focus.
- With a temporary folder, edit while hidden in both modes and inspect the index before reopening. Repeat through suspend and reconnection of a drive. Automated tests cover hidden edits, interruption, simulated missing mounts and shortcut failure. They do not substitute for a physical drive or real desktop session.

## Phase 1 verification for 0.1.2

Run `QT_QPA_PLATFORM=offscreen CACTUS_TEST_MODEL=/path/to/e5 uv run --locked pytest -qs`. The real-model test reports scores on synthetic queries only. With the pinned E5 revision, the five unrelated topics had best cosine similarities of 0.7662–0.8150. The curve examples scored 0.8294 and 0.8330 for the intended document. Require a top score of 0.818 before using semantic candidates, then keep scores of at least 0.800 and within 0.06 of the best. Lexical and path results remain available independently. Hybrid retrieval kept 12/12 top-five hits on the small development set and rejected all five unrelated topics. These examples informed the cutoff. Different collections can produce false positives or lose weaker matches.

The performance table above predates these changes. Filename lookup scans the file list. Quoted phrases stream indexed chunks in order with a bounded carry across adjacent chunks in the same page or notebook cell. This prioritizes finding split phrases and can take longer than ordinary FTS queries. The reader loads PDFs and extracts text off the GUI thread. Context is limited to 200 surrounding lines per side and up to 2,000 source characters per displayed line.

The Linux package job checks HTTPS offscreen, then starts Weston with its headless backend inside Fedora. The second packaged smoke test explicitly requires Qt Wayland and the portal adapter, opens a temporary profile, indexes a PDF and text, displays search results and renders a PDF page. The session uses a private D-Bus and does not test an interactive GNOME portal grant. For that, follow the real-desktop checklist above, including denial, rebinding, focus and restart.

For a local reader stress check on Fedora 45 with offscreen Qt 6.12.1 and Python 3.15, a synthetic text file contained a million filler lines and a final target. With the file already cached, a 10 ms GUI timer could stall for roughly 320 ms during a worker scan. Yielding for 1 ms every 8,192 lines reduced the longest observed gap to about 21 ms in a repeat run. The reader selected the target line and showed 200 preceding lines. This isolated reader check used a stand-in for the unused exclusion dependency and is separate from the locked Python 3.12 CI tests. Timings are illustrative, not guarantees.

## Phase 2 observations

On Debian x86-64, AMD EPYC 9V74 virtual CPU, Python 3.12.16, `uv run --locked python scripts/benchmark.py` built 100,000 synthetic keyword passages in 3.25 seconds. The SQLite index used 31.34 MiB. Peak RSS was 34.2 MiB. The 40 warm queries measured 8.68 ms median and 9.05 ms p95. This rerun covered keyword retrieval only.

With verified E5, the original 12 queries retained 5/12 keyword and 12/12 hybrid top-five hits. The separate lab fixture in tests/test_relevance.py contains 12 files, 14 labeled searches and three empty-result checks. Keyword and hybrid both ranked all 14 targets first. Most lab cases test exact terms and filtering, so they measure query behavior on this fixture and cannot predict accuracy for new semantic queries.

A second synthetic stress test used 1,000 source files with 100 passages each, all containing the same search term. A path filter selected ten files. A row-ID-driven SQLite plan repeated the ranked FTS query and exceeded two seconds. Keeping the scope as a membership check on a single ranked scan reduced median time for `path:lab lang:python entropy` to 87 ms over three warm searches on the same Debian host. The regression test in tests/test_filters.py bounds SQLite work on a smaller corpus.

## Search responsiveness in 0.2.2

Run `QT_QPA_PLATFORM=offscreen TOKENIZERS_PARALLELISM=false CACTUS_TEST_MODEL=$PWD/build-model uv run --locked python scripts/responsiveness.py` from the project directory. This uses 10,000 synthetic paths with accented directories, ten short passages per file, and a real E5 query encoder. Passage vectors are zero-filled to exercise scanning and grouping without a long embedding build. For retrieval accuracy, run tests/test_relevance.py separately.

| Elapsed milliseconds from a programmatic field edit | 0.2.1 | 0.2.2 |
| --- | ---: | ---: |
| Keyword-only results | 333 | 156 |
| First matches with a cold model | 2,324 | 144 |
| Cold model, complete ranking | 2,324 | 2,288 |
| First matches on two warm queries | 592–615 | 147–176 |
| Warm complete rankings | 592–615 | 432–461 |
| Largest gap between 5 ms Qt timer callbacks during cold query | 848 | 17 |

These are individual offscreen observations on Debian Linux x86-64 with Python 3.12 and Qt 6.10.3. Timing includes the desktop search delay and result delivery. The timer detects event-loop stalls. It does not measure physical keyboard or compositor latency. A separate exercise changed the query ten times while the verified model indexed 320 unique text documents. All 320 vectors were stored and the largest observed timer gap was 35 ms. Real document sizes, hardware, indexing activity and the distribution of semantic matches can change these results.

The first E5 search still pays for model verification and loading. A search with no lexical matches can therefore take longer to show its first hit. The packed-vector cache is limited to 80 MiB for one unfiltered library. This excludes runtime memory and the E5 model.

## Multiword search ranking

Compared with main at `f213c54` on the [scientific benchmark](https://github.com/StochasticCactus/CactusMemory/blob/dd124584d22e5722b1d772def4103bf12bc745eb/docs/science.md). Both runs used the same 18 English PDFs, 962 passages and verified multilingual E5 small revision. The new run reused matching passage vectors. Keyword and standalone semantic results matched the baseline for every query.

The ranking uses the larger of the keyword and semantic passage scores. At zero-based rank `i`, the keyword contribution is `0.5 / (1 + i / 10)`. Semantic candidates receive `1 / (1 + i / 10)` plus up to 0.4 for the fraction of distinct content terms present in the passage. The best semantic passage per source gets half the semantic score of the next distinct passage. The cap keeps repeated matches from adding votes indefinitely. We selected the weights using the development queries. The test papers were held out of that selection.

Each row counts 27 searches. The left number is the previous hybrid result and the right number is the revised result. A page hit requires a labeled page on the target paper's visible row in the first five.

| Split | Query language | Paper first | Paper in first five | Page hit |
| --- | --- | ---: | ---: | ---: |
| Development | Portuguese | 14 → 21 | 27 → 27 | 16 → 21 |
| Development | English | 27 → 27 | 27 → 27 | 16 → 17 |
| Test | Portuguese | 14 → 18 | 23 → 23 | 13 → 15 |
| Test | English | 24 → 27 | 27 → 27 | 22 → 24 |

Across the 108 searches, 14 gained a first-place hit and none lost one. Fifteen gained a labeled page and five lost one. Four Portuguese queries still missed the target paper in the first five. Variants of the same questions share targets. These results measure this small collection only.

To reproduce with the benchmark files from the linked revision, follow its setup instructions and run `uv run --locked python -m scripts.science --split all --output build/results.json` with `CACTUS_TEST_MODEL` set. Compare rows by paper ID, case number, language and mode.
