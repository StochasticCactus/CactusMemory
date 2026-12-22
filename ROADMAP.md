# Roadmap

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
