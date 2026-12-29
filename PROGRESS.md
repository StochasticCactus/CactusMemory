# Handoff · 28 December 2026

## 0.2.3 · Linux launcher (unreleased)

The wheel includes the Linux desktop entry and icon. The first X11 or Wayland launch registers a user menu entry pointing to the installed command. Run `cactusmemory --remove-launcher` before removing an isolated environment. The standalone build retains its own installer.

On Debian 13 x86-64 with Python 3.12, `QT_QPA_PLATFORM=offscreen uv run --locked pytest -q` passed 46 tests and skipped two model tests. Ruff lint and format checks passed. Built the wheel from its source distribution with `uv build` and installed it in a clean virtual environment with a space in its path. The PDF smoke test and `pip check` passed. With an isolated user data directory and a simulated X11 platform name, the app registered a launcher that passed `desktop-file-validate`. GIO found the entry and launched the offscreen app without environment activation. Removal passed. Conda and a physical desktop were not tested locally.

## Python package

The installation guide recommends Conda or `venv` with Python 3.12. The Linux source build and menu launcher are optional. On Debian 13 x86-64, `uv sync --locked` and `uv run --locked python scripts/build.py` succeeded. The packaged PDF smoke test and archive checksum passed. Running `sh install.sh` from `dist/cactusmemory/` with a temporary home directory created the icon, desktop entry and working command link. This check did not cover a graphical desktop or Conda.

