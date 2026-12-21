# Working on CactusMemory

Build a private Linux and macOS desktop search tool for scientific libraries. The product returns cited passages with read-only navigation. Keep history opt-in work for the next milestone. Preserve existing changes and check the remote and branch first.

## Boundaries

- The Qt main thread owns widgets. Use bounded workers, cancellation and one SQLite connection per job. Never run inference or crawl folders on the UI thread.
- Extraction preserves original source and physical coordinates. Storage owns incremental reconciliation and FTS. Ranking owns lexical and vector retrieval. The reader rechecks source identity before display. Desktop adapters manage registration and single-instance activation.
- Index explicitly chosen roots only. Never evaluate indexed material, follow symlinks, modify originals, log queries or transmit user data. Only an explicit install may download the pinned public model.
- Use Python 3.12, pathlib, parameterized SQL, small functions and plain-text Qt controls for untrusted strings. Format with Ruff. Prefer tests with temporary synthetic fixtures. Keep generated bundles and model weights out of Git.

## Development

- `uv sync --locked` and `uv run cactusmemory` for development.
- `QT_QPA_PLATFORM=offscreen uv run pytest` for headless tests. Set `CACTUS_TEST_MODEL` to a verified local E5 directory for real inference.
- `uv run ruff check .` and `uv run ruff format --check .` before committing.
- `uv run python scripts/build.py` on each target OS. See README for smoke tests.
- Keep ROADMAP.md and PROGRESS.md current. Record actual platforms, commands, measurements and unverified behavior. Never infer desktop integration from a mock or a headless test.
