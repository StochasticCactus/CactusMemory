# Beta release checklist

## Before tagging

1. Check the version in pyproject.toml, CITATION.cff and the beta notes. Review the pinned wheels and hashes in requirements-dev.txt. Keep the GPLv3 warranty disclaimer in the release notes. Review the [dependency inventory](../THIRD_PARTY.md) and the actual native libraries on each platform.
2. Fetch all intended refs into a clean, full clone and run `python3 scripts/audit_history.py`. Inspect all flagged files and screenshots privately. Review author metadata, tags, issues, PRs, CI logs and artifacts before changing visibility. The script checks reachable file versions and commit messages for common patterns. It cannot prove the absence of personal data or secrets.
3. Run the [contributor checks](../CONTRIBUTING.md) and [desktop checklist](verification.md). Verify a clean extraction with a disposable profile, the optional model and an offline restart. The macOS package is unsigned by Developer ID and unnotarized.
4. Run **Desktop packages** manually for archives without creating a release. A same-repository PR on a branch ending in `-beta` also attempts short-lived macOS artifact retention. The PR can pass even if that optional upload fails. Check storage and inspect the upload step separately.

## Staging a release

An authorized maintainer can push a matching version tag, for example `v0.2.2`, on the reviewed commit. The workflow tests Linux and macOS, builds their packages, verifies checksums and uploads short-lived artifacts. Only a version tag triggers the draft job. It verifies the version, checks both archives, adds the project source from Git, writes SHA256SUMS and stages a draft prerelease. Tag builds require artifact storage and permission to create releases. An existing draft is never overwritten automatically.

Check the downloaded manifest and archives, attach the required third-party source and notices, and review the [beta notes](beta.md). Decide separately whether to publish and whether to change repository visibility. No workflow changes repository visibility or publishes the draft.

## Audit record

For Phase 3, the 26 commits returned on main through f467735 were screened using the GitHub-provided patches and commit messages. No obvious credential or user-home path was found in those checks. All six tracked screenshots showed the isolated example library or welcome screen. The release workflow repeats a full reachable-file check on a non-shallow Linux checkout. Repository metadata, discussions, private refs outside that clone and generated artifacts require separate review.

## Publishing the Python package

The Python package installs the `cactusmemory` command. Pip resolves the runtime dependencies. The model and frozen desktop bundles stay out of the wheel. Publishing is independent of the desktop archives.

1. Before the first release, configure the GitHub environment `pypi` to allow deployments from `main` only. In [PyPI Publishing](https://pypi.org/manage/account/publishing/), add a pending GitHub publisher for project `cactusmemory`, owner `StochasticCactus`, repository `CactusMemory`, workflow `pypi.yml`, environment `pypi`. If the project already exists under your account, use its Publishing settings. No API token is needed.
2. Check the reviewed version on `main`, the [PyPI description](pypi.md) and the desktop checks. Use a fresh version for each upload. Published files cannot be replaced.
3. In [Actions → Python package](https://github.com/StochasticCactus/CactusMemory/actions/workflows/pypi.yml), choose **Run workflow**, select `main` and enter the exact version from `pyproject.toml` without a leading `v`. This publishes to the real PyPI index. Pull requests only build and test.
4. In a fresh Python 3.12 environment outside the checkout, run `python -m pip install cactusmemory`, `python -m pip check` and `cactusmemory`. Check the sample library, then switch the README and Wiki quick start to the verified PyPI command.
