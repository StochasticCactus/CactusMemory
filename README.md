# CactusMemory

Search scientific documents, source code and notebooks on your computer. Every result opens the original page, cell or lines. No accounts, telemetry or generated answers.

![Search for entropy in the sample library](docs/screens/search-732.png)
See the [search guide](docs/search.md) for filters, opt-in scientific formats, PDF navigation, native viewers and indexing statistics.


## Start here

- **Linux x86-64** — Extract the archive into a permanent location. Double-click the `cactusmemory` executable. To add the desktop entry and a link in `~/.local/bin`, run `sh install.sh` from the extracted directory. The bundled runtime still needs desktop libraries such as OpenGL, xkbcommon and XCB.
- **macOS 14+ on Apple silicon** — The macOS 15 CI runner built and smoke-tested CactusMemory.app. GitHub could not store the archive because Actions storage was full. There is no Developer ID signature or notarization. See [verification status](PROGRESS.md) before using a build.
- **From source** — Install uv and run `uv run --locked cactusmemory` in this checkout. Python 3.12 and dependencies are managed by uv.

Choose **Try sample library** for an isolated demonstration or **Choose folders** for your documents. In Settings, use **My library** to leave the sample. Indexing reads selected working files and stores text in a private local SQLite index. The index is unencrypted. Select only folders you want searchable. Add comma-separated Git-style exclusions such as `private/, *.draft.md` and refresh after changing a mounted volume. Applying exclusions immediately hides old results while cached entries are removed, including when paused or offline. If cleanup fails, search stays blocked until you fix the problem and restart. Forgetting a folder and clearing the index leave the originals untouched. Clearing pauses indexing until Resume.

Search for `entropy`, `termodinamica`, `integrate_simpson` or `C++`. Search by filename, stem or path, for example `wham_analysis.py`, `wham_analysis` or `scripts/wham_analysis.py`. Use double quotes for a phrase such as `"free energy barrier"`. Whitespace can span lines or passages within a page or cell. Quoted searches skip semantic results. The labels **Path**, **Keyword** and **Meaning** explain why a result appeared. Arrows select, Enter opens, and Escape returns, clears or dismisses. Ctrl+K on Linux and Cmd+K on macOS focus search. **+N** expands more passages from a file. **Reveal** opens its location. The notebook reader shows the matched cell without outputs. PDF references count physical pages from one.

Settings controls indexing while hidden, pause, refresh, global shortcut registration and Quit. Launch again or assign `cactusmemory --show` to a desktop shortcut. The OS may restrict window activation. No login item is installed.

## Updating on Fedora or another Linux desktop

Use **Settings → Quit CactusMemory** first. Escape hides the app and can leave the previous version running. Extract the whole new archive into a fresh folder, then open the executable inside it. If you use the desktop launcher, run `sh install.sh` from the new folder to repoint it. Your selected folders, index and verified model are stored separately from the application.

## Optional meaning search

Enable **Search by meaning** and confirm a one-time 488 MB download, or install a folder containing `tokenizer.json` and `onnx/model.onnx` from [multilingual-e5-small, MIT](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3). Both files are checked against pinned SHA-256 digests. Queries, files and vectors stay local. The CPU model loads on demand. Weak semantic matches are filtered out. For a missing result, try a specific keyword or filename. Turn the toggle off for keyword search or remove the model and cached vectors in Settings.

After confirmation, look at the bottom of Settings. The bar shows the connection state, total megabytes and percentage across both files. You can cancel or close Settings and return to see the same transfer. After verification the checkbox turns on and indexing can begin. If the download fails, the message stays visible with **Retry download**. Network cancellation may wait for a pending read to finish.

## Development and verification

Run `uv sync --locked`, then `QT_QPA_PLATFORM=offscreen uv run pytest -q`. Set `CACTUS_TEST_MODEL` to the model folder to include the real inference test. Build on the destination OS with `uv run python scripts/build.py`. Packages and a smoke-test PDF appear in `dist/`. Pull requests run the platform checks. Manual Desktop packages runs also request artifact upload. See [measurements and checks](docs/verification.md), [screenshots](docs/screens), [roadmap](ROADMAP.md) and [handoff](PROGRESS.md).
