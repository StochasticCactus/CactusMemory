# Contributing to CactusMemory

Start from the current main branch and use a focused development branch. Describe the user-visible change, the original behavior and a reproducible test. Keep commits small enough to review.

## Local checks

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
QT_QPA_PLATFORM=offscreen uv run --locked pytest -q
```

Set `CACTUS_TEST_MODEL` to a local verified E5 folder to include both real inference tests. Use `uv run --locked python scripts/benchmark.py` for the synthetic 100,000-passage workload. Review the [verification checklist](docs/verification.md) when changing desktop integration. Build on each target OS with `uv run --locked python scripts/build.py`.

## Design constraints

- Use synthetic fixtures and temporary profiles. Keep user documents, paths, models and generated bundles out of Git.
- Index only selected folders. Keep originals read-only and never execute indexed content.
- Keep crawling, inference and source loading off the Qt main thread. Use one SQLite connection per worker job and honor cancellation.
- Preserve citations and provide a regression test for ranking, coordinate or deletion changes.
- Update the guide and handoff for user-facing changes. Distinguish simulated, headless and physical desktop tests.

For bugs, include the app version, OS, desktop session and minimal synthetic reproduction. For sensitive issues, follow [SECURITY.md](SECURITY.md).