CactusMemory 0.2.2 is available on [PyPI](https://pypi.org/project/cactusmemory/). The README and installation guide use `pip install cactusmemory`. The wheel exposes `cactusmemory` and `python -m cactusmemory`. The [Python package workflow](.github/workflows/pypi.yml) builds the wheel from the source distribution and tests it outside the checkout. Publishing requires a manual run on main with a matching version and a configured PyPI publisher. See the [release steps](docs/release.md#publishing-the-python-package).

Built on Fedora x86-64 with Python 3.12 using `python -m build`. Both distributions passed `python -m twine check --strict dist/*`. In a fresh Python 3.12 environment on Debian 13 x86-64 outside the checkout, `pip install cactusmemory` installed 0.2.2 from PyPI. `pip check`, `cactusmemory --help` and `QT_QPA_PLATFORM=offscreen cactusmemory --smoke example.pdf` passed with a synthetic PDF. This check did not cover a physical desktop or macOS.

## Multiword search ranking

The refinement worker now scores term coverage on up to 100 semantic candidates and gives a limited bonus for a second distinct passage in the same file. No model, index or settings migration is required. See [measurements and limitations](docs/verification.md#multiword-search-ranking).

On Debian 13 x86-64, Ruff lint and format checks passed. With verified E5 and offscreen Qt, `uv run --locked pytest -q` passed 45 tests and `uv run --locked python scripts/build.py` passed the packaged smoke test. A physical desktop and macOS were not tested locally.

## 0.2.2 · Search responsiveness

The desktop now returns keyword results first. When typing pauses, a separate queue computes the hybrid ranking using those same candidates. One local child process handles E5 startup and inference for both indexing and queries. Turning meaning search off or leaving it idle releases the worker. Unfiltered searches can reuse up to 80 MiB of packed vector data. The engine drops it on writes, profile changes and hide. Filtered searches and larger indexes stream from SQLite.

On Debian x86-64 with offscreen Qt, 41 tests passed with the pinned E5 model. Ruff checks and the local packaged smoke test passed. See [measurements](docs/verification.md#search-responsiveness-in-022) for timing, synthetic data and limits. Still check actual desktop typing under load on Fedora. No user documents or search logs were used.

## 0.2.1 · Beta preparation

Phase 2 passed [Ubuntu and macOS CI](https://github.com/StochasticCactus/CactusMemory/actions/runs/51869667163), including Fedora headless Wayland. Phase 3 adds versioned archives, SHA-256 checksums, a draft-only tag workflow, history screening and a repository-hosted wiki. No release tag or visibility change was made.

Debian 13 x86-64, Python 3.12.16, offscreen Qt and pinned E5 passed all 37 tests. Built with `CACTUS_TEST_MODEL=$PWD/build-model uv run --locked python scripts/build.py`, checked the sidecar with `sha256sum -c`, unpacked into a temporary directory and repeated the packaged PDF and model smoke test. PyInstaller warned about the optional TIFF plugin's missing libtiff.so.5. TIFF is outside the supported formats.

See the [release checklist](docs/release.md) for audit scope and open decisions. GPLv3 is proposed for maintainer review. The inventory records empty notice counts where wheels supply no notice files, including PySide6 and Tokenizers. Public distribution still requires a platform-specific notice and corresponding-source review. Live desktop shortcuts, native viewer handoff and draft upload remain unverified.

## 0.2.0 · Phase 2 search and reader

Based on merged Phase 1 at f467735. On Debian x86-64 with Python 3.12 and offscreen Qt, all 35 tests passed with the verified E5 model, including filtered ranking, format removal while offline, external-open identity checks and PDF navigation. Ruff lint and format checks passed. Run `CACTUS_TEST_MODEL=$PWD/build-model QT_QPA_PLATFORM=offscreen uv run --locked pytest -q` after installing the pinned model there. Native app handoff was simulated. The new document types use extracted text coordinates. See [search](docs/search.md) for limits.

## 0.1.2 · Phase 1 reliability

See [PR #3](https://github.com/StochasticCactus/CactusMemory/pull/3). Run `QT_QPA_PLATFORM=offscreen CACTUS_TEST_MODEL=/path/to/e5 uv run --locked pytest -qs` with the pinned model. CI exercises Ubuntu x86-64, macOS arm64 and a packaged Linux runtime under Fedora Wayland. A headless Weston display does not establish live GNOME portal approval, global focus or physical shortcut behavior.

Exclusion maintenance runs independently of indexing. It clears stale UI results, serializes queued cleanup and checks saved rules on startup. It deletes index rows, without claiming secure erasure. Failed cleanup blocks search until restart. Open documents load separately from search. Closing cancels pending reads and discards late completions, although an in-flight PDF load or JSON parse can finish before the worker becomes free.

## Previous handoff · 22 December 2026

PR #1 was merged. The 0.1.1 fix on `fix/meaning-download-progress` starts from main at ecbb075.

## 0.1.1 · Search by meaning installation

A Linux build could fail in SSL context creation before contacting Hugging Face. The build interpreter required a certificate rejection list next to ssl.py that PyInstaller did not automatically include. Packaging now includes that file when required. The default package smoke test constructs the verified TLS context offline. An explicit `--smoke dist/smoke.pdf --smoke-download` test uses a temporary profile and verifies real download progress, both hashes and inference. The Linux CI job also runs it in a Fedora container.

Settings pins progress and Cancel below the scrolling area, restores current progress when reopened, and offers failure messages and a retry action. On Debian x86-64, 20 tests passed including real inference, with simulated transfers for connection delay, cancellation and retry. Reproduce with `CACTUS_TEST_MODEL=/path/to/e5 QT_QPA_PLATFORM=offscreen uv run --locked pytest -q`.

## Implemented

- Qt search and source views, first-run sample, private SQLite FTS5 index, incremental refresh and folder controls. All requested working-file formats have synthetic tests.
- Optional verified multilingual E5, cached float16 passage vectors, reciprocal rank fusion, desktop lifecycle and native shortcut adapters. No automatic login startup.
- PyInstaller build, Linux launcher, Linux and macOS CI workflow, [screens](docs/screens) and [measurements](docs/verification.md).

## Verified locally

Debian 13 x86-64 with offscreen Qt. All 15 tests passed with real E5. Ruff checks passed. The extracted Linux archive started in a clean temporary profile with an empty tool search path, indexed fixtures, displayed a hit, rendered a PDF and loaded E5. The Quit button stopped the engine in a separate Qt check. The 100,000-passage benchmark met both warm latency targets.

## GitHub-hosted checks

[PR #1](https://github.com/StochasticCactus/CactusMemory/pull/1) targets main. On [run 50709656069](https://github.com/StochasticCactus/CactusMemory/actions/runs/50709656069), Ubuntu 24.04 x86-64 and macOS 15 arm64 each passed 15 tests, a PyInstaller build and packaged PDF and E5 smoke checks. X11 activation, reassignment, conflict and release passed under Xvfb. Both jobs failed only at artifact retention because Actions storage was full. A private draft release request was denied (HTTP 403). No release was created. The temporary candidate workflow has been removed.

The PR workflow still builds and smoke-tests both platforms. To retain a fresh macOS ZIP once Actions storage is available, use the Desktop packages manual dispatch on the default branch after merge. The macOS app has no Developer ID signature or notarization.

## Remaining checks and limits

- Offscreen Qt and virtual X11 do not verify Carbon activation, Wayland portal behavior, physical multi-monitor setups or real input-source conflicts. The portal denial test used a simulated adapter.
- Run the desktop checklist in docs/verification.md on macOS, X11 and Wayland before promoting the release. Verify non-US keyboard layouts, OS shortcut conflicts, focus restoration, high scaling and power transitions. The app leaves the shortcut blank because it cannot establish an unused default across desktops without registration.
- Folder exclusions use nested .gitignore files within selected roots. Global Git excludes are not imported. Current caps include 64 MiB notebook JSON, 32-line or 1,250-character passage chunks, 300 lexical and 100 semantic candidates, and 50 displayed files. The text reader shows up to 200 surrounding lines on each side. Profile memory and latency with large scientific notebooks and PDFs.
- Next runnable check is `uv sync --locked && QT_QPA_PLATFORM=offscreen uv run pytest -q`. Set CACTUS_TEST_MODEL to a local verified model folder to include the real-model test. Keep Git history separate until release one is verified.
