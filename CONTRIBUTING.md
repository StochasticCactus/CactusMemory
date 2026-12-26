# Contributing to CactusMemory

Start from the current main branch and use a focused development branch. Describe the user-visible change, the original behavior and a reproducible test. Keep commits small enough to review.

## Python 3.12 setup

From the repository root on Linux x86-64 or Apple silicon macOS, activate a Python 3.12 environment. If you use Conda, you can create one with

```sh
conda create -n cactusmemory-dev python=3.12 pip
conda activate cactusmemory-dev
```

Alternatively, use `python3.12 -m venv .venv` followed by `source .venv/bin/activate`.

Install the project in editable mode with the development tools. Changes to the Python sources take effect the next time you run the app.

```sh
python -m pip install -e ".[dev]"
cactusmemory
```

Use **Try sample library** for manual checks. The app can reuse an existing local profile. Run automated tests with synthetic fixtures.

## Local checks

```sh
ruff check .
ruff format --check .
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

Set `CACTUS_TEST_MODEL` to a verified local E5 folder to include both real inference tests. Run `python scripts/benchmark.py` for the 100,000-passage workload. Review the [verification checklist](docs/verification.md) when changing desktop integration. Build on each target OS with `python scripts/build.py`.

## Reproduce the desktop build

For release work, start with a fresh Python 3.12 environment. Use the following commands in place of the editable installation above. The first command checks wheel hashes. The second checks that the pinned packages satisfy the project's declared dependencies without fetching other packages.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements-dev.txt
python -m pip install --no-index --no-build-isolation -e ".[dev]"
python -m pip check
```

Keep runtime requirements in `pyproject.toml` and development tools in its `dev` extra. When changing dependencies, update [the desktop pins](requirements-dev.txt) for both supported platforms, including transitive dependencies. Verify the hashes against the release files on PyPI. Use `python -m pip hash path/to/package.whl` to check a downloaded wheel. Keep platform markers on platform-specific packages and rerun the clean installation on Linux and macOS.

## Design constraints

- Use synthetic fixtures and temporary profiles. Keep user documents, paths, models and generated bundles out of Git.
- Index only selected folders. Keep originals read-only and never execute indexed content.
- Keep crawling, inference and source loading off the Qt main thread. Use one SQLite connection per worker job and honor cancellation.
- Preserve citations and provide a regression test for ranking, coordinate or deletion changes.
- Update the guide and handoff for user-facing changes. Distinguish simulated, headless and physical desktop tests.

For bugs, include the app version, OS, desktop session and minimal synthetic reproduction. For sensitive issues, follow [SECURITY.md](SECURITY.md).
