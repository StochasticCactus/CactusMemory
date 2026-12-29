# Roadmap

## 0.2.3 · Linux launcher

- [x] Include the desktop entry and icon in the wheel and register an environment-specific launcher on first desktop use.
- [ ] Verify the menu entry and icon in a live Fedora desktop session with Conda and `venv`.

## Python package

- [x] Document pip installation with Conda or `venv`, the optional Linux source build and desktop launcher.
- [x] Check the wheel outside the source tree.
- [x] Publish the first PyPI release and verify a clean `pip install cactusmemory`.

## Multiword search ranking

- [x] Score distinct query terms and supporting passages during semantic refinement. Check source order and displayed pages separately on Portuguese and English queries.

## 0.2.2 · Search responsiveness

- [x] Return keyword and filename matches while meaning search runs independently.
- [x] Bound vector reuse, isolate native inference and skip obsolete work.
- [x] Render visible rows and test navigation during an outstanding search.
- [ ] Compare with physical Fedora desktop input and a large real-world library.

## 0.2.1 · Phase 3 beta preparation

- [x] Propose GPLv3, review direct dependencies and bundle available notices.
- [x] Screen history and screenshots, add a repeatable history check and document its coverage.
- [x] Add the [wiki](docs/wiki/Home.md), citation, contribution and security guides.
- [x] Build versioned archives and checksums and stage a draft on a matching version tag.
- [ ] Confirm licensing, native notices and corresponding source, inspect distribution artifacts and complete desktop testing.
- [ ] Approve public visibility and beta publication separately. Follow the [release checklist](docs/release.md).

## 0.2.0 · Phase 2

- [x] Combine file, path, language, code, modification date and exclusion filters before ranking.
- [x] Add per-format controls, scan statistics, actionable errors and opt-in scientific and document readers.
- [x] Add clipboard and external app actions, PDF find, highlighting, thumbnails, page navigation, zoom and resume.
- [x] Expand bilingual and scientific retrieval checks. See the [search guide](docs/search.md).
- [ ] Check editor and viewer handoffs on physical Linux and macOS desktops.

## 0.1.2 · Reliability

- [x] Prioritize file names and paths. Match quoted phrases across line and chunk breaks.
- [x] Enforce exclusions during pause and while volumes are offline.
- [x] Label match types and filter weak E5 results. Test unrelated queries.
- [x] Load sources in a worker, cancel stale requests and bound text previews.
- [x] Run packaged native Wayland smoke checks on Fedora with headless Weston.
- [ ] Confirm real GNOME portal approval, shortcut activation and focus restoration on hardware.

## First desktop release

- [x] Search working files, group hits, navigate read-only citations and manage local folders.
- [x] Add background controls, shortcut adapters, optional offline meaning search and bilingual evaluation.
- [x] Measure a 100,000-passage collection, package Linux x86-64 and add cross-platform CI.
- [x] Build and smoke-test macOS arm64 and exercise X11 shortcuts under Xvfb.
- [x] Show model download progress, cancellation and retry in Settings and check HTTPS from the packaged runtime.
- [ ] Retain the macOS package and confirm global registrations, focus and accessibility on actual desktops. See [handoff](PROGRESS.md).
- [ ] Profile very large reader inputs and evaluate a larger independent relevance set.

## Next milestone · Local Git history

Offer per-repository opt-in with deleted-content and disk-space warnings. Never fetch or check out. Honor exclusions, sensitive path and size limits. Store unique file versions once with path and full revision links. Collapse unchanged matches and rank current files first by default. Label historical results with repository, path at the revision, short hash, date and line range.

Open the exact revision read-only or show an unavailable state. Let users exclude history from a query and disable and purge it per repository. Test a temporary repository across add, rename and delete, including repeated unchanged versions. Verify the exact historical lines, clear labeling, untouched working tree and complete removal on purge.

Windows, OCR, live note sync and generated answers remain outside the first release.
