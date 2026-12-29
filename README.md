# CactusMemory

**Find the page, notebook cell or line of code you remember.** CactusMemory searches scientific libraries on Linux and macOS. It runs on your computer and returns passages from your original files.

![CactusMemory showing four sample sources for entropy](docs/screens/search-732.png)

## Install from PyPI

On Linux x86-64 or Apple silicon macOS, we recommend a dedicated **Python 3.12** environment. [Set up Conda or venv](docs/wiki/Installation.md#install-from-pypi), then install CactusMemory from [PyPI](https://pypi.org/project/cactusmemory/) in that environment.

```sh
pip install cactusmemory
cactusmemory
```

**Linux desktop launcher (0.2.3 and later).** Start `cactusmemory` once from the activated environment. After that, open **CactusMemory** from your applications menu without activating the environment. Keep the environment in place.

[Update or uninstall CactusMemory](docs/wiki/Installation.md#update-or-uninstall).

## Try it

Choose **Try sample library** and search for `entropy`. Select a result with the arrow keys and press Enter. Escape returns to the same result. Use **Settings → My library** to switch back, then select your own folders.

| Try this query | Find |
| --- | --- |
| `type:pdf "free energy"` | The exact phrase on a PDF page |
| `lang:fortran histogram` | A routine or comment in Fortran |
| `path:umbrella -path:archive "force constant"` | A parameter in an active project |
| `ext:py compute_pmf` | A Python symbol |
| `área sob a curva` | Related passages across languages with optional meaning search |

Open the [wiki](docs/wiki/Home.md) for setup and troubleshooting, or read the [search guide](docs/search.md) for syntax and file formats.

## Optional desktop builds

On Linux, you can [build a standalone app from source](docs/wiki/Installation.md#optional-linux-build-from-source). After the build succeeds, `sh install.sh` in `dist/cactusmemory/` adds a menu entry and command shortcut. The pip version handles its own launcher.

For an existing macOS beta archive, see [macOS on Apple silicon](docs/wiki/Installation.md#macos-on-apple-silicon).

## What stays local

Choose folders explicitly. The local SQLite index stores **unencrypted** text, paths and optional vectors. Apply exclusions before indexing sensitive material. Enabling more file formats can expose configuration data to search. Clearing cached entries leaves originals untouched. The app has no accounts, telemetry or query log.

Keyword search works offline. **Search by meaning** optionally installs a [pinned multilingual E5 model](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) after confirmation. Files and queries stay on your computer. You can also install a verified local copy. External viewers have their own privacy settings.

## Development

See [contributing](CONTRIBUTING.md), [security](SECURITY.md), [benchmarks](docs/verification.md), [release instructions](docs/release.md) and the [roadmap](ROADMAP.md). To cite the software, use [CITATION.cff](CITATION.cff).

CactusMemory is offered under [GPLv3](LICENSE). See [third-party notices](THIRD_PARTY.md) for dependency terms.
